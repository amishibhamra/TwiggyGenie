from fastapi import (
    APIRouter,
    Depends,
    HTTPException
)

from pydantic import BaseModel, Field

from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from backend.database.connection import get_db

from backend.database.models import (
    User,
    Order,
    OrderItem
)

from backend.database.bonus_models import DishReview

from backend.core.dependencies import get_current_user

from backend.services.taste_service import (
    get_taste_profile
)


router = APIRouter(
    prefix="/api/reviews",
    tags=["Twiggy Taste"]
)


class ReviewRequest(BaseModel):

    order_item_id: str = Field(
        min_length=1,
        max_length=36
    )

    rating: int = Field(ge=1, le=5)

    taste_rating: int = Field(ge=1, le=5)

    portion_rating: int = Field(ge=1, le=5)

    spice_satisfaction: int = Field(
        ge=1,
        le=5
    )

    comment: str | None = Field(
        default=None,
        max_length=1000
    )


@router.post("", status_code=201)
def submit_review(
    data: ReviewRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    result = (
        db.query(OrderItem, Order)
        .join(
            Order,
            Order.id == OrderItem.order_id
        )
        .filter(
            OrderItem.id == data.order_item_id,
            Order.user_id == current_user.id
        )
        .first()
    )

    if result is None:

        raise HTTPException(
            status_code=404,
            detail="Order item not found"
        )

    item, order = result

    if order.status != "DELIVERED":

        raise HTTPException(
            status_code=409,
            detail=(
                "Only delivered food can be reviewed"
            )
        )

    existing = (
        db.query(DishReview)
        .filter(
            DishReview.order_item_id == item.id
        )
        .first()
    )

    if existing:

        raise HTTPException(
            status_code=409,
            detail="This item has already been reviewed"
        )

    review = DishReview(
        user_id=current_user.id,
        order_item_id=item.id,
        dish_id=item.dish_id,
        rating=data.rating,
        taste_rating=data.taste_rating,
        portion_rating=data.portion_rating,
        spice_satisfaction=data.spice_satisfaction,
        comment=data.comment
    )

    db.add(review)

    try:

        db.commit()

    except IntegrityError:

        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Review could not be saved or already exists"
        )

    db.refresh(review)

    return {
        "review_id": review.id,
        "dish_id": review.dish_id,
        "dish_name": item.dish_name,
        "rating": review.rating,
        "verified_purchase": True,
        "message": (
            "Thank you. Your taste profile has been updated."
        )
    }


@router.get("/eligible")
def eligible_reviews(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    items = (
        db.query(OrderItem, Order)
        .join(
            Order,
            Order.id == OrderItem.order_id
        )
        .outerjoin(
            DishReview,
            DishReview.order_item_id == OrderItem.id
        )
        .filter(
            Order.user_id == current_user.id,
            Order.status == "DELIVERED",
            DishReview.id.is_(None)
        )
        .all()
    )

    return {
        "items": [
            {
                "order_id": order.id,
                "order_item_id": item.id,
                "dish_id": item.dish_id,
                "dish_name": item.dish_name,
                "quantity": item.quantity
            }
            for item, order in items
        ]
    }


@router.get("/me")
def my_reviews(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    reviews = (
        db.query(DishReview)
        .filter(
            DishReview.user_id == current_user.id
        )
        .order_by(
            DishReview.created_at.desc()
        )
        .all()
    )

    return {
        "total_reviews": len(reviews),
        "reviews": [
            {
                "review_id": review.id,
                "dish_id": review.dish_id,
                "rating": review.rating,
                "taste_rating": review.taste_rating,
                "portion_rating": review.portion_rating,
                "spice_satisfaction":
                    review.spice_satisfaction,
                "comment": review.comment,
                "created_at": review.created_at
            }
            for review in reviews
        ]
    }


@router.get("/taste-profile")
def taste_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    return get_taste_profile(
        db,
        current_user.id
    )    