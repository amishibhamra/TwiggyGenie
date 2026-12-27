
from fastapi import HTTPException

from backend.services.rescue_service import (
    get_price_quote
)

from sqlalchemy import select, delete, update
from sqlalchemy.orm import Session

from backend.database.models import (
    Cart,
    CartItem,
    Dish,
    Restaurant,
    UserProfile
)


MAX_QUANTITY = 100

EXTRA_CONFIRMATION_LIMIT = 2000


def get_user_cart(db: Session, user_id: str):

    cart = db.scalar(
        select(Cart).where(
            Cart.user_id == user_id
        )
    )

    if cart is None:

        raise HTTPException(
            status_code=404,
            detail="Shopping cart not found."
        )

    return cart


def get_user_profile(db: Session, user_id: str):

    profile = db.get(
        UserProfile,
        user_id
    )

    if profile is None:

        raise HTTPException(
            status_code=404,
            detail="User profile not found."
        )

    return profile


def get_dish_and_restaurant(
    db: Session,
    dish_id: str
):

    dish = db.get(
        Dish,
        dish_id
    )

    if dish is None:

        raise HTTPException(
            status_code=404,
            detail="Dish not found."
        )

    restaurant = db.get(
        Restaurant,
        dish.restaurant_id
    )

    if restaurant is None:

        raise HTTPException(
            status_code=404,
            detail="Restaurant not found."
        )

    return dish, restaurant


def validate_dish_safety(
    dish,
    restaurant,
    profile
):

    if restaurant.city.casefold() != profile.city.casefold():

        raise HTTPException(
            status_code=400,
            detail="Restaurant is outside your city."
        )

    if not restaurant.is_open:

        raise HTTPException(
            status_code=409,
            detail="Restaurant is currently closed."
        )

    diet = profile.diet.casefold()

    if diet not in {
        "veg", "jain", "eggetarian", "nonveg"
    }:

        raise HTTPException(
            status_code=400,
            detail="Invalid dietary preference."
        )

    if diet == "veg" and dish.veg_type != "veg":

        raise HTTPException(
            status_code=400,
            detail="Dish violates vegetarian preference."
        )

    if diet == "jain":

        if (
            dish.veg_type != "veg"
            or not dish.jain_friendly
        ):

            raise HTTPException(
                status_code=400,
                detail="Dish is not Jain friendly."
            )

    if diet == "eggetarian":

        if dish.veg_type not in {"veg", "egg"}:

            raise HTTPException(
                status_code=400,
                detail="Dish violates eggetarian preference."
            )

    user_allergens = {
        value.strip().casefold()
        for value in (profile.allergens or [])
    }

    dish_allergens = {
        value.strip().casefold()
        for value in (dish.allergens or [])
    }

    conflicts = user_allergens & dish_allergens

    if conflicts:

        raise HTTPException(
            status_code=400,
            detail={
                "message": "Dish contains restricted allergens.",
                "allergens": sorted(conflicts)
            }
        )


def get_owned_cart_item(
    db: Session,
    cart_id: str,
    item_id: str
):

    item = db.scalar(
        select(CartItem).where(
            CartItem.id == item_id,
            CartItem.cart_id == cart_id
        )
    )

    if item is None:

        raise HTTPException(
            status_code=404,
            detail="Cart item not found."
        )

    return item


def increment_cart_version(
    db: Session,
    cart: Cart
):

    result = db.execute(
        update(Cart)
        .where(
            Cart.id == cart.id,
            Cart.version == cart.version
        )
        .values(
            version=Cart.version + 1
        )
        .execution_options(
            synchronize_session=False
        )
    )

    if result.rowcount != 1:

        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Cart changed. Please retry."
        )

    db.expire(cart)


def build_cart_response(
    db: Session,
    user_id: str
):

    cart = get_user_cart(db, user_id)

    profile = get_user_profile(db, user_id)

    cart_items = db.scalars(
        select(CartItem)
        .where(
            CartItem.cart_id == cart.id
        )
        .order_by(CartItem.id)
    ).all()

    items = []

    warnings = []

    subtotal = 0

    total_items = 0

    for item in cart_items:

        dish, restaurant = get_dish_and_restaurant(
            db,
            item.dish_id
        )

        quote = get_price_quote(
            db,
            dish,
            restaurant,
            quantity=item.quantity
        )

        unit_price = int(quote["unit_price"])

        total_price = unit_price * item.quantity

        subtotal += total_price

        total_items += item.quantity

        try:

            validate_dish_safety(
                dish,
                restaurant,
                profile
            )

        except HTTPException as error:

            warnings.append(
                f"{dish.name}: {error.detail}"
            )

        items.append({
            "id": item.id,
            "dish_id": dish.id,
            "dish_name": dish.name,
            "restaurant_id": restaurant.id,
            "restaurant_name": restaurant.name,
            "quantity": item.quantity,
            "unit_price": unit_price,
            "total_price": total_price,
            "original_price": quote["original_price"],
            "discount_percent": quote["discount_percent"],
            "offer_id": quote["offer_id"],
            "is_rescue_offer": quote["is_rescue_offer"],
            "veg_type": dish.veg_type,
            "jain_friendly": dish.jain_friendly,
            "allergens": dish.allergens or []
        })

    budget = int(profile.budget)

    within_budget = subtotal <= budget

    if not within_budget:

        warnings.append(
            "Cart total exceeds your saved budget."
        )

    requires_extra_confirmation = (
        subtotal > EXTRA_CONFIRMATION_LIMIT
    )

    if requires_extra_confirmation:

        warnings.append(
            "Orders above Rs. 2000 require additional confirmation."
        )

    return {
        "cart_id": cart.id,
        "version": cart.version,
        "items": items,
        "total_items": total_items,
        "subtotal": subtotal,
        "budget": budget,
        "within_budget": within_budget,
        "budget_remaining": budget - subtotal,
        "requires_extra_confirmation":
            requires_extra_confirmation,
        "warnings": warnings
    }


