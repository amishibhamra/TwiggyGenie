from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import (
    Column,
    String,
    Integer,
    Float,
    Boolean,
    DateTime,
    ForeignKey,
    JSON,
    Text,
    CheckConstraint,
    UniqueConstraint
)

from backend.database.connection import Base


def generate_id():
    return str(uuid4())


def utc_now():
    return datetime.now(timezone.utc)


# 1. Users
class User(Base):
    __tablename__ = "users"

    id = Column(
        String(36),
        primary_key=True,
        default=generate_id
    )

    email = Column(
        String(255),
        unique=True,
        nullable=False,
        index=True
    )

    password_hash = Column(
        String(255),
        nullable=False
    )

    is_active = Column(Boolean, default=True)

    created_at = Column(
        DateTime(timezone=True),
        default=utc_now
    )


# 2. User profiles
class UserProfile(Base):
    __tablename__ = "user_profiles"

    user_id = Column(
        String(36),
        ForeignKey("users.id"),
        primary_key=True
    )

    name = Column(String(100))

    city = Column(String(100), nullable=False)

    diet = Column(
        String(20),
        default="nonveg",
        nullable=False
    )

    allergens = Column(
        JSON,
        default=list,
        nullable=False
    )

    budget = Column(
        Integer,
        default=500,
        nullable=False
    )

    __table_args__ = (
        CheckConstraint(
            "budget >= 0",
            name="valid_user_budget"
        ),
        CheckConstraint(
            "diet IN ('veg', 'jain', "
            "'eggetarian', 'nonveg')",
            name="valid_user_diet"
        ),
    )


# 3. Delivery addresses
class Address(Base):
    __tablename__ = "addresses"

    id = Column(
        String(36),
        primary_key=True,
        default=generate_id
    )

    user_id = Column(
        String(36),
        ForeignKey("users.id"),
        nullable=False,
        index=True
    )

    label = Column(String(50), default="Home")

    address = Column(Text, nullable=False)

    city = Column(String(100), nullable=False)

    latitude = Column(Float, nullable=False)

    longitude = Column(Float, nullable=False)

    is_default = Column(Boolean, default=False)


# 4. Restaurants
class Restaurant(Base):
    __tablename__ = "restaurants"

    id = Column(String(20), primary_key=True)

    name = Column(String(255), nullable=False)

    city = Column(
        String(100),
        nullable=False,
        index=True
    )

    cuisine = Column(JSON, nullable=False)

    description = Column(Text)

    lat = Column(Float, nullable=False)

    lng = Column(Float, nullable=False)

    rating = Column(Float)

    open_hours = Column(JSON)

    is_open = Column(
        Boolean,
        default=True,
        nullable=False
    )

    price_band = Column(JSON)


# 5. Dishes
class Dish(Base):
    __tablename__ = "dishes"

    id = Column(String(20), primary_key=True)

    restaurant_id = Column(
        String(20),
        ForeignKey("restaurants.id"),
        nullable=False,
        index=True
    )

    name = Column(String(255), nullable=False)

    veg_type = Column(String(20), nullable=False)

    jain_friendly = Column(
        Boolean,
        default=False,
        nullable=False
    )

    spice_level = Column(Integer, nullable=False)

    allergens = Column(
        JSON,
        default=list,
        nullable=False
    )

    price = Column(Integer, nullable=False)

    prep_minutes = Column(Integer, nullable=False)

    rating = Column(Float)

    __table_args__ = (
        CheckConstraint(
            "price >= 0",
            name="valid_dish_price"
        ),
        CheckConstraint(
            "spice_level BETWEEN 0 AND 5",
            name="valid_spice_level"
        ),
        CheckConstraint(
            "prep_minutes >= 0",
            name="valid_prep_time"
        ),
        CheckConstraint(
            "veg_type IN ('veg', 'egg', 'nonveg')",
            name="valid_dish_type"
        ),
    )


