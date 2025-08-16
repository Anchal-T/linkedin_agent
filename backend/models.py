"""
Database models for LinkedIn Agent
"""
from datetime import datetime
from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime, Boolean, Float, JSON, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship, Session
from sqlalchemy.dialects.postgresql import UUID
import uuid
from contextlib import contextmanager
from typing import Optional, List, Dict, Any

from .config import config

Base = declarative_base()

class User(Base):
    """User model"""
    __tablename__ = "users"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    email = Column(String, unique=True, nullable=False, index=True)
    name = Column(String, nullable=False)
    linkedin_id = Column(String, unique=True, nullable=True, index=True)
    access_token = Column(Text, nullable=True)  # Encrypted in production
    refresh_token = Column(Text, nullable=True)  # Encrypted in production
    token_expires_at = Column(DateTime, nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    profiles = relationship("Profile", back_populates="user", cascade="all, delete-orphan")
    posts = relationship("Post", back_populates="user", cascade="all, delete-orphan")
    analytics = relationship("Analytics", back_populates="user", cascade="all, delete-orphan")

class Profile(Base):
    """User LinkedIn profile model"""
    __tablename__ = "profiles"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String, ForeignKey("users.id"), nullable=False)
    
    # Profile data
    headline = Column(String, nullable=True)
    summary = Column(Text, nullable=True)
    industry = Column(String, nullable=True)
    location = Column(String, nullable=True)
    skills = Column(JSON, nullable=True)  # List of skills
    experience = Column(JSON, nullable=True)  # Work experience
    education = Column(JSON, nullable=True)  # Education
    
    # Brand voice analysis
    brand_voice = Column(JSON, nullable=True)  # Analyzed brand voice characteristics
    
    # Sync metadata
    last_synced = Column(DateTime, nullable=True)
    sync_status = Column(String, default="pending")  # pending, success, error
    sync_error = Column(Text, nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user = relationship("User", back_populates="profiles")

class Post(Base):
    """LinkedIn post model"""
    __tablename__ = "posts"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String, ForeignKey("users.id"), nullable=False)
    
    # Content
    content_body = Column(Text, nullable=False)
    hashtags = Column(JSON, nullable=True)  # List of hashtags
    media_urls = Column(JSON, nullable=True)  # List of media URLs
    
    # Generation metadata
    topic = Column(String, nullable=True)
    tone = Column(String, nullable=True)
    length = Column(String, nullable=True)
    included_research = Column(Boolean, default=False)
    generation_prompt = Column(Text, nullable=True)
    
    # A/B testing
    is_ab_test = Column(Boolean, default=False)
    ab_test_variant = Column(String, nullable=True)  # A or B
    ab_test_group_id = Column(String, nullable=True)  # Groups A/B variants together
    
    # Scheduling
    scheduled_for = Column(DateTime, nullable=True)
    timezone = Column(String, default="UTC")
    
    # Publishing
    status = Column(String, default="draft")  # draft, scheduled, posted, failed
    linkedin_urn = Column(String, nullable=True)  # LinkedIn post URN after publishing
    posted_at = Column(DateTime, nullable=True)
    publish_error = Column(Text, nullable=True)
    
    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user = relationship("User", back_populates="posts")
    analytics = relationship("Analytics", back_populates="post", cascade="all, delete-orphan")

class Analytics(Base):
    """Post analytics model"""
    __tablename__ = "analytics"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String, ForeignKey("users.id"), nullable=False)
    post_id = Column(String, ForeignKey("posts.id"), nullable=False)
    
    # Engagement metrics
    likes_count = Column(Integer, default=0)
    comments_count = Column(Integer, default=0)
    shares_count = Column(Integer, default=0)
    reach = Column(Integer, default=0)
    impressions = Column(Integer, default=0)
    clicks = Column(Integer, default=0)
    
    # Calculated metrics
    engagement_rate = Column(Float, default=0.0)
    click_through_rate = Column(Float, default=0.0)
    
    # Fetch metadata
    fetched_at = Column(DateTime, default=datetime.utcnow)
    data_source = Column(String, default="linkedin_api")  # linkedin_api, mock, etc.
    
    # Relationships
    user = relationship("User", back_populates="analytics")
    post = relationship("Post", back_populates="analytics")

