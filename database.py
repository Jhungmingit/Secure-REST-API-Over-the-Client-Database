# The main database 
import os                           
from dotenv import load_dotenv       
from sqlalchemy import create_engine 
from sqlalchemy.orm import DeclarativeBase, sessionmaker, Session 
from collections.abc import Generator 

load_dotenv() # opens .env and copies DATABASE_URL= 

DATABASE_URL = os.environ["DATABASE_URL"] # here we use [...] brackets instead of get() which is good for this situation because it crashes immediatly if the variable is missing
engine = create_engine(DATABASE_URL, pool_pre_ping=True)


SessionLocal = sessionmaker(
    autoflush=False,                   # sqlalchemy wont automatically send pending changes 
    bind=engine,                       # which database this session talks to
)

class Base(DeclarativeBase):
    pass 

def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try: 
        yield db
    finally: 
        db.close()