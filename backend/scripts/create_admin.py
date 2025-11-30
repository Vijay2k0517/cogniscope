#!/usr/bin/env python3
"""
Script to create an initial admin user for CogniScope.
"""

import asyncio
import sys
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.ext.asyncio import async_sessionmaker

# Add parent directory to path
sys.path.insert(0, '/app')

from app.models.user import User, UserRole
from app.core.security import get_password_hash
from app.core.config import settings


async def create_admin():
    """
    Create an admin user.
    """
    engine = create_async_engine(
        settings.DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://"),
        echo=True
    )
    
    AsyncSessionLocal = async_sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False
    )
    
    async with AsyncSessionLocal() as session:
        # Check if admin exists
        from sqlalchemy import select
        result = await session.execute(
            select(User).where(User.email == "admin@cogniscope.ai")
        )
        existing_admin = result.scalar_one_or_none()
        
        if existing_admin:
            print("Admin user already exists!")
            return
        
        # Create admin user
        admin = User(
            email="admin@cogniscope.ai",
            username="admin",
            hashed_password=get_password_hash("admin123"),
            full_name="Administrator",
            role=UserRole.admin,
            is_active=True,
            is_verified=True
        )
        
        session.add(admin)
        await session.commit()
        
        print("=" * 50)
        print("Admin user created successfully!")
        print("=" * 50)
        print("Email: admin@cogniscope.ai")
        print("Username: admin")
        print("Password: admin123")
        print("=" * 50)
        print("IMPORTANT: Change the default password after first login!")
        print("=" * 50)


if __name__ == "__main__":
    asyncio.run(create_admin())
