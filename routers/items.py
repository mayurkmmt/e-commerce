import models
from database import get_db
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from routers.auth import get_current_user

from fastapi import APIRouter, HTTPException, Depends, Form, File, UploadFile

import cloudinary
import cloudinary.uploader

router = APIRouter(prefix="/items", tags=["Items"])

# Pydantic schema (request/response ke liye)
class ItemCreate(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    price: float = Field(gt=0)
    units: int = Field(default=500, gt=0)
    is_offer: bool | None = False


class ItemResponse(BaseModel):
    id: int
    name: str
    price: float
    units: int
    photo_url: str | None = None

    class Config:
        from_attributes = True 

# CREATE
@router.post("/", response_model = ItemResponse, status_code = 201)
async def create_item(
    name: str = Form(..., min_length=1, max_length=50),
    price: float = Form(..., gt=0),
    units: int = Form(default=500, gt=0),
    is_offer: bool = Form(False),
    image: UploadFile = File(None), 
    db: Session = Depends(get_db)
):
    photo_url = None
    if image:
        result = cloudinary.uploader.upload(image.file)
        photo_url = result["secure_url"]
    
    db_item = models.Item(
        name=name,
        price=price,
        units=units,
        is_offer=is_offer,
        photo_url=photo_url
    )
    db.add(db_item)
    db.commit()
    db.refresh(db_item)
    return db_item

# READ ALL
@router.get("/", response_model = list[ItemResponse])
def get_items(db: Session = Depends(get_db), current_user = Depends(get_current_user)):
    return db.query(models.Item).all()

# READ ONE
@router.get("/{item_id}", response_model = ItemResponse)
def get_item(item_id: int, db: Session = Depends(get_db), current_user = Depends(get_current_user)):
    item = db.query(models.Item).filter(models.Item.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    return item

# DELETE
@router.delete("/{item_id}", status_code = 200)
def delete_item(item_id: int, db: Session = Depends(get_db), current_user = Depends(get_current_user)):
    item = db.query(models.Item).filter(models.Item.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    db.delete(item)
    db.commit()
    return {"message": "Item deleted"}

# UPDATE
@router.put("/{item_id}", response_model=ItemResponse)
async def update_item(
    item_id: int,
    name: str = Form(..., min_length=1, max_length=50),
    price: float = Form(..., gt=0),
    units: int = Form(default=500, gt=0),
    is_offer: bool = Form(False),
    image: UploadFile = File(None),  
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    item = db.query(models.Item).filter(models.Item.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")

    # Agar nayi image aayi to upload karo, warna purani rakho
    if image and image.filename:
        result = cloudinary.uploader.upload(image.file, folder="item_images")
        item.photo_url = result["secure_url"]

    item.name = name
    item.price = price
    item.units = units
    item.is_offer = is_offer

    db.commit()
    db.refresh(item)
    return item