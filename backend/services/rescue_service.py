from datetime import datetime, timezone

from sqlalchemy import select, update

from fastapi import HTTPException

from backend.database.rescue_models import SurplusOffer


def normalize_datetime(value):

    if value.tzinfo is None:

        return value.replace(
            tzinfo=timezone.utc
        )

    return value.astimezone(
        timezone.utc
    )


def calculate_discount(minutes_remaining):

    if minutes_remaining <= 0:
        return 0

    if minutes_remaining <= 15:
        return 50

    if minutes_remaining <= 30:
        return 30

    if minutes_remaining <= 60:
        return 15

    return 0


def calculate_discounted_price(
    original_price,
    discount_percent
):

    if original_price == 0:
        return 0

    return max(
        1,
        original_price
        * (100 - discount_percent)
        // 100
    )


def get_price_quote(
    db,
    dish,
    restaurant,
    quantity=1,
    now=None
):

    now = normalize_datetime(
        now or datetime.now(timezone.utc)
    )

    regular = {
        "dish_id": dish.id,
        "unit_price": dish.price,
        "original_price": dish.price,
        "discount_percent": 0,
        "offer_id": None,
        "is_rescue_offer": False
    }

    if quantity <= 0:

        raise ValueError(
            "Quantity must be positive"
        )

    if not restaurant.is_open:

        return regular

    offer = db.scalar(
        select(SurplusOffer).where(
            SurplusOffer.dish_id == dish.id,
            SurplusOffer.is_active.is_(True)
        )
    )

    if offer is None:

        return regular

    starts_at = normalize_datetime(
        offer.starts_at
    )

    expires_at = normalize_datetime(
        offer.expires_at
    )

    closing_at = normalize_datetime(
        offer.closing_at
    )

    if not starts_at <= now < expires_at:

        return regular

    if offer.remaining_stock < quantity:

        return regular

    minutes_remaining = (
        closing_at - now
    ).total_seconds() / 60

    # Do not offer a discount if preparation
    # and handover cannot finish before closing.

    if minutes_remaining < dish.prep_minutes + 5:

        return regular

    discount = calculate_discount(
        minutes_remaining
    )

    if discount == 0:

        return regular

    unit_price = calculate_discounted_price(
        dish.price,
        discount
    )

    if unit_price >= dish.price:

        return regular

    return {
        "dish_id": dish.id,
        "unit_price": unit_price,
        "original_price": dish.price,
        "discount_percent": discount,
        "offer_id": offer.id,
        "is_rescue_offer": True,
        "remaining_stock": offer.remaining_stock,
        "expires_at": expires_at.isoformat(),
        "closing_at": closing_at.isoformat(),
        "minutes_remaining": round(
            minutes_remaining,
            1
        )
    }


def consume_surplus_stock(
    db,
    offer_id,
    dish_id,
    quantity
):

    if quantity <= 0:

        raise ValueError(
            "Quantity must be positive"
        )

    now = datetime.now(timezone.utc)

    result = db.execute(
        update(SurplusOffer)
        .where(
            SurplusOffer.id == offer_id,
            SurplusOffer.dish_id == dish_id,
            SurplusOffer.is_active.is_(True),
            SurplusOffer.remaining_stock >= quantity,
            SurplusOffer.starts_at <= now,
            SurplusOffer.expires_at > now,
            SurplusOffer.closing_at > now
        )
        .values(
            remaining_stock=(
                SurplusOffer.remaining_stock
                - quantity
            )
        )
        .execution_options(
            synchronize_session=False
        )
    )

    if result.rowcount != 1:

        raise HTTPException(
            status_code=409,
            detail=(
                "Surplus offer expired or stock changed. "
                "Please preview your order again."
            )
        )

    # The order service commits this operation
    # together with the successful order.