class ScheduledTask(Base):
    """Scheduled tasks model"""
    __tablename__ = "scheduled_tasks"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    task_type = Column(String, nullable=False)  # publish_post, sync_analytics, etc.
    task_data = Column(JSON, nullable=False)  # Task parameters
    
    # Scheduling
    scheduled_for = Column(DateTime, nullable=False)
    timezone = Column(String, default="UTC")
    
    # Execution
    status = Column(String, default="pending")  # pending, running, completed, failed
    attempts = Column(Integer, default=0)
    max_attempts = Column(Integer, default=3)
    last_attempt_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    error_message = Column(Text, nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

# Database setup
def create_engine_from_config():
    """Create database engine from configuration"""
    return create_engine(
        config.database.url,
        pool_size=config.database.pool_size,
        max_overflow=config.database.max_overflow,
        pool_timeout=config.database.pool_timeout,
        pool_recycle=config.database.pool_recycle,
        echo=config.debug  # Enable SQL logging in debug mode
    )

# Global engine and session factory
engine = create_engine_from_config()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def create_tables():
    """Create all database tables"""
    Base.metadata.create_all(bind=engine)

def drop_tables():
    """Drop all database tables (for testing)"""
    Base.metadata.drop_all(bind=engine)

@contextmanager
def get_db_session() -> Session:
    """Get database session with automatic cleanup"""
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

def get_db() -> Session:
    """Dependency for FastAPI/Flask to get database session"""
    with get_db_session() as session:
        return session

# Repository pattern for common operations
class UserRepository:
    """User repository for database operations"""
    
    def __init__(self, session: Session):
        self.session = session
    
    def create(self, email: str, name: str, linkedin_id: Optional[str] = None) -> User:
        """Create new user"""
        user = User(email=email, name=name, linkedin_id=linkedin_id)
        self.session.add(user)
        self.session.flush()
        return user
    
    def get_by_id(self, user_id: str) -> Optional[User]:
        """Get user by ID"""
        return self.session.query(User).filter(User.id == user_id).first()
    
    def get_by_email(self, email: str) -> Optional[User]:
        """Get user by email"""
        return self.session.query(User).filter(User.email == email).first()
    
    def get_by_linkedin_id(self, linkedin_id: str) -> Optional[User]:
        """Get user by LinkedIn ID"""
        return self.session.query(User).filter(User.linkedin_id == linkedin_id).first()
    
    def update_tokens(self, user_id: str, access_token: str, 
                     refresh_token: str, expires_at: datetime) -> bool:
        """Update user tokens"""
        user = self.get_by_id(user_id)
        if not user:
            return False
        
        user.access_token = access_token
        user.refresh_token = refresh_token
        user.token_expires_at = expires_at
        user.updated_at = datetime.utcnow()
        return True

class PostRepository:
    """Post repository for database operations"""
    
    def __init__(self, session: Session):
        self.session = session
    
    def create(self, user_id: str, content_body: str, **kwargs) -> Post:
        """Create new post"""
        post = Post(user_id=user_id, content_body=content_body, **kwargs)
        self.session.add(post)
        self.session.flush()
        return post
    
    def get_by_id(self, post_id: str) -> Optional[Post]:
        """Get post by ID"""
        return self.session.query(Post).filter(Post.id == post_id).first()
    
    def get_by_user(self, user_id: str, limit: int = 50) -> List[Post]:
        """Get posts by user"""
        return (self.session.query(Post)
                .filter(Post.user_id == user_id)
                .order_by(Post.created_at.desc())
                .limit(limit)
                .all())
    
    def get_scheduled_posts(self, due_before: datetime) -> List[Post]:
        """Get posts scheduled for publishing"""
        return (self.session.query(Post)
                .filter(Post.status == "scheduled")
                .filter(Post.scheduled_for <= due_before)
                .all())
    
    def update_status(self, post_id: str, status: str, **kwargs) -> bool:
        """Update post status"""
        post = self.get_by_id(post_id)
        if not post:
            return False
        
        post.status = status
        post.updated_at = datetime.utcnow()
        
        for key, value in kwargs.items():
            if hasattr(post, key):
                setattr(post, key, value)
        
        return True
