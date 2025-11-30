import os
from supabase import create_client, Client
from app.core.config import settings

class SupabaseService:
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(SupabaseService, cls).__new__(cls)
            cls._instance.client = cls._create_client()
        return cls._instance
    
    @staticmethod
    def _create_client() -> Client:
        url = settings.SUPABASE_URL
        key = settings.SUPABASE_KEY
        
        if not url or not key:
            # Fallback for development/testing if env vars not set
            # In production, this should raise an error
            return None
            
        return create_client(url, key)
    
    def get_client(self) -> Client:
        return self.client

supabase_service = SupabaseService()
