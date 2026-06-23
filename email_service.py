from pathlib import Path
from fastapi_mail import ConnectionConfig, FastMail, MessageSchema, MessageType
from pydantic import EmailStr
from config import settings
from auth_service import auth_service

conf = ConnectionConfig(
    MAIL_USERNAME=settings.mail_username,
    MAIL_PASSWORD=settings.mail_password,
    MAIL_FROM=settings.mail_from,
    MAIL_PORT=settings.mail_port,
    MAIL_SERVER=settings.mail_server,
    MAIL_FROM_NAME=settings.mail_from_name,
    MAIL_STARTTLS=True,
    MAIL_SSL_TLS=False,
    USE_CREDENTIALS=True,
    VALIDATE_CERTS=True,
    TEMPLATE_FOLDER=Path(__file__).parent / 'templates'
)

async def send_verification_email(email: EmailStr, username: str, host: str):
    """
    Надсилає користувачеві електронний лист для підтвердження реєстрації.
    """
    try:
        token = auth_service.create_email_token({"sub": email})
        message = MessageSchema(
            subject="Confirm your email",
            recipients=[email],
            template_body={"username": username, "host": host, "token": token},
            subtype=MessageType.html
        )
        fm = FastMail(conf)
        await fm.send_message(message, template_name="email_verification.html")
    except Exception as e:
        print(f"Error sending verification email: {e}")

async def send_reset_password_email(email: EmailStr, username: str, host: str):
    """
    Надсилає користувачеві електронний лист із посиланням для скидання пароля.
    """
    try:
        token = auth_service.create_reset_token({"sub": email})
        message = MessageSchema(
            subject="Reset your password",
            recipients=[email],
            template_body={"username": username, "host": host, "token": token},
            subtype=MessageType.html
        )
        fm = FastMail(conf)
        await fm.send_message(message, template_name="reset_password.html")
    except Exception as e:
        print(f"Error sending reset password email: {e}")

