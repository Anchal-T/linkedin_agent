"""
Database migrations for LinkedIn Agent
Run with: python -m alembic upgrade head
"""

from alembic import command
from alembic.config import Config
import os
import sys

def run_migrations():
    """Run database migrations"""
    
    # Get the directory containing this script
    script_dir = os.path.dirname(os.path.abspath(__file__))
    
    # Create alembic config
    alembic_cfg = Config()
    alembic_cfg.set_main_option("script_location", script_dir)
    alembic_cfg.set_main_option("sqlalchemy.url", os.getenv("DATABASE_URL", "sqlite:///./linkedin_agent.db"))
    
    # Run migrations
    command.upgrade(alembic_cfg, "head")

if __name__ == "__main__":
    run_migrations()
