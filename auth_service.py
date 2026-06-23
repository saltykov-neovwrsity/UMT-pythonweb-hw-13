import bcrypt
import jwt
import json
import redis.asyncio as redis
from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from database import get_db
import models
from config import settings

class AuthService:
    """
    Сервіс для автентифікації користувачів, генерації та валідації JWT-токенів,
    а також кешування поточного користувача за допомогою Redis.
    """
    pwd_context = None
    oauth2_scheme = OAuth2PasswordBearer(tokenUrl="api/auth/login")

    def __init__(self):
        """
        Ініціалізує клієнт Redis для кешування користувачів.
        """
        self.redis_client = redis.Redis(
            host=settings.redis_host,
            port=settings.redis_port,
            db=0,
            encoding="utf-8",
            decode_responses=True
        )

    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        """
        Перевіряє, чи відповідає відкритий пароль його хешованому значенню.
        """
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))

    def get_password_hash(self, password: str) -> str:
        """
        Генерує безпечний bcrypt-хеш для пароля.
        """
        return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

    def create_access_token(self, data: dict, expires_delta: Optional[float] = None) -> str:
        """
        Створює JWT access_token з заданим терміном дії (за замовчуванням 15 хвилин).
        """
        to_encode = data.copy()
        if expires_delta:
            expire = datetime.now(timezone.utc) + timedelta(seconds=expires_delta)
        else:
            expire = datetime.now(timezone.utc) + timedelta(minutes=15)
        to_encode.update({"exp": expire, "scope": "access_token"})
        encoded_jwt = jwt.encode(to_encode, settings.secret_key, algorithm=settings.algorithm)
        return encoded_jwt

    def create_refresh_token(self, data: dict, expires_delta: Optional[float] = None) -> str:
        """
        Створює JWT refresh_token з заданим терміном дії (за замовчуванням 7 днів).
        """
        to_encode = data.copy()
        if expires_delta:
            expire = datetime.now(timezone.utc) + timedelta(seconds=expires_delta)
        else:
            expire = datetime.now(timezone.utc) + timedelta(days=7)
        to_encode.update({"exp": expire, "scope": "refresh_token"})
        encoded_jwt = jwt.encode(to_encode, settings.secret_key, algorithm=settings.algorithm)
        return encoded_jwt

    def decode_refresh_token(self, refresh_token: str) -> str:
        """
        Декодує refresh_token та повертає email користувача (sub), якщо токен валідний.
        """
        try:
            payload = jwt.decode(refresh_token, settings.secret_key, algorithms=[settings.algorithm])
            if payload.get("scope") == "refresh_token":
                return payload.get("sub")
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid scope for token")
        except jwt.PyJWTError:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Could not validate credentials")

    async def get_current_user(self, token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> models.User:
        """
        Отримує поточного автентифікованого користувача з кешу Redis або з бази даних.
        """
        credentials_exception = HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
        try:
            payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
            if payload.get("scope") != "access_token":
                raise credentials_exception
            email: str = payload.get("sub")
            if email is None:
                raise credentials_exception
        except jwt.PyJWTError:
            raise credentials_exception

        # Спроба отримати з кешу Redis
        cache_key = f"user:{email}"
        try:
            cached_user = await self.redis_client.get(cache_key)
            if cached_user:
                user_data = json.loads(cached_user)
                user = models.User(
                    id=user_data["id"],
                    username=user_data.get("username"),
                    email=user_data["email"],
                    avatar=user_data.get("avatar"),
                    confirmed=user_data["confirmed"],
                    role=user_data.get("role", "user")
                )
                return user
        except Exception as e:
            print(f"Redis cache read error: {e}")

        # Якщо в кеші немає, робимо запит до бази даних
        user = db.query(models.User).filter(models.User.email == email).first()
        if user is None:
            raise credentials_exception

        # Зберігаємо в кеш
        try:
            user_data = {
                "id": user.id,
                "username": user.username,
                "email": user.email,
                "avatar": user.avatar,
                "confirmed": user.confirmed,
                "role": user.role
            }
            await self.redis_client.set(cache_key, json.dumps(user_data), ex=900)
        except Exception as e:
            print(f"Redis cache write error: {e}")

        return user

    def create_email_token(self, data: dict) -> str:
        """
        Створює JWT токен для підтвердження електронної пошти дійсний протягом 24 годин.
        """
        to_encode = data.copy()
        expire = datetime.now(timezone.utc) + timedelta(hours=24)
        to_encode.update({"exp": expire, "scope": "email_token"})
        return jwt.encode(to_encode, settings.secret_key, algorithm=settings.algorithm)

    def get_email_from_token(self, token: str) -> str:
        """
        Декодує токен підтвердження email та повертає email (sub).
        """
        try:
            payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
            if payload.get("scope") == "email_token":
                return payload.get("sub")
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid token scope")
        except jwt.ExpiredSignatureError:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Token has expired")
        except jwt.PyJWTError:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid token")

    def create_reset_token(self, data: dict) -> str:
        """
        Створює JWT токен для скидання пароля дійсний протягом 1 години.
        """
        to_encode = data.copy()
        expire = datetime.now(timezone.utc) + timedelta(hours=1)
        to_encode.update({"exp": expire, "scope": "password_reset_token"})
        return jwt.encode(to_encode, settings.secret_key, algorithm=settings.algorithm)

    def get_email_from_reset_token(self, token: str) -> str:
        """
        Декодує токен скидання пароля та повертає email (sub).
        """
        try:
            payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
            if payload.get("scope") == "password_reset_token":
                return payload.get("sub")
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid token scope")
        except jwt.ExpiredSignatureError:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Token has expired")
        except jwt.PyJWTError:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid token")

auth_service = AuthService()

