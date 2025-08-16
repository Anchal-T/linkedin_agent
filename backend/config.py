"""
Production-ready configuration management
"""
import os
from dataclasses import dataclass
from typing import Optional
import logging

logger = logging.getLogger(__name__)

@dataclass
class DatabaseConfig:
    """Database configuration"""
    url: str
    pool_size: int = 10
    max_overflow: int = 20
    pool_timeout: int = 30
    pool_recycle: int = 3600

@dataclass
class RedisConfig:
    """Redis configuration for caching"""
    url: str
    decode_responses: bool = True
    socket_timeout: int = 5
    socket_connect_timeout: int = 5
    retry_on_timeout: bool = True

@dataclass
class SecurityConfig:
    """Security configuration"""
    secret_key: str
    jwt_secret: str
    cors_origins: list[str]
    rate_limit: str = "100/hour"
    max_content_length: int = 16 * 1024 * 1024  # 16MB

@dataclass
class LLMConfig:
    """LLM service configuration"""
    google_api_key: Optional[str]
    model_name: str = "gemini-pro"
    temperature: float = 0.7
    max_tokens: int = 1000
    timeout: int = 30

@dataclass
class NewsConfig:
    """News API configuration"""
    api_key: Optional[str]
    enabled: bool = False

@dataclass
class AppConfig:
    """Main application configuration"""
    # Environment
    environment: str
    debug: bool
    testing: bool
    
    # Server
    host: str
    port: int
    
    # Components
    database: DatabaseConfig
    redis: RedisConfig
    security: SecurityConfig
    llm: LLMConfig
    news: NewsConfig
    
    # Logging
    log_level: str
    log_format: str

def get_config() -> AppConfig:
    """Load configuration from environment variables"""
    
    # Environment detection
    env = os.getenv("ENVIRONMENT", "development").lower()
    debug = os.getenv("DEBUG", "false").lower() == "true"
    testing = os.getenv("TESTING", "false").lower() == "true"
    
    # Database
    database_url = os.getenv("DATABASE_URL", "sqlite:///./linkedin_agent.db")
    
    # Redis
    redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    
    # Security
    secret_key = os.getenv("SECRET_KEY")
    if not secret_key:
        if env == "production":
            raise ValueError("SECRET_KEY is required in production")
        secret_key = "dev-secret-key-change-in-production"
        logger.warning("Using default secret key. Change in production!")
    
    jwt_secret = os.getenv("JWT_SECRET", secret_key)
    
    cors_origins_str = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:8080")
    cors_origins = [origin.strip() for origin in cors_origins_str.split(",")]
    
    # LLM
    google_api_key = os.getenv("GOOGLE_API_KEY")
    
    # News API
    news_api_key = os.getenv("NEWS_API_KEY")
    
    # Logging
    log_level = os.getenv("LOG_LEVEL", "INFO" if env == "production" else "DEBUG")
    log_format = os.getenv("LOG_FORMAT", "%(asctime)s - %(name)s - %(levelname)s - %(message)s")
    
    config = AppConfig(
        environment=env,
        debug=debug,
        testing=testing,
        
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", 5000)),
        
        database=DatabaseConfig(
            url=database_url,
            pool_size=int(os.getenv("DB_POOL_SIZE", 10)),
            max_overflow=int(os.getenv("DB_MAX_OVERFLOW", 20)),
        ),
        
        redis=RedisConfig(
            url=redis_url,
        ),
        
        security=SecurityConfig(
            secret_key=secret_key,
            jwt_secret=jwt_secret,
            cors_origins=cors_origins,
            rate_limit=os.getenv("RATE_LIMIT", "100/hour"),
            max_content_length=int(os.getenv("MAX_CONTENT_LENGTH", 16 * 1024 * 1024)),
        ),
        
        llm=LLMConfig(
            google_api_key=google_api_key,
            model_name=os.getenv("LLM_MODEL", "gemini-pro"),
            temperature=float(os.getenv("LLM_TEMPERATURE", 0.7)),
            max_tokens=int(os.getenv("LLM_MAX_TOKENS", 1000)),
            timeout=int(os.getenv("LLM_TIMEOUT", 30)),
        ),
        
        news=NewsConfig(
            api_key=news_api_key,
            enabled=news_api_key is not None,
        ),
        
        log_level=log_level,
        log_format=log_format,
    )
    
    # Validate critical settings for production
    if env == "production":
        _validate_production_config(config)
    
    return config

def _validate_production_config(config: AppConfig):
    """Validate production configuration"""
    errors = []
    
    if config.security.secret_key == "dev-secret-key-change-in-production":
        errors.append("SECRET_KEY must be set in production")
    
    if config.database.url.startswith("sqlite"):
        errors.append("SQLite is not recommended for production. Use PostgreSQL")
    
    if not config.llm.google_api_key:
        errors.append("GOOGLE_API_KEY should be set for LLM functionality")
    
    if errors:
        raise ValueError(f"Production configuration errors: {', '.join(errors)}")

# Global config instance
config = get_config()
