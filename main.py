from fastapi import FastAPI, Depends, HTTPException, WebSocket, WebSocketDisconnect
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import update, delete, select
from contextlib import asynccontextmanager
from database import get_db, AsyncSessionLocal
from models import User, Task
from schemas import UserCreate, UserResponse, TaskCreate, TaskResponse, Token
from auth import get_password_hash, verify_password, create_access_token, get_current_user
from worker import send_notification_task
from lifespan import lifespan, ADMIN_EMAIL

app = FastAPI(title="новогодний хакатон", lifespan=lifespan)

async def get_admin_user(current_user: User = Depends(get_current_user)):
    if current_user.email != ADMIN_EMAIL:
        raise HTTPException(status_code=403, detail="ты не админ")
    return current_user

class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []
    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)
    async def broadcast(self, message: str):
        for connection in self.active_connections:
            await connection.send_text(message)

manager = ConnectionManager()

@app.post("/register", response_model=UserResponse)
async def register(user: UserCreate, db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(User).where(User.email == user.email))
    if res.scalars().first(): raise HTTPException(400, "Email busy")
    new_user = User(email=user.email, hashed_password=get_password_hash(user.password))
    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)
    return new_user

@app.post("/token")
async def login(form_data: OAuth2PasswordRequestForm = Depends(), db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(User).where(User.email == form_data.username))
    user = res.scalars().first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(400, "Bad creds")
    return {"access_token": create_access_token({"sub": user.email}), "token_type": "bearer"}

@app.post("/tasks/", response_model=TaskResponse)
async def create_task(
    task: TaskCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):

    new_task = Task(**task.model_dump(), owner_id=current_user.id)

    db.add(new_task)
    await db.commit()
    await db.refresh(new_task)
    send_notification_task.delay(new_task.title)
    await manager.broadcast(f"Новая задача: {new_task.title}")

    return new_task

@app.get("/tasks/", response_model=List[TaskResponse])
async def read_tasks(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(Task).where(Task.owner_id == current_user.id))
    return res.scalars().all()

@app.post("/tasks/{task_id}", response_model=TaskResponse)
async def update_task(
    task_id: int,
    is_completed: bool,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Task).where(Task.id == task_id, Task.owner_id == current_user.id))
    task = result.scalars().first()

    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    task.is_completed = is_completed
    await db.commit()
    await db.refresh(task)
    return task

@app.delete("/tasks/{task_id}")
async def delete_task(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
    ):
    result = await db.execute(select(Task).where(Task.id == task_id, Task.owner_id == current_user.id))
    task = result.scalars().first()

    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    await db.delete(task)
    await db.commit()
    return {"detail": "Task deleted"}


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True: await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)


@app.get("/ping_server")
async def ping():
    return {"status": "ok", "message": "Server is running!"}


@app.delete("/admin/delete_all_users")
async def reset_database(
    admin: User = Depends(get_admin_user), #  только админ царь и бог
    db: AsyncSession = Depends(get_db)
                        ):

    #удаляем все заадчи
    await db.execute(delete(Task))

    #удаляем всех, но не админа(распознаем п опочте)
    await db.execute(delete(User).where(User.email != ADMIN_EMAIL))

    await db.commit()
    return {"status": "ok", "message": "Database reset. Admin preserved."}

@app.get("/admin/get_all_users", response_model=List[UserResponse])
async def get_all_users(
    admin: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(select(User))
    return result.scalars().all()