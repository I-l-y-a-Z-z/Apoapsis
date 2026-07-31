"""Configuration settings."""

import os
from typing import Optional
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()

@dataclass
class Settings:
    db_path: str = os.getenv("APOAPSIS_DB_PATH", "data/apoapsis.db")
    host: str = os.getenv("APOAPSIS_HOST", "0.0.0.0")
    port: int = int(os.getenv("APOAPSIS_PORT", "8000"))
    poll_interval: int = int(os.getenv("APOAPSIS_POLL_INTERVAL", "300"))
    ollama_url: str = os.getenv("OLLAMA_URL", "http://localhost:11434")
    ollama_model: str = os.getenv("OLLAMA_MODEL", "llama3.2")
    gemini_api_key: Optional[str] = os.getenv("GEMINI_API_KEY")

settings = Settings()
