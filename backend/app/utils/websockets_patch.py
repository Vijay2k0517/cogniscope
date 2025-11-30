"""Runtime patch ensuring realtime can import websockets.asyncio.* on Windows."""
from __future__ import annotations

import importlib
import sys
import types
from typing import Any


def ensure_websockets_asyncio() -> None:
    """Provide a minimal websockets.asyncio shim when the package omits it."""
    try:  # Already available on platforms shipping the new module layout.
        importlib.import_module("websockets.asyncio.client")
        return
    except ModuleNotFoundError:
        pass

    base_client = importlib.import_module("websockets.client")

    asyncio_pkg = types.ModuleType("websockets.asyncio")
    asyncio_client = types.ModuleType("websockets.asyncio.client")

    # Copy everything from websockets.client so existing imports keep working.
    asyncio_client.__dict__.update(base_client.__dict__)

    # realtime expects ClientConnection for typing only; provide a stub when missing.
    if "ClientConnection" not in asyncio_client.__dict__:
        class ClientConnection:  # pragma: no cover - shim only for missing module
            """Fallback stand-in for websockets.asyncio.client.ClientConnection."""

            def __init__(self, *args: Any, **kwargs: Any) -> None:  # noqa: D401
                """Keep signature flexible; object is never instantiated at runtime."""

        asyncio_client.ClientConnection = ClientConnection  # type: ignore[attr-defined]

    asyncio_pkg.client = asyncio_client  # type: ignore[attr-defined]

    sys.modules["websockets.asyncio"] = asyncio_pkg
    sys.modules["websockets.asyncio.client"] = asyncio_client


__all__ = ["ensure_websockets_asyncio"]
