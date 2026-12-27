from sqlalchemy import (
    Column,
    String,
    Integer,
    DateTime,
    ForeignKey,
    Text,
    CheckConstraint
)

from backend.database.connection import Base
from backend.database.models import (
    generate_id,
    utc_now
)


class DishReview(Base):

    __tablename__ = "dish_reviews"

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

    order_item_id = Column(
        String(36),
        ForeignKey("order_items.id"),
        nullable=False,
        unique=True
    )

    dish_id = Column(
        String(20),
        ForeignKey("dishes.id"),
        nullable=False,
        index=True
    )

    rating = Column(
        Integer,
        nullable=False
    )

    taste_rating = Column(
        Integer,
        nullable=False
    )

    portion_rating = Column(
        Integer,
        nullable=False
    )

    spice_satisfaction = Column(
        Integer,
        nullable=False
    )

    comment = Column(Text)

    created_at = Column(
        DateTime(timezone=True),
        default=utc_now
    )

    __table_args__ = (
        CheckConstraint(
            "rating BETWEEN 1 AND 5",
            name="valid_review_rating"
        ),
        CheckConstraint(
            "taste_rating BETWEEN 1 AND 5",
            name="valid_taste_rating"
        ),
        CheckConstraint(
            "portion_rating BETWEEN 1 AND 5",
            name="valid_portion_rating"
        ),
        CheckConstraint(
            "spice_satisfaction BETWEEN 1 AND 5",
            name="valid_spice_satisfaction"
        ),
    )