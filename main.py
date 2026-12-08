# The actual endpoints that uses all the classes
from fastapi import Depends, FastAPI, HTTPException, Query 
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session 
from auth import create_access_token, hash_password, require_admin, get_current_user, verify_password
from database import get_db
from models import Order, User, Product, Role
from schemas import OrderCreate, OrderOut, OrderUpdate, ProductOut, Token, UserOut, UserCreate, OrderStatus

app = FastAPI(title="Orders API")

@app.post("/register", response_model=UserOut, status_code=201)
def register(payload: UserCreate, db: Session = Depends(get_db)):
    email = db.query(User).filter(User.email == payload.email).first()  # 1. Reject duplicate emails
    if email is not None: 
        raise HTTPException(status_code=409, detail="Email already taken")

    user = User( # 2. Hash the password and build the user
        email=payload.email,
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name,
        role=Role.customer,
    )
   
    db.add(user) # 3. Save it (the IntegrityError catch handles two signups at the same moment)
    try:
        db.commit()
    except IntegrityError: 
        db.rollback()
        raise HTTPException(status_code=409, detail="Email already registered")
    db.refresh(user) 

    return user   


# Login: Swagger's "Authorize" button posts username (= your email) + password here
@app.post("/token", response_model=Token)
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == form.username).first()
    if user is None or not verify_password(form.password, user.hashed_password):
        raise HTTPException(
            status_code=401,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return {"access_token": create_access_token(user.id), "token_type": "bearer"}


@app.get("/me", response_model=UserOut)
def read_me(current_user: User = Depends(get_current_user)):
    return current_user

# Create order
@app.post("/orders", response_model=OrderOut, status_code=201)
def create_order(
    payload: OrderCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    product = db.get(Product, payload.product_id)
    if product is None:
        raise HTTPException(status_code=400, detail="Product does not exist")

    order = Order(
        **payload.model_dump(),
        user_id=current_user.id,
        status="pending",
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    return order

# List orders: customers see their own, admins see all.
@app.get("/orders", response_model=list[OrderOut], status_code=200)
def list_orders(
    skip: int = Query(0, ge=0),
    limit: int = Query(10, ge=1, le=100),  # capped at 100 per page
    status: OrderStatus | None = None,
    product_id: int | None = None,
    user_id: int | None = None,  # admin-only filter; ignored for regular users
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Order)

    if current_user.role == Role.admin:
        # Admins see all orders, optionally narrowed to one user
        if user_id is not None:
            query = query.filter(Order.user_id == user_id)
    else:
        # Regular users only ever see their own orders
        query = query.filter(Order.user_id == current_user.id)

    if status is not None:
        query = query.filter(Order.status == status)
    if product_id is not None:
        query = query.filter(Order.product_id == product_id)

    return query.order_by(Order.id).offset(skip).limit(limit).all()

# Get one order
@app.get("/orders/{order_id}", response_model=OrderOut, status_code=200)  
def get_order(
    order_id: int, 
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)):  

    order = db.get(Order, order_id)
    if order is None:
      raise HTTPException(status_code=404, detail="Order not found")
    if order.user_id != current_user.id and current_user.role != Role.admin:
      raise HTTPException(status_code=403, detail="Not allowed to view this order")
    return order

# Update order
@app.patch("/orders/{order_id}", response_model=OrderOut, status_code=200)
def update_order(order_id: int,payload: OrderUpdate,db: Session = Depends(get_db),current_user: User = Depends(get_current_user),
):
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.user_id != current_user.id and current_user.role != Role.admin:
        raise HTTPException(status_code=403, detail="Not allowed to modify this order")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(order, field, value)

    db.commit()
    db.refresh(order)
    return order

# Delete order
@app.delete("/orders/{order_id}", status_code=204)
def delete_order(order_id: int, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
   order = db.get(Order, order_id)

   if order is None:
      raise HTTPException(status_code=404, detail="Order not found")
   db.delete(order)
   db.commit()

# Get list of products
@app.get("/products", response_model=list[ProductOut], status_code=200)
def list_products(
    skip: int = Query(0, ge=0),
    limit: int = Query(10, ge=1, le=100),
    name: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Product)
    if name is not None:
        query = query.filter(Product.name.ilike(f"%{name}%"))

    return query.order_by(Product.id).offset(skip).limit(limit).all()

# Get one product
@app.get("/products/{product_id}", response_model=ProductOut, status_code=200)
def get_product(
    product_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):  
     
    product = db.get(Product, product_id)
    if product is None:
         raise HTTPException(status_code=404, detail="Product not found")
    return product

