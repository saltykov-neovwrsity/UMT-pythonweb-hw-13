from sqlalchemy.orm import Session
from datetime import date, timedelta
import hashlib
import models
import schemas
from auth_service import auth_service

def get_contact(db: Session, contact_id: int, user: models.User) -> models.Contact:
    """
    Отримує контакт за його ідентифікатором для конкретного користувача.
    """
    return db.query(models.Contact).filter(models.Contact.id == contact_id, models.Contact.user_id == user.id).first()

def get_contact_by_email(db: Session, email: str, user: models.User) -> models.Contact:
    """
    Отримує контакт за електронною поштою для конкретного користувача.
    """
    return db.query(models.Contact).filter(models.Contact.email == email, models.Contact.user_id == user.id).first()

def get_contacts(db: Session, user: models.User, skip: int = 0, limit: int = 100, first_name: str = None, last_name: str = None, email: str = None) -> list[models.Contact]:
    """
    Отримує список контактів користувача з можливістю фільтрації за ім'ям, прізвищем та поштою.
    """
    query = db.query(models.Contact).filter(models.Contact.user_id == user.id)
    if first_name:
        query = query.filter(models.Contact.first_name.ilike(f"%{first_name}%"))
    if last_name:
        query = query.filter(models.Contact.last_name.ilike(f"%{last_name}%"))
    if email:
        query = query.filter(models.Contact.email.ilike(f"%{email}%"))
    return query.offset(skip).limit(limit).all()

def create_contact(db: Session, contact: schemas.ContactCreate, user: models.User) -> models.Contact:
    """
    Створює новий контакт для поточного користувача.
    """
    db_contact = models.Contact(**contact.model_dump(), user_id=user.id)
    db.add(db_contact)
    db.commit()
    db.refresh(db_contact)
    return db_contact

def update_contact(db: Session, contact_id: int, contact: schemas.ContactUpdate, user: models.User) -> models.Contact:
    """
    Оновлює існуючий контакт користувача за його ідентифікатором.
    """
    db_contact = db.query(models.Contact).filter(models.Contact.id == contact_id, models.Contact.user_id == user.id).first()
    if db_contact:
        for key, value in contact.model_dump().items():
            setattr(db_contact, key, value)
        db.commit()
        db.refresh(db_contact)
    return db_contact

def delete_contact(db: Session, contact_id: int, user: models.User) -> models.Contact:
    """
    Видаляє контакт користувача за його ідентифікатором.
    """
    db_contact = db.query(models.Contact).filter(models.Contact.id == contact_id, models.Contact.user_id == user.id).first()
    if db_contact:
        db.delete(db_contact)
        db.commit()
    return db_contact

def get_upcoming_birthdays(db: Session, user: models.User) -> list[models.Contact]:
    """
    Повертає список контактів, у яких день народження протягом наступних 7 днів.
    """
    today = date.today()
    upcoming = []
    contacts = db.query(models.Contact).filter(models.Contact.user_id == user.id).all()
    for contact in contacts:
        try:
            birthday_this_year = contact.birthday.replace(year=today.year)
        except ValueError:
            birthday_this_year = contact.birthday.replace(year=today.year, day=contact.birthday.day - 1)
        
        if birthday_this_year < today:
            try:
                birthday_this_year = contact.birthday.replace(year=today.year + 1)
            except ValueError:
                birthday_this_year = contact.birthday.replace(year=today.year + 1, day=contact.birthday.day - 1)
        
        if today <= birthday_this_year <= today + timedelta(days=7):
            upcoming.append(contact)
            
    return upcoming

def get_user_by_email(db: Session, email: str) -> models.User:
    """
    Знаходить користувача за його електронною поштою.
    """
    return db.query(models.User).filter(models.User.email == email).first()

def create_user(db: Session, user: schemas.UserCreate) -> models.User:
    """
    Створює нового користувача з дефолтною роллю 'user' та аватаром Gravatar.
    """
    email_hash = hashlib.md5(user.email.lower().encode('utf-8')).hexdigest()
    avatar_url = f"https://www.gravatar.com/avatar/{email_hash}?d=identicon"
    
    hashed_password = auth_service.get_password_hash(user.password)
    db_user = models.User(
        email=user.email,
        username=user.username,
        password=hashed_password,
        avatar=avatar_url,
        role="user"
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

def confirm_email(db: Session, email: str) -> models.User:
    """
    Підтверджує електронну пошту користувача.
    """
    user = get_user_by_email(db, email)
    if user:
        user.confirmed = True
        db.commit()
        db.refresh(user)
    return user

def update_avatar(db: Session, email: str, avatar_url: str) -> models.User:
    """
    Оновлює посилання на аватар користувача.
    """
    user = get_user_by_email(db, email)
    if user:
        user.avatar = avatar_url
        db.commit()
        db.refresh(user)
    return user

def update_password(db: Session, email: str, new_password: str) -> models.User:
    """
    Оновлює пароль користувача в базі даних.
    """
    user = get_user_by_email(db, email)
    if user:
        user.password = auth_service.get_password_hash(new_password)
        db.commit()
        db.refresh(user)
    return user

