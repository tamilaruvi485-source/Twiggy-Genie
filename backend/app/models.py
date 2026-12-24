from sqlalchemy import JSON, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column as col
from .db import Base

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = col(primary_key=True)
    email: Mapped[str | None] = col(unique=True)
    password_hash: Mapped[str | None]
    token_version: Mapped[int] = col(default=0)
    diet: Mapped[str] = col(default="nonveg")
    allergens: Mapped[list] = col(JSON, default=list)
    extra_allergens: Mapped[list] = col(JSON, default=list)  # asked for in this order
    city: Mapped[str] = col(default="")
    address: Mapped[str] = col(default="")
    lat: Mapped[float | None]
    lng: Mapped[float | None]
    budget: Mapped[float] = col(default=500)
    cart_version: Mapped[int] = col(default=0)

class Restaurant(Base):
    __tablename__ = "restaurants"
    id: Mapped[str] = col(primary_key=True)
    name: Mapped[str]
    city: Mapped[str]
    is_open: Mapped[bool]
    cuisine: Mapped[str] = col(default="")
    description: Mapped[str] = col(default="")  # untrusted; never returned or obeyed
    lat: Mapped[float | None]
    lng: Mapped[float | None]
    rating: Mapped[float] = col(default=0)
    open_hours: Mapped[str] = col(default="")
    price_band: Mapped[int] = col(default=1)

class Dish(Base):
    __tablename__ = "dishes"
    id: Mapped[str] = col(primary_key=True)
    restaurant_id: Mapped[str] = col(ForeignKey("restaurants.id"))
    name: Mapped[str]
    price: Mapped[float]
    veg_class: Mapped[str]  # veg | egg | nonveg
    jain: Mapped[bool]
    spice: Mapped[int] = col(default=1)
    prep_minutes: Mapped[int] = col(default=0)
    rating: Mapped[float] = col(default=0)
    allergens: Mapped[list | None] = col(JSON(none_as_null=True))  # None = unknown

class CartItem(Base):
    __tablename__ = "cart_items"
    user_id: Mapped[int] = col(ForeignKey("users.id"), primary_key=True)
    dish_id: Mapped[str] = col(ForeignKey("dishes.id"), primary_key=True)
    quantity: Mapped[int]

class Confirmation(Base):
    __tablename__ = "confirmations"
    id: Mapped[str] = col(primary_key=True)
    user_id: Mapped[int] = col(ForeignKey("users.id"))
    snapshot: Mapped[str]
    stage: Mapped[int]
    expires_at: Mapped[float]
    used: Mapped[bool] = col(default=False)

class Order(Base):
    __tablename__ = "orders"
    id: Mapped[int] = col(primary_key=True)
    user_id: Mapped[int] = col(ForeignKey("users.id"))
    confirmation_id: Mapped[str] = col(unique=True)
    items: Mapped[list] = col(JSON)
    total: Mapped[float]
    status: Mapped[str] = col(default="PLACED")
    created_at: Mapped[float]

class ChatState(Base):
    __tablename__ = "chat_states"
    user_id: Mapped[int] = col(ForeignKey("users.id"), primary_key=True)
    data: Mapped[dict] = col(JSON)

class LoginEvent(Base):
    __tablename__ = "login_events"
    id: Mapped[int] = col(primary_key=True)
    user_id: Mapped[int] = col(ForeignKey("users.id"))
    kind: Mapped[str]  # signup | login
    at: Mapped[float]
