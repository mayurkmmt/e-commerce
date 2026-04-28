import os
import models

from jose import jwt, JWTError
from database import get_db
from dotenv import load_dotenv

from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from fastapi_mail import FastMail, MessageSchema, ConnectionConfig

from sqlalchemy.orm import Session
from pydantic import BaseModel, Field, EmailStr
from passlib.context import CryptContext
from datetime import datetime, timedelta

router = APIRouter(prefix="/auth", tags=["Auth"])
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

load_dotenv()
SECRET_KEY = os.getenv("SECRET_KEY")
ALGORITHM = os.getenv("ALGORITHM", "HS256")

# Mail config
mail_config = ConnectionConfig(
    MAIL_USERNAME=os.getenv("MAIL_USERNAME"),
    MAIL_PASSWORD=os.getenv("MAIL_PASSWORD"),
    MAIL_FROM=os.getenv("MAIL_FROM"),
    MAIL_PORT=587,
    MAIL_SERVER="smtp.gmail.com",
    MAIL_STARTTLS=True,
    MAIL_SSL_TLS=False,
    MAIL_DEBUG=True,
    USE_CREDENTIALS=True
)

class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    email: EmailStr 
    password: str = Field(min_length=6, max_length=72)

class UserResponse(BaseModel):
    id: int
    username: str
    email: str  
    image_url: str | None = None

    class Config:
        from_attributes = True

# Background task
async def send_welcome_email(username: str, email: str):
    html_content = f"""
    <html>
        <body>
            <h1>Welcome {username}! 🎉</h1>
            <img src="https://images.unsplash.com/photo-1613089566490-ec5b9a7d4a60?w=600&auto=format&fit=crop&q=60&ixlib=rb-4.1.0&ixid=M3wxMjA3fDB8MHxzZWFyY2h8MTl8fEhlbGxvJTIwd2VsY29tZXxlbnwwfHwwfHx8MA%3D%3D" width="300"/>
            <p>Glad to have you onboard!</p>
        </body>
    </html>
    """
    message = MessageSchema(
        subject="Welcome! 🎉",
        recipients=[email],
        body=html_content,
        subtype="html"  
    )
    fm = FastMail(mail_config)
    await fm.send_message(message)


# REGISTER
@router.post("/register", response_model=UserResponse, status_code=201)
def register(user: UserCreate, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    existing = db.query(models.User).filter(
        models.User.username == user.username
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Username already taken")

    # Truncate password to 72 bytes for bcrypt
    password_truncated = user.password.encode()[:72].decode('utf-8', errors='ignore')
    hashed = pwd_context.hash(password_truncated)
    db_user = models.User(username=user.username, email=user.email, hashed_password=hashed)
    db.add(db_user)
    db.commit()
    db.refresh(db_user)

    background_tasks.add_task(send_welcome_email, user.username, user.email) 

    return db_user

# LOGIN
@router.post("/login")
# user: UserCreate ko replace karke ye likhein:
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    
    # Ab user.username ki jagah form_data.username use hoga
    db_user = db.query(models.User).filter(
        models.User.username == form_data.username
    ).first()

    # Password verify karne ke liye form_data.password use karein
    # Truncate password to 72 bytes for bcrypt
    password_truncated = form_data.password.encode()[:72].decode('utf-8', errors='ignore')
    if not db_user or not pwd_context.verify(password_truncated, db_user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    expire = datetime.utcnow() + timedelta(minutes=int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES")))
    token = jwt.encode(
        {"sub": db_user.username, "exp": expire},
        SECRET_KEY,
        algorithm=ALGORITHM
    )
    return {"access_token": token, "token_type": "bearer"}


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username = payload.get("sub")
        if username is None:
            raise HTTPException(status_code=401, detail="Invalid token")
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

    user = db.query(models.User).filter(models.User.username == username).first()
    if user is None:
        raise HTTPException(status_code=401, detail="User not found")

    return user

