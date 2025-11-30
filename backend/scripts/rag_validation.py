import os
import time
import json
from pathlib import Path

import requests

BASE_URL = os.getenv("COGNISCOPE_BASE_URL", "http://127.0.0.1:8101")
USERNAME = os.getenv("COGNISCOPE_USERNAME", "manualuser_f0e1b4")
PASSWORD = os.getenv("COGNISCOPE_PASSWORD", "ManualTest1!")
PROJECT_ID = int(os.getenv("COGNISCOPE_PROJECT_ID", "4"))
PDF_PATH = Path(os.getenv("COGNISCOPE_PDF_PATH", "uploads/rag_sample.pdf"))
POLL_SECONDS = int(os.getenv("COGNISCOPE_POLL_SECONDS", "3"))
POLL_ATTEMPTS = int(os.getenv("COGNISCOPE_POLL_ATTEMPTS", "10"))


def pretty(obj) -> str:
    return json.dumps(obj, indent=2, ensure_ascii=False)


def login() -> dict:
    resp = requests.post(
        f"{BASE_URL}/api/auth/login",
        json={"username": USERNAME, "password": PASSWORD},
        timeout=15,
    )
    resp.raise_for_status()
    return resp.json()


def upload_document(headers: dict) -> dict:
    if not PDF_PATH.exists():
        raise FileNotFoundError(f"PDF not found at {PDF_PATH}")

    with PDF_PATH.open("rb") as fh:
        files = {"file": (PDF_PATH.name, fh, "application/pdf")}
        data = {"project_id": str(PROJECT_ID)}
        resp = requests.post(
            f"{BASE_URL}/api/documents/upload",
            headers=headers,
            files=files,
            data=data,
            timeout=180,
        )
    if resp.status_code >= 400:
        print("Document upload failed:")
        try:
            print(pretty(resp.json()))
        except ValueError:
            print(resp.text)
    resp.raise_for_status()
    return resp.json()


def wait_for_processing(headers: dict, document_id: int) -> dict:
    for attempt in range(1, POLL_ATTEMPTS + 1):
        resp = requests.get(
            f"{BASE_URL}/api/documents",
            params={"project_id": PROJECT_ID},
            headers=headers,
            timeout=15,
        )
        resp.raise_for_status()
        docs = resp.json()
        for doc in docs:
            if doc["id"] == document_id:
                print(f"Poll {attempt}: status={doc['status']}")
                if doc["status"] == "completed":
                    return doc
                if doc["status"] == "failed":
                    raise RuntimeError("Document processing failed")
        time.sleep(POLL_SECONDS)
    raise TimeoutError("Document processing did not complete in time")


def send_chat(headers: dict, message: str) -> dict:
    resp = requests.post(
        f"{BASE_URL}/api/chat/",
        headers=headers,
        json={"project_id": PROJECT_ID, "message": message},
        timeout=60,
    )
    if resp.status_code >= 400:
        print("Chat request failed:")
        try:
            print(pretty(resp.json()))
        except ValueError:
            print(resp.text)
    resp.raise_for_status()
    return resp.json()


def main() -> None:
    print(f"Base URL: {BASE_URL}")
    tokens = login()
    access_token = tokens["access_token"]
    headers = {"Authorization": f"Bearer {access_token}"}
    print("Login successful")

    print(f"Uploading {PDF_PATH} ...")
    doc = upload_document(headers)
    doc_id = doc["id"]
    print(f"Upload accepted: document_id={doc_id}, status={doc['status']}")

    final_doc = wait_for_processing(headers, doc_id)
    print("Document ready:")
    print(pretty(final_doc))

    chat_message = (
        "Provide a concise summary of the uploaded IEEE paper and cite specific findings."
    )
    chat_resp = send_chat(headers, chat_message)
    print("Chat response:")
    print(pretty(chat_resp))


if __name__ == "__main__":
    main()
