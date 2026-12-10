"""Clients IA (API compatible OpenAI). Le fournisseur se change dans le fichier .env."""
import os
from pathlib import Path
from dotenv import load_dotenv
from openai import AsyncOpenAI

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def _client(prefix: str) -> AsyncOpenAI:
    return AsyncOpenAI(
        base_url=os.environ.get(f"{prefix}_BASE_URL", ""),
        api_key=os.environ.get(f"{prefix}_API_KEY", "none"),
        timeout=120,
    )


agent_client = _client("AGENT")
vision_client = _client("VISION")
AGENT_MODEL = os.environ.get("AGENT_MODEL", "")
VISION_MODEL = os.environ.get("VISION_MODEL", "")
SEARXNG_URL = os.environ.get("SEARXNG_URL", "http://localhost:8080").rstrip("/")
GOOGLE_PLACES_API_KEY = os.environ.get("GOOGLE_PLACES_API_KEY", "")
JINA_API_KEY = os.environ.get("JINA_API_KEY", "")

UPLOAD_DIR = Path(__file__).resolve().parent / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

USER_AGENT = "BrandKitAgent/0.1 (usage local)"
