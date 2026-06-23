from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base
from sqlalchemy.orm import sessionmaker
from config import settings

engine = create_engine(settings.database_url)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

def get_db():
    """
    Генератор сесії бази даних. Забезпечує закриття сесії після завершення запиту.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

