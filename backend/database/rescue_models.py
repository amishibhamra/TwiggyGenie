from sqlalchemy import (
    Column,
    String,
    Integer,
    DateTime,
    Boolean,
    ForeignKey,
    CheckConstraint
)

from backend.database.connection import Base

from backend.database.models import (
    generate_id,
    utc_now
)


class SurplusOffer(Base):

    __tablename__ = "surplus_offers"

    id = Column(
        String(36),
        primary_key=True,
        default=generate_id
    )

    dish_id = Column(
        String(20),
        ForeignKey("dishes.id"),
        nullable=False,
        unique=True,
        index=True
    )

    initial_stock = Column(
        Integer,
        nullable=False
    )

    remaining_stock = Column(
        Integer,
        nullable=False
    )

    starts_at = Column(
        DateTime(timezone=True),
        nullable=False
    )

    closing_at = Column(
        DateTime(timezone=True),
        nullable=False
    )

    expires_at = Column(
        DateTime(timezone=True),
        nullable=False
    )

    is_active = Column(
        Boolean,
        default=True,
        nullable=False
    )

    created_at = Column(
        DateTime(timezone=True),
        default=utc_now
    )

    __table_args__ = (

        CheckConstraint(
            "initial_stock > 0",
            name="valid_surplus_initial_stock"
        ),

        CheckConstraint(
            "remaining_stock >= 0",
            name="valid_surplus_remaining_stock"
        ),

        CheckConstraint(
            "remaining_stock <= initial_stock",
            name="valid_surplus_stock_limit"
        ),

        CheckConstraint(
            "starts_at < expires_at",
            name="valid_surplus_time"
        ),

        CheckConstraint(
            "expires_at <= closing_at",
            name="valid_surplus_closing_time"
        ),
    )