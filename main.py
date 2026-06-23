from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import redis.asyncio as redis
from fastapi_limiter import FastAPILimiter

import models
from database import engine
from routes import router
from config import settings

app = FastAPI(
    title="Contacts API",
    description="REST API for managing contacts",
    version="2.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
async def startup():
    """
    Ініціалізує з'єднання з Redis та обмежувач запитів FastAPILimiter під час старту застосунку.
    """
    r = await redis.Redis(
        host=settings.redis_host,
        port=settings.redis_port,
        db=0,
        encoding="utf-8",
        decode_responses=True
    )
    await FastAPILimiter.init(r)

app.include_router(router)

@app.get("/")
def read_root():
    """
    Повертає вітальне повідомлення для кореневого маршруту.
    """
    return {"message": "Welcome to Contacts API"}

