import pytest
from unittest.mock import MagicMock, patch
from datetime import date, timedelta
from sqlalchemy.orm import Session

import crud
import models
import schemas

@pytest.fixture
def mock_session():
    """
    Фікстура для отримання моку сесії бази даних.
    """
    return MagicMock(spec=Session)

@pytest.fixture
def test_user():
    """
    Фікстура для отримання тестового користувача.
    """
    return models.User(id=1, email="test@example.com", username="tester", confirmed=True, role="user")

def test_get_contact(mock_session, test_user):
    # Налаштовуємо повернення значення з query.filter.first
    contact = models.Contact(id=1, first_name="John", last_name="Doe", user_id=test_user.id)
    mock_session.query().filter().first.return_value = contact
    
    result = crud.get_contact(mock_session, contact_id=1, user=test_user)
    assert result == contact
    assert result.first_name == "John"

def test_get_contact_by_email(mock_session, test_user):
    contact = models.Contact(id=1, first_name="John", email="john@example.com", user_id=test_user.id)
    mock_session.query().filter().first.return_value = contact
    
    result = crud.get_contact_by_email(mock_session, email="john@example.com", user=test_user)
    assert result == contact

def test_get_contacts(mock_session, test_user):
    contacts = [
        models.Contact(id=1, first_name="John", user_id=test_user.id),
        models.Contact(id=2, first_name="Jane", user_id=test_user.id)
    ]
    mock_session.query().filter().offset().limit().all.return_value = contacts
    
    result = crud.get_contacts(mock_session, user=test_user, skip=0, limit=10)
    assert len(result) == 2
    assert result == contacts

def test_create_contact(mock_session, test_user):
    contact_data = schemas.ContactCreate(
        first_name="Alice",
        last_name="Smith",
        email="alice@example.com",
        phone_number="+380991112233",
        birthday=date(1990, 5, 20),
        additional_info="Test info"
    )
    
    result = crud.create_contact(mock_session, contact=contact_data, user=test_user)
    assert result.first_name == "Alice"
    assert result.user_id == test_user.id
    assert mock_session.add.called
    assert mock_session.commit.called
    assert mock_session.refresh.called

def test_update_contact(mock_session, test_user):
    existing_contact = models.Contact(id=1, first_name="OldName", user_id=test_user.id)
    mock_session.query().filter().first.return_value = existing_contact
    
    update_data = schemas.ContactUpdate(
        first_name="NewName",
        last_name="Smith",
        email="new@example.com",
        phone_number="+380991112233",
        birthday=date(1990, 5, 20),
        additional_info="Updated"
    )
    
    result = crud.update_contact(mock_session, contact_id=1, contact=update_data, user=test_user)
    assert result == existing_contact
    assert result.first_name == "NewName"
    assert mock_session.commit.called

def test_delete_contact(mock_session, test_user):
    contact = models.Contact(id=1, first_name="John", user_id=test_user.id)
    mock_session.query().filter().first.return_value = contact
    
    result = crud.delete_contact(mock_session, contact_id=1, user=test_user)
    assert result == contact
    assert mock_session.delete.called
    assert mock_session.commit.called

def test_get_upcoming_birthdays(mock_session, test_user):
    today = date.today()
    # Створюємо дату народження через 3 дні
    bday_soon = today + timedelta(days=3)
    # Створюємо дату народження через 10 днів
    bday_far = today + timedelta(days=10)
    
    contacts = [
        models.Contact(id=1, first_name="Soon", birthday=date(1990, bday_soon.month, bday_soon.day), user_id=test_user.id),
        models.Contact(id=2, first_name="Far", birthday=date(1995, bday_far.month, bday_far.day), user_id=test_user.id)
    ]
    mock_session.query().filter().all.return_value = contacts
    
    result = crud.get_upcoming_birthdays(mock_session, user=test_user)
    assert len(result) == 1
    assert result[0].first_name == "Soon"

def test_get_user_by_email(mock_session):
    user = models.User(id=1, email="test@example.com")
    mock_session.query().filter().first.return_value = user
    
    result = crud.get_user_by_email(mock_session, email="test@example.com")
    assert result == user

def test_create_user(mock_session):
    user_data = schemas.UserCreate(email="newuser@example.com", password="password123", username="newuser")
    
    with patch("crud.auth_service.get_password_hash", return_value="hashed_password"):
        result = crud.create_user(mock_session, user=user_data)
        assert result.email == "newuser@example.com"
        assert result.password == "hashed_password"
        assert result.role == "user"
        assert mock_session.add.called
        assert mock_session.commit.called

def test_confirm_email(mock_session):
    user = models.User(id=1, email="test@example.com", confirmed=False)
    mock_session.query().filter().first.return_value = user
    
    result = crud.confirm_email(mock_session, email="test@example.com")
    assert result.confirmed is True
    assert mock_session.commit.called

def test_update_avatar(mock_session):
    user = models.User(id=1, email="test@example.com", avatar="old_avatar")
    mock_session.query().filter().first.return_value = user
    
    result = crud.update_avatar(mock_session, email="test@example.com", avatar_url="new_avatar")
    assert result.avatar == "new_avatar"
    assert mock_session.commit.called

def test_update_password(mock_session):
    user = models.User(id=1, email="test@example.com", password="old_password")
    mock_session.query().filter().first.return_value = user
    
    with patch("crud.auth_service.get_password_hash", return_value="new_hashed_password"):
        result = crud.update_password(mock_session, email="test@example.com", new_password="new_password")
        assert result.password == "new_hashed_password"
        assert mock_session.commit.called
