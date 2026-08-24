import os
from typing import List, Union
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    PROJECT_NAME: str = "Secure City — Smart Civic & Law-and-Order Complaint Management System"
    PROJECT_DESCRIPTION: str = (
        "AI-powered Smart Civic and Law-and-Order Complaint Management System "
        "with automated NLP categorization, location-based routing, and identity protection."
    )
    PROJECT_VERSION: str = "1.0.0"
    API_V1_STR: str = "/api"
    
    # JWT Authentication
    SECRET_KEY: str = os.getenv("SECRET_KEY", "secure-city-super-secret-jwt-key-change-in-production-2026")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours
    
    # AES-256 Fernet Encryption Key for Citizen PII
    PII_ENCRYPTION_KEY: str = os.getenv(
        "PII_ENCRYPTION_KEY", 
        "k8_X3p9qR9wL3zV_bN7yT1mK4wJ8eQ5uH2xZ0sF6dA8="
    )
    
    # Database - SQLite default, PostgreSQL ready
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./data/secure_city.db")
    
    # CORS Settings
    CORS_ORIGINS: List[str] = ["*"]

    model_config = SettingsConfigDict(
        case_sensitive=True,
        env_file=".env",
        extra="allow"
    )


settings = Settings()
