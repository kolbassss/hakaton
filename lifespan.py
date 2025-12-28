from contextlib import asynccontextmanager
from fastapi import FastAPI
from sqlalchemy import select
from database import AsyncSessionLocal
from models import User
from auth import get_password_hash

# константу переносим сюда, будем импортировать её в мэйн
ADMIN_EMAIL = "admin@admin.admin" # константа админа (пароль - adminadminadmin)

@asynccontextmanager
async def lifespan(app: FastAPI):
    async with AsyncSessionLocal() as session:
        # проверяем наличие админа
        print(f"Checking for admin: {ADMIN_EMAIL}")
        result = await session.execute(select(User).where(User.email == ADMIN_EMAIL))
        admin = result.scalars().first()

        if not admin:
            hashed_pw = get_password_hash("adminadminadmin")
            new_admin = User(email=ADMIN_EMAIL, hashed_password=hashed_pw)
            session.add(new_admin)
            await session.commit()
            print(f"ADMIN CREATED: {ADMIN_EMAIL}")
        else:
            print(f"ADMIN EXISTS: {ADMIN_EMAIL}")
    yield

    print("Server shutting down...")