# 6. Shopping carts
class Cart(Base):
    __tablename__ = "carts"

    id = Column(
        String(36),
        primary_key=True,
        default=generate_id
    )

    user_id = Column(
        String(36),
        ForeignKey("users.id"),
        unique=True,
        nullable=False
    )

    version = Column(
        Integer,
        default=1,
        nullable=False
    )

    updated_at = Column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now
    )


# 7. Cart items
class CartItem(Base):
    __tablename__ = "cart_items"

    id = Column(
        String(36),
        primary_key=True,
        default=generate_id
    )

    cart_id = Column(
        String(36),
        ForeignKey("carts.id"),
        nullable=False,
        index=True
    )

    dish_id = Column(
        String(20),
        ForeignKey("dishes.id"),
        nullable=False
    )

    quantity = Column(
        Integer,
        default=1,
        nullable=False
    )

    __table_args__ = (
        CheckConstraint(
            "quantity > 0",
            name="valid_cart_quantity"
        ),
        UniqueConstraint(
            "cart_id",
            "dish_id",
            name="unique_cart_dish"
        ),
    )


# 8. Order confirmations
class OrderConfirmation(Base):
    __tablename__ = "order_confirmations"

    id = Column(
        String(36),
        primary_key=True,
        default=generate_id
    )

    user_id = Column(
        String(36),
        ForeignKey("users.id"),
        nullable=False,
        index=True
    )

    cart_id = Column(
        String(36),
        ForeignKey("carts.id"),
        nullable=False
    )

    cart_version = Column(Integer, nullable=False)

    snapshot = Column(JSON, nullable=False)

    total = Column(Integer, nullable=False)

    expires_at = Column(
        DateTime(timezone=True),
        nullable=False
    )

    used = Column(Boolean, default=False)

    created_at = Column(
        DateTime(timezone=True),
        default=utc_now
    )


# 9. Orders
class Order(Base):
    __tablename__ = "orders"

    id = Column(
        String(36),
        primary_key=True,
        default=generate_id
    )

    user_id = Column(
        String(36),
        ForeignKey("users.id"),
        nullable=False,
        index=True
    )

    confirmation_id = Column(
        String(36),
        ForeignKey("order_confirmations.id"),
        unique=True,
        nullable=False
    )

    status = Column(
        String(30),
        default="PLACED",
        nullable=False
    )

    total = Column(Integer, nullable=False)

    delivery_address = Column(JSON, nullable=False)

    estimated_delivery_minutes = Column(Integer)

    created_at = Column(
        DateTime(timezone=True),
        default=utc_now
    )

    __table_args__ = (
        CheckConstraint(
            "total >= 0",
            name="valid_order_total"
        ),
        CheckConstraint(
            "status IN ('PLACED', 'ACCEPTED', "
            "'PREPARING', 'OUT_FOR_DELIVERY', "
            "'DELIVERED', 'CANCELLED')",
            name="valid_order_status"
        ),
    )


# 10. Order items
class OrderItem(Base):
    __tablename__ = "order_items"

    id = Column(
        String(36),
        primary_key=True,
        default=generate_id
    )

    order_id = Column(
        String(36),
        ForeignKey("orders.id"),
        nullable=False,
        index=True
    )

    dish_id = Column(
        String(20),
        ForeignKey("dishes.id"),
        nullable=False
    )

    dish_name = Column(String(255), nullable=False)

    quantity = Column(Integer, nullable=False)

    unit_price = Column(Integer, nullable=False)

    __table_args__ = (
        CheckConstraint(
            "quantity > 0",
            name="valid_order_quantity"
        ),
        CheckConstraint(
            "unit_price >= 0",
            name="valid_order_item_price"
        ),
    )


# 11. Order status history
class OrderStatusHistory(Base):
    __tablename__ = "order_status_history"

    id = Column(
        String(36),
        primary_key=True,
        default=generate_id
    )

    order_id = Column(
        String(36),
        ForeignKey("orders.id"),
        nullable=False,
        index=True
    )

    status = Column(String(30), nullable=False)

    timestamp = Column(
        DateTime(timezone=True),
        default=utc_now
    )