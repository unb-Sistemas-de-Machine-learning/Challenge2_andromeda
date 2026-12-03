from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[4]


class Settings(BaseSettings):
    database_url: str = "mysql+pymysql://andromeda@127.0.0.1:3306/andromeda?charset=utf8mb4"
    max_upload_bytes: int = Field(default=10 * 1024 * 1024, gt=0, le=50 * 1024 * 1024)
    max_pdf_pages: int = Field(default=50, gt=0, le=200)

    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")
