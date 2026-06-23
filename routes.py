from fastapi import APIRouter, Depends, HTTPException, status, Query, UploadFile, File, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from typing import List, Optional
import cloudinary
import cloudinary.uploader
from fastapi_limiter.depends import RateLimiter

import crud
import models
import schemas
from database import get_db
from auth_service import auth_service
from email_service import send_verification_email, send_reset_password_email
from config import settings

router = APIRouter(prefix="/api")

cloudinary.config(
    cloud_name=settings.cloudinary_name,
    api_key=settings.cloudinary_api_key,
    api_secret=settings.cloudinary_api_secret,
    secure=True
)

@router.post("/auth/signup", response_model=schemas.UserResponse, status_code=status.HTTP_201_CREATED)
async def signup(body: schemas.UserCreate, request: Request, db: Session = Depends(get_db)):
    """
    Реєструє нового користувача та відправляє лист для підтвердження email.
    """
    exist_user = crud.get_user_by_email(db, email=body.email)
    if exist_user:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Account already exists")
    
    new_user = crud.create_user(db, body)
    await send_verification_email(new_user.email, new_user.username, str(request.base_url))
    return new_user

@router.post("/auth/login", response_model=schemas.Token)
def login(body: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    """
    Автентифікує користувача за email та паролем, повертає пару JWT токенів.
    """
    user = crud.get_user_by_email(db, email=body.username)
    if user is None or not auth_service.verify_password(body.password, user.password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    
    access_token = auth_service.create_access_token(data={"sub": user.email})
    refresh_token = auth_service.create_refresh_token(data={"sub": user.email})
    return {"access_token": access_token, "refresh_token": refresh_token, "token_type": "bearer"}

@router.get("/auth/confirmed_email/{token}")
async def confirmed_email(token: str, db: Session = Depends(get_db)):
    """
    Підтверджує електронну пошту користувача за допомогою токена.
    """
    email = auth_service.get_email_from_token(token)
    user = crud.get_user_by_email(db, email)
    if user is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Verification error")
    if user.confirmed:
        return {"message": "Your email is already confirmed"}
    crud.confirm_email(db, email)
    await auth_service.redis_client.delete(f"user:{email}")
    return {"message": "Email confirmed successfully"}

@router.post("/auth/request_email")
async def request_email(body: schemas.RequestEmail, request: Request, db: Session = Depends(get_db)):
    """
    Повторно надсилає лист для підтвердження email, якщо акаунт існує та ще не підтверджений.
    """
    user = crud.get_user_by_email(db, email=body.email)
    if user:
        if user.confirmed:
            return {"message": "Your email is already confirmed"}
        await send_verification_email(user.email, user.username, str(request.base_url))
    return {"message": "Verification email has been sent if the account exists"}

@router.post("/auth/forgot-password")
async def forgot_password(body: schemas.RequestPasswordReset, request: Request, db: Session = Depends(get_db)):
    """
    Формує запит на скидання пароля та надсилає інструкції на вказаний email.
    """
    user = crud.get_user_by_email(db, email=body.email)
    if user:
        await send_reset_password_email(user.email, user.username, str(request.base_url))
    return {"message": "Password reset email has been sent if the account exists"}

@router.post("/auth/reset-password")
async def reset_password(body: schemas.ResetPassword, db: Session = Depends(get_db)):
    """
    Скидає пароль користувача на новий після успішної перевірки токена.
    """
    email = auth_service.get_email_from_reset_token(body.token)
    user = crud.get_user_by_email(db, email)
    if user is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid user")
    crud.update_password(db, email=email, new_password=body.new_password)
    await auth_service.redis_client.delete(f"user:{email}")
    return {"message": "Password reset successfully"}

@router.post("/auth/refresh_token", response_model=schemas.Token)
async def refresh_token(body: schemas.RefreshTokenRequest, db: Session = Depends(get_db)):
    """
    Оновлює пару access та refresh токенів за допомогою дійсного refresh токена.
    """
    email = auth_service.decode_refresh_token(body.refresh_token)
    user = crud.get_user_by_email(db, email)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")
    
    access_token = auth_service.create_access_token(data={"sub": email})
    new_refresh_token = auth_service.create_refresh_token(data={"sub": email})
    return {"access_token": access_token, "refresh_token": new_refresh_token, "token_type": "bearer"}

def verify_email_confirmed(current_user: models.User = Depends(auth_service.get_current_user)):
    """
    Депенденсі для перевірки, чи підтвердив користувач свій email.
    """
    if not current_user.confirmed:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Email not confirmed")
    return current_user

@router.post("/contacts/", response_model=schemas.ContactResponse, status_code=status.HTTP_201_CREATED, tags=["contacts"])
def create_contact(
    contact: schemas.ContactCreate, 
    db: Session = Depends(get_db), 
    current_user: models.User = Depends(verify_email_confirmed)
):
    """
    Створює новий контакт для поточного користувача.
    """
    db_contact = crud.get_contact_by_email(db, email=contact.email, user=current_user)
    if db_contact:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered in your contacts")
    return crud.create_contact(db=db, contact=contact, user=current_user)

@router.get("/contacts/", response_model=List[schemas.ContactResponse], tags=["contacts"])
def read_contacts(
    skip: int = 0, 
    limit: int = 100, 
    first_name: Optional[str] = None,
    last_name: Optional[str] = None,
    email: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(verify_email_confirmed)
):
    """
    Повертає список контактів користувача з можливістю фільтрації.
    """
    return crud.get_contacts(db, user=current_user, skip=skip, limit=limit, first_name=first_name, last_name=last_name, email=email)

@router.get("/contacts/birthdays/", response_model=List[schemas.ContactResponse], tags=["contacts"])
def read_upcoming_birthdays(
    db: Session = Depends(get_db), 
    current_user: models.User = Depends(verify_email_confirmed)
):
    """
    Повертає контакти, у яких день народження буде протягом наступних 7 днів.
    """
    return crud.get_upcoming_birthdays(db, user=current_user)

@router.get("/contacts/{contact_id}", response_model=schemas.ContactResponse, tags=["contacts"])
def read_contact(
    contact_id: int, 
    db: Session = Depends(get_db), 
    current_user: models.User = Depends(verify_email_confirmed)
):
    """
    Повертає один контакт за його ID.
    """
    db_contact = crud.get_contact(db, contact_id=contact_id, user=current_user)
    if db_contact is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contact not found")
    return db_contact

@router.put("/contacts/{contact_id}", response_model=schemas.ContactResponse, tags=["contacts"])
def update_contact(
    contact_id: int, 
    contact: schemas.ContactUpdate, 
    db: Session = Depends(get_db),
    current_user: models.User = Depends(verify_email_confirmed)
):
    """
    Оновлює контакт за його ID.
    """
    db_contact = crud.update_contact(db, contact_id=contact_id, contact=contact, user=current_user)
    if db_contact is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contact not found")
    return db_contact

@router.delete("/contacts/{contact_id}", tags=["contacts"])
def delete_contact(
    contact_id: int, 
    db: Session = Depends(get_db),
    current_user: models.User = Depends(verify_email_confirmed)
):
    """
    Видаляє контакт за його ID.
    """
    db_contact = crud.delete_contact(db, contact_id=contact_id, user=current_user)
    if db_contact is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contact not found")
    return {"message": "Contact deleted successfully"}

@router.get("/users/me", response_model=schemas.UserResponse, tags=["users"], dependencies=[Depends(RateLimiter(times=2, seconds=60))])
def read_users_me(current_user: models.User = Depends(auth_service.get_current_user)):
    """
    Повертає інформацію про поточного автентифікованого користувача. Обмеження: 2 запити на хвилину.
    """
    return current_user

@router.patch("/users/avatar", response_model=schemas.UserResponse, tags=["users"])
async def update_avatar_user(
    file: UploadFile = File(...), 
    db: Session = Depends(get_db), 
    current_user: models.User = Depends(auth_service.get_current_user)
):
    """
    Оновлює аватар користувача. Доступно тільки для адміністраторів (роль 'admin').
    """
    if current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only administrators can change their avatar")
        
    result = cloudinary.uploader.upload(file.file, public_id=f"avatars/{current_user.email}", overwrite=True)
    avatar_url = cloudinary.CloudinaryImage(f"avatars/{current_user.email}").build_url(
        width=250, height=250, crop="fill", version=result.get("version")
    )
    user = crud.update_avatar(db, current_user.email, avatar_url)
    await auth_service.redis_client.delete(f"user:{current_user.email}")
    return user

