"""
Configuration settings for Legal Research Platform
"""
import os
from pathlib import Path
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Application settings with environment variable support"""
    
    # Project paths
    BASE_DIR: Path = Path(__file__).parent.parent
    DATA_DIR: Path = BASE_DIR / "data"
    RAW_DATA_DIR: Path = DATA_DIR / "raw"
    PROCESSED_DATA_DIR: Path = DATA_DIR / "processed"
    LOGS_DIR: Path = BASE_DIR / "logs"
    
    # Database configuration
    # DB_HOST: str = "localhost"
    # DB_PORT: int = 5432
    # DB_NAME: str = "legal_research_db"
    # DB_USER: str = "postgres"
    # DB_PASSWORD: str = "your_password"
    # DB_POOL_SIZE: int = 10
    # DB_MAX_OVERFLOW: int = 20
    
    # Data source URLs
    CASELAW_BASE_URL: str = "https://static.case.law"
    FJC_JUDGES_CSV_URL: str = "https://www.fjc.gov/sites/default/files/history/judges.csv"
    
    # OpenAI configuration
    # OPENAI_API_KEY: Optional[str] = None
    # OPENAI_MODEL: str = "gpt-4"
    # EMBEDDING_MODEL: str = "text-embedding-3-small"
    # EMBEDDING_DIMENSION: int = 1536
    
    # Processing configuration
    BATCH_SIZE: int = 100
    MAX_WORKERS: int = 4
    REQUEST_TIMEOUT: int = 30
    RETRY_ATTEMPTS: int = 3
    RETRY_DELAY: int = 2
    
    # Judge matching configuration
    FUZZY_MATCH_THRESHOLD: float = 0.75  # Lowered to allow last-name-only matches
    HIGH_CONFIDENCE_THRESHOLD: float = 0.95
    MEDIUM_CONFIDENCE_THRESHOLD: float = 0.80
    LOW_CONFIDENCE_THRESHOLD: float = 0.60
    REQUIRE_COURT_MATCH: bool = False  # Set to False to ignore court matching (useful for state vs federal)
    
    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan> - <level>{message}</level>"
    
    # Feature flags
    ENABLE_VECTOR_EMBEDDINGS: bool = True
    ENABLE_CITATION_NETWORK: bool = True
    ENABLE_AUTO_MATCHING: bool = True
    
    class Config:
        env_file = ".env"
        case_sensitive = True
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Create directories if they don't exist
        for directory in [self.DATA_DIR, self.RAW_DATA_DIR, 
                         self.PROCESSED_DATA_DIR, self.LOGS_DIR]:
            directory.mkdir(parents=True, exist_ok=True)
    
    # @property
    # def database_url(self) -> str:
    #     """Construct database connection URL"""
    #     return f"postgresql://{self.DB_USER}:{self.DB_PASSWORD}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"
    
    # @property
    # def async_database_url(self) -> str:
    #     """Construct async database connection URL"""
    #     return f"postgresql+asyncpg://{self.DB_USER}:{self.DB_PASSWORD}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"


# Global settings instance
settings = Settings()