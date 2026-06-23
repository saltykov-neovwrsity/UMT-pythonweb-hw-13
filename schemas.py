from pydantic import BaseModel, EmailStr, Field
from datetime import date, datetime
from typing import Optional

class ContactBase(BaseModel):
    """
    Базова схема для контакту з основними полями.
    """
    first_name: str = Field(..., max_length=50)
    last_name: str = Field(..., max_length=50)
    email: EmailStr
    phone_number: str = Field(..., max_length=20)
    birthday: date
    additional_info: Optional[str] = None

class ContactCreate(ContactBase):
    """
    Схема для створення нового контакту.
    """
    pass

class ContactUpdate(ContactBase):
    """
    Схема для оновлення існуючого контакту.
    """
    pass

class ContactResponse(ContactBase):
    """
    Схема відповіді, що представляє контакт у системі.
    """
    id: int
    user_id: int

    class Config:
        from_attributes = True

class UserBase(BaseModel):
    """
    Базова схема користувача з електронною адресою.
    """
    email: EmailStr

class UserCreate(UserBase):
    """
    Схема для створення нового користувача.
    """
    username: Optional[str] = Field(None, max_length=50)
    password: str = Field(..., min_length=6, max_length=255)

class UserResponse(UserBase):
    """
    Схема для відповіді з даними користувача.
    """
    id: int
    username: Optional[str]
    avatar: Optional[str]
    confirmed: bool
    role: str

    class Config:
        from_attributes = True

class UserDb(UserResponse):
    """
    Схема користувача, як він збережений у базі даних (включаючи дату створення).
    """
    created_at: datetime

class Token(BaseModel):
    """
    Схема для повернення JWT токенів доступу.
    """
    access_token: str
    refresh_token: str
    token_type: str = "bearer"

class TokenData(BaseModel):
    """
    Схема для збереження корисного навантаження токена.
    """
    email: Optional[str] = None

class RequestEmail(BaseModel):
    """
    Схема для запиту підтвердження електронної пошти.
    """
    email: EmailStr

class RequestPasswordReset(BaseModel):
    """
    Схема для запиту посилання на скидання пароля.
    """
    email: EmailStr

class ResetPassword(BaseModel):
    """
    Схема для безпосереднього скидання пароля за допомогою токена.
    """
    token: str
    new_password: str = Field(..., min_length=6, max_length=255)

class RefreshTokenRequest(BaseModel):
    """
    Схема для запиту оновлення пари токенів за допомогою refresh токена.
    """
    refresh_token: str

