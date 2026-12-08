# Shapes of the data going in and out (requests and responses)
from datetime import datetime
from enum import Enum
from pydantic import BaseModel, ConfigDict, EmailStr, Field


# USERS
class UserCreate(BaseModel):
    full_name: str = Field(min_length=1)
    email: EmailStr
    password: str = Field(min_length=6, max_length=72)

class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: EmailStr
    full_name: str
    role: str
    created_at: datetime


# LOGIN
class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


# ORDERS
class OrderStatus(str, Enum):
    pending = "pending"
    paid = "paid"
    shipped = "shipped"
    delivered = "delivered"
    cancelled = "cancelled"

class OrderCreate(BaseModel):
    product_id: int
    quantity: int = Field(gt=0)

class OrderUpdate(BaseModel):
    quantity: int | None = Field(default=None, gt=0)
    status: OrderStatus | None = None

class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int
    product_id: int
    quantity: int
    status: str
    created_at: datetime


# PRODUCTS
class CreateProduct(BaseModel):
    name: str
    category: str
    description: str | None = None
    price: float = Field(ge=0)
    stock: int = Field(default=0, ge=0)

class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    category: str
    description: str | None = None
    price: float
    stock: int
    created_at: datetime