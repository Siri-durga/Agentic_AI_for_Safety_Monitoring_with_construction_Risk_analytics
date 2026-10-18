from pathlib import Path
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent

class Settings(BaseSettings):
    DATABASE_URL: str = "sqlite:///./buildsure.db"
    SECRET_KEY: str = "buildsure-ai-secret-key-super-secure-change-in-production-2026"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    LLM_PROVIDER: str = "template_fallback"  # "anthropic", "openai", or "template_fallback"
    ANTHROPIC_API_KEY: Optional[str] = None
    OPENAI_API_KEY: Optional[str] = None

    YOLO_PPE_MODEL_PATH: str = "models/ppe_best.pt"
    YOLO_FALLBACK_MODEL: str = "yolov8n.pt"

    OSHA_DATA_DIR: str = "data/osha"
    UPLOAD_DIR: str = "uploads"

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore"
    )

    @property
    def upload_path(self) -> Path:
        path = Path(self.UPLOAD_DIR)
        if not path.is_absolute():
            path = BASE_DIR / path
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def osha_path(self) -> Path:
        path = Path(self.OSHA_DATA_DIR)
        if not path.is_absolute():
            path = BASE_DIR / path
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def ppe_model_path(self) -> Path:
        path = Path(self.YOLO_PPE_MODEL_PATH)
        if not path.is_absolute():
            path = BASE_DIR / path
        return path

settings = Settings()
