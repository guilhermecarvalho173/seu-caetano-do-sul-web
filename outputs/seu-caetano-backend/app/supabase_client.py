"""Supabase client configuration for server-side use."""

import os
from pathlib import Path

from dotenv import load_dotenv
from supabase import Client, create_client


# Load the backend root .env even when Uvicorn is started from another folder.
BACKEND_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_ROOT / ".env")

SUPABASE_URL = os.getenv("SUPABASE_URL", "").strip()
# SUPABASE_SERVICE_KEY is retained for compatibility with the setup instructions;
# Supabase's current dashboard labels the new sb_secret key as SUPABASE_SECRET_KEY.
SUPABASE_KEY = (
    os.getenv("SUPABASE_SECRET_KEY", "").strip()
    or os.getenv("SUPABASE_SERVICE_KEY", "").strip()
)

supabase: Client | None = None
if SUPABASE_URL and SUPABASE_KEY:
    supabase = create_client(SUPABASE_URL, SUPABASE_KEY)


def get_supabase_client() -> Client:
    """Return the configured client or explain which env vars are missing."""
    if supabase is None:
        raise RuntimeError(
            "Supabase não configurado. Confira SUPABASE_URL e "
            "SUPABASE_SECRET_KEY (ou SUPABASE_SERVICE_KEY) no .env."
        )
    return supabase
