import pytest
from unittest.mock import patch, MagicMock
from fastapi import status
from datetime import date

import models
from auth_service import auth_service

@pytest.fixture(autouse=True)
def mock_cloudinary():
    """
    Мок для завантаження файлів у Cloudinary.
    """
    with patch("routes.cloudinary.uploader.upload") as mock_upload:
        mock_upload.return_value = {"version": 12345}
        yield mock_upload

@pytest.fixture(autouse=True)
def mock_emails():
    """
    Мок для відправки електронних листів.
    """
    with patch("routes.send_verification_email") as mock_verify, \
         patch("routes.send_reset_password_email") as mock_reset:
        yield mock_verify, mock_reset

def test_read_root(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "Welcome to Contacts API"}

def test_signup(client, db_session):
    response = client.post(
        "/api/auth/signup",
        json={"email": "newuser@example.com", "password": "password123", "username": "newuser"}
    )
    assert response.status_code == status.HTTP_201_CREATED
    assert response.json()["email"] == "newuser@example.com"
    assert response.json()["role"] == "user"
    
    # Спробуємо зареєструвати того ж користувача ще раз
    response = client.post(
        "/api/auth/signup",
        json={"email": "newuser@example.com", "password": "password123", "username": "newuser"}
    )
    assert response.status_code == status.HTTP_409_CONFLICT

def test_confirmed_email(client, db_session):
    # Отримуємо користувача з бази даних
    user = db_session.query(models.User).filter(models.User.email == "newuser@example.com").first()
    assert user is not None
    assert user.confirmed is False
    
    # Генеруємо токен підтвердження
    token = auth_service.create_email_token({"sub": user.email})
    
    response = client.get(f"/api/auth/confirmed_email/{token}")
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {"message": "Email confirmed successfully"}
    
    # База даних повинна оновитись
    db_session.refresh(user)
    assert user.confirmed is True

def test_login(client):
    response = client.post(
        "/api/auth/login",
        data={"username": "newuser@example.com", "password": "password123"}
    )
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"

def test_login_invalid(client):
    response = client.post(
        "/api/auth/login",
        data={"username": "newuser@example.com", "password": "wrongpassword"}
    )
    assert response.status_code == status.HTTP_401_UNAUTHORIZED

def test_refresh_token(client):
    login_resp = client.post(
        "/api/auth/login",
        data={"username": "newuser@example.com", "password": "password123"}
    )
    refresh_token = login_resp.json()["refresh_token"]
    
    response = client.post(
        "/api/auth/refresh_token",
        json={"refresh_token": refresh_token}
    )
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert "access_token" in data
    assert "refresh_token" in data

def test_forgot_and_reset_password(client, db_session):
    # Запит на відновлення пароля
    response = client.post(
        "/api/auth/forgot-password",
        json={"email": "newuser@example.com"}
    )
    assert response.status_code == status.HTTP_200_OK
    
    # Створюємо токен скидання пароля
    token = auth_service.create_reset_token({"sub": "newuser@example.com"})
    
    # Скидаємо пароль
    response = client.post(
        "/api/auth/reset-password",
        json={"token": token, "new_password": "newsecurepassword"}
    )
    assert response.status_code == status.HTTP_200_OK
    
    # Входимо з новим паролем
    response = client.post(
        "/api/auth/login",
        data={"username": "newuser@example.com", "password": "newsecurepassword"}
    )
    assert response.status_code == status.HTTP_200_OK

def test_avatar_upload_restriction(client, db_session):
    # Отримуємо токен доступу для звичайного користувача
    login_resp = client.post(
        "/api/auth/login",
        data={"username": "newuser@example.com", "password": "newsecurepassword"}
    )
    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    
    # Спробуємо завантажити аватар (має повернути 403, бо роль - "user")
    file_data = {"file": ("avatar.png", b"dummy_content", "image/png")}
    response = client.patch("/api/users/avatar", headers=headers, files=file_data)
    assert response.status_code == status.HTTP_403_FORBIDDEN
    
    # Робимо користувача адміністратором
    user = db_session.query(models.User).filter(models.User.email == "newuser@example.com").first()
    user.role = "admin"
    db_session.commit()
    
    # Спробуємо знову (має пройти успішно)
    response = client.patch("/api/users/avatar", headers=headers, files=file_data)
    assert response.status_code == status.HTTP_200_OK
    assert "avatar" in response.json()

def test_contacts_operations(client, db_session):
    # Вхід від імені адміністратора
    login_resp = client.post(
        "/api/auth/login",
        data={"username": "newuser@example.com", "password": "newsecurepassword"}
    )
    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    
    # Створення контакту
    contact_data = {
        "first_name": "John",
        "last_name": "Smith",
        "email": "smith@example.com",
        "phone_number": "+380509998877",
        "birthday": "1993-08-15"
    }
    response = client.post("/api/contacts/", json=contact_data, headers=headers)
    assert response.status_code == status.HTTP_201_CREATED
    contact_id = response.json()["id"]
    
    # Читання контактів
    response = client.get("/api/contacts/", headers=headers)
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["first_name"] == "John"
    
    # Читання конкретного контакту
    response = client.get(f"/api/contacts/{contact_id}", headers=headers)
    assert response.status_code == 200
    assert response.json()["first_name"] == "John"
    
    # Оновлення контакту
    updated_data = contact_data.copy()
    updated_data["first_name"] = "Johnny"
    response = client.put(f"/api/contacts/{contact_id}", json=updated_data, headers=headers)
    assert response.status_code == 200
    assert response.json()["first_name"] == "Johnny"
    
    # Отримання днів народження
    response = client.get("/api/contacts/birthdays/", headers=headers)
    assert response.status_code == 200
    
    # Видалення контакту
    response = client.delete(f"/api/contacts/{contact_id}", headers=headers)
    assert response.status_code == 200
    
    # Читання знову (повинно повернути 404)
    response = client.get(f"/api/contacts/{contact_id}", headers=headers)
    assert response.status_code == status.HTTP_404_NOT_FOUND
