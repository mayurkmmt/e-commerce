import os
import models
from database import get_db
from sqlalchemy.orm import Session
from routers.auth import get_current_user, pwd_context, UserResponse
from fastapi import APIRouter, HTTPException, Depends, UploadFile, File
from pydantic import BaseModel, Field, EmailStr

import cloudinary
import cloudinary.uploader

router = APIRouter(prefix="/users", tags=["Users"])

# Cloudinary config
cloudinary.config(
    cloud_name=os.getenv("CLOUDINARY_CLOUD_NAME"),
    api_key=os.getenv("CLOUDINARY_API_KEY"),
    api_secret=os.getenv("CLOUDINARY_API_SECRET")
)

class UserUpdate(BaseModel):
    username: str | None = Field(None, min_length=3, max_length=50)
    email: EmailStr | None = None
    password: str | None = Field(None, min_length=6, max_length=72)
    
    


@router.get("/me", response_model=UserResponse)
def get_me(current_user = Depends(get_current_user)):
    return current_user  


@router.put("/me", response_model=UserResponse)
def update_me(
    user_update: UserUpdate,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    if user_update.username:
        existing = db.query(models.User).filter(
            models.User.username == user_update.username,
            models.User.id != current_user.id  # ✅ khud ko exclude karo
        ).first()
        if existing:
            raise HTTPException(status_code=400, detail="Username already taken")
        current_user.username = user_update.username

    if user_update.email:
        current_user.email = user_update.email

    if user_update.password:
        current_user.hashed_password = pwd_context.hash(user_update.password[:72])

    db.commit()
    db.refresh(current_user)
    return current_user


@router.delete("/me", status_code=204)
def delete_me(
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    db.delete(current_user)
    db.commit()


@router.post("/me/upload-photo", response_model=UserResponse)
def upload_photo(
    file: UploadFile = File(...),
    current_user = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if file.content_type not in ["image/jpeg", "image/png"]:
        raise HTTPException(status_code=400, detail="Sirf JPEG/PNG allow hai!")

    result = cloudinary.uploader.upload(
        file.file,
        folder="profile_photos",
        public_id=f"user_{current_user.id}",
        overwrite=True
    )

    current_user.image_url = result["secure_url"]
    db.commit()
    db.refresh(current_user)

    return current_user  