def add_cart_item(
    db: Session,
    user_id: str,
    dish_id: str,
    quantity: int
):

    if not 1 <= quantity <= MAX_QUANTITY:

        raise HTTPException(
            status_code=400,
            detail="Invalid quantity."
        )

    cart = get_user_cart(db, user_id)

    profile = get_user_profile(db, user_id)

    dish, restaurant = get_dish_and_restaurant(
        db,
        dish_id
    )

    validate_dish_safety(
        dish,
        restaurant,
        profile
    )

    increment_cart_version(db, cart)

    existing_item = db.scalar(
        select(CartItem).where(
            CartItem.cart_id == cart.id,
            CartItem.dish_id == dish_id
        )
    )

    if existing_item is not None:

        new_quantity = (
            existing_item.quantity + quantity
        )

        if new_quantity > MAX_QUANTITY:

            db.rollback()

            raise HTTPException(
                status_code=400,
                detail="Maximum quantity is 100."
            )

        existing_item.quantity = new_quantity

    else:

        item = CartItem(
            cart_id=cart.id,
            dish_id=dish_id,
            quantity=quantity
        )

        db.add(item)

    db.commit()

    return build_cart_response(
        db,
        user_id
    )


def update_cart_item(
    db: Session,
    user_id: str,
    item_id: str,
    quantity: int
):

    if not 1 <= quantity <= MAX_QUANTITY:

        raise HTTPException(
            status_code=400,
            detail="Invalid quantity."
        )

    cart = get_user_cart(db, user_id)

    profile = get_user_profile(db, user_id)

    increment_cart_version(db, cart)

    item = get_owned_cart_item(
        db,
        cart.id,
        item_id
    )

    dish, restaurant = get_dish_and_restaurant(
        db,
        item.dish_id
    )

    validate_dish_safety(
        dish,
        restaurant,
        profile
    )

    item.quantity = quantity

    db.commit()

    return build_cart_response(
        db,
        user_id
    )


def remove_cart_item(
    db: Session,
    user_id: str,
    item_id: str
):

    cart = get_user_cart(db, user_id)

    increment_cart_version(db, cart)

    item = get_owned_cart_item(
        db,
        cart.id,
        item_id
    )

    db.delete(item)

    db.commit()

    return build_cart_response(
        db,
        user_id
    )


def clear_cart(
    db: Session,
    user_id: str
):

    cart = get_user_cart(db, user_id)

    increment_cart_version(db, cart)

    db.execute(
        delete(CartItem).where(
            CartItem.cart_id == cart.id
        )
    )

    db.commit()

    return build_cart_response(
        db,
        user_id
    )


def swap_cart_item(
    db,
    user_id,
    item_id,
    dish_id,
    expected_version,
    budget=None
):

    try:
        cart = get_user_cart(db, user_id)
        profile = get_user_profile(db, user_id)

        if cart.version != expected_version:
            raise HTTPException(
                status_code=409,
                detail="Cart changed. Please choose again."
            )

        original = get_owned_cart_item(
            db, cart.id, item_id
        )

        if original.dish_id == dish_id:
            raise HTTPException(
                status_code=400,
                detail="Choose a different dish."
            )

        dish, restaurant = get_dish_and_restaurant(
            db, dish_id
        )

        validate_dish_safety(
            dish, restaurant, profile
        )

        increment_cart_version(db, cart)

        existing = db.scalar(
            select(CartItem).where(
                CartItem.cart_id == cart.id,
                CartItem.dish_id == dish_id
            )
        )

        if existing is not None:

            quantity = (
                existing.quantity + original.quantity
            )

            if quantity > MAX_QUANTITY:
                raise HTTPException(
                    status_code=400,
                    detail="Maximum quantity is 100."
                )

            existing.quantity = quantity
            db.delete(original)

        else:
            original.dish_id = dish_id

        db.flush()

        result = build_cart_response(db, user_id)

        permitted_budget = int(profile.budget)

        if budget is not None:
            permitted_budget = min(
                permitted_budget, budget
            )

        if result["subtotal"] > permitted_budget:
            raise HTTPException(
                status_code=400,
                detail="Replacement exceeds your budget."
            )

        # Check every remaining cart item.

        for item in result["items"]:

            current_dish, current_restaurant = (
                get_dish_and_restaurant(
                    db, item["dish_id"]
                )
            )

            validate_dish_safety(
                current_dish,
                current_restaurant,
                profile
            )

        db.commit()

        return result

    except Exception:
        db.rollback()
        raise
