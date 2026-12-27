from backend.services.rescue_service import (
    get_price_quote,
    consume_surplus_stock
)


import math

from datetime import datetime, timezone, timedelta

from fastapi import HTTPException

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy import delete, update
from backend.services.order_simulator import (
    synchronize_order_status,
    get_elapsed_seconds,
    calculate_current_status,
    CANCELLABLE_STATUSES,
    SIMULATION_DURATION
)
from backend.database.models import (
    Cart,
    CartItem,
    Order,
    OrderItem,
    OrderStatusHistory
)

from backend.database.models import (
    Address,
    OrderConfirmation
)

from backend.services.cart_service import (
    get_user_cart,
    get_user_profile,
    get_dish_and_restaurant,
    validate_dish_safety,
    build_cart_response
)


CONFIRMATION_EXPIRY_MINUTES = 5

EXTRA_CONFIRMATION_LIMIT = 2000

DELIVERY_SPEED_KMPH = 20

DELIVERY_BUFFER_MINUTES = 5


def calculate_distance(
    lat1,
    lng1,
    lat2,
    lng2
):

    earth_radius = 6371

    lat1 = math.radians(lat1)
    lng1 = math.radians(lng1)

    lat2 = math.radians(lat2)
    lng2 = math.radians(lng2)

    delta_lat = lat2 - lat1

    delta_lng = lng2 - lng1

    a = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(delta_lng / 2) ** 2
    )

    a = min(1.0, max(0.0, a))

    c = 2 * math.atan2(
        math.sqrt(a),
        math.sqrt(1 - a)
    )

    return earth_radius * c


def resolve_delivery_address(
    db: Session,
    user_id: str,
    city: str,
    address_id: str | None = None
):

    query = select(Address).where(
        Address.user_id == user_id
    )

    if address_id is not None:

        query = query.where(
            Address.id == address_id
        )

    else:

        query = query.where(
            Address.is_default.is_(True)
        )

    address = db.scalar(
        query.order_by(Address.id).limit(1)
    )

    if address is None:

        raise HTTPException(
            status_code=404,
            detail="Delivery address not found."
        )

    if address.city.casefold() != city.casefold():

        raise HTTPException(
            status_code=400,
            detail="Delivery address is outside your city."
        )

    return address


def calculate_order_eta(
    db: Session,
    items: list,
    address
):

    estimates = []

    for item in items:

        dish, restaurant = get_dish_and_restaurant(
            db,
            item["dish_id"]
        )

        distance = calculate_distance(
            address.latitude,
            address.longitude,
            restaurant.lat,
            restaurant.lng
        )

        travel_minutes = (
            distance / DELIVERY_SPEED_KMPH
        ) * 60

        delivery_minutes = math.ceil(
            dish.prep_minutes
            + travel_minutes
            + DELIVERY_BUFFER_MINUTES
        )

        estimates.append(delivery_minutes)

    return max(estimates, default=0)


def preview_order(
    db: Session,
    user_id: str,
    address_id: str | None = None,
    budget: int | None = None
):

    cart = get_user_cart(db, user_id)

    profile = get_user_profile(db, user_id)

    cart_data = build_cart_response(
        db,
        user_id
    )

    if not cart_data["items"]:

        raise HTTPException(
            status_code=400,
            detail="Cannot order from an empty cart."
        )

    # Revalidate every item using database values.

    for item in cart_data["items"]:

        dish, restaurant = get_dish_and_restaurant(
            db,
            item["dish_id"]
        )

        validate_dish_safety(
            dish,
            restaurant,
            profile
        )

    address = resolve_delivery_address(
        db=db,
        user_id=user_id,
        city=profile.city,
        address_id=address_id
    )

    total = cart_data["subtotal"]

    effective_budget = (
        budget
        if budget is not None
        else profile.budget
    )

    within_budget = total <= effective_budget

    if not within_budget:

        raise HTTPException(
            status_code=400,
            detail={
                "message": "Order exceeds the current budget.",
                "total": total,
                "budget": effective_budget,
                "excess": total - effective_budget
            }
        )

    eta = calculate_order_eta(
        db,
        cart_data["items"],
        address
    )

    address_snapshot = {
        "id": address.id,
        "label": address.label,
        "address": address.address,
        "city": address.city,
        "latitude": address.latitude,
        "longitude": address.longitude
    }

    requires_extra_confirmation = (
        total > EXTRA_CONFIRMATION_LIMIT
    )

    expires_at = (
        datetime.now(timezone.utc)
        + timedelta(
            minutes=CONFIRMATION_EXPIRY_MINUTES
        )
    )

    snapshot = {
        "items": cart_data["items"],
        "total_items": cart_data["total_items"],
        "subtotal": total,
        "total": total,
        "budget": effective_budget,
        "delivery_address": address_snapshot,
        "estimated_delivery_minutes": eta,
        "requires_extra_confirmation":
            requires_extra_confirmation
    }

    confirmation = OrderConfirmation(
        user_id=user_id,
        cart_id=cart.id,
        cart_version=cart_data["version"],
        snapshot=snapshot,
        total=total,
        expires_at=expires_at,
        used=False
    )

    db.add(confirmation)

    db.flush()

    confirmation_id = confirmation.id

    db.commit()

    message = (
        "Please confirm your order before placement."
    )

    if requires_extra_confirmation:

        message = (
            "This order exceeds Rs. 2000. "
            "Additional confirmation is required."
        )

    return {
        "confirmation_id": confirmation_id,
        "cart_id": cart_data["cart_id"],
        "cart_version": cart_data["version"],
        "items": cart_data["items"],
        "total_items": cart_data["total_items"],
        "subtotal": total,
        "total": total,
        "budget": effective_budget,
        "within_budget": within_budget,
        "delivery_address": address_snapshot,
        "estimated_delivery_minutes": eta,
        "expires_at": expires_at,
        "requires_confirmation": True,
        "requires_extra_confirmation":
            requires_extra_confirmation,
        "message": message
    }

def normalize_datetime(value):

    if value.tzinfo is None:

        return value.replace(
            tzinfo=timezone.utc
        )

    return value.astimezone(timezone.utc)


def place_order(
    db: Session,
    user_id: str,
    confirmation_id: str,
    confirmed: bool = False,
    extra_confirmed: bool = False
):

    try:

        # 1. Explicit confirmation is mandatory.

        if not confirmed:

            raise HTTPException(
                status_code=400,
                detail="Explicit order confirmation is required."
            )

        # 2. Retrieve only this user's confirmation.

        confirmation = db.scalar(
            select(OrderConfirmation).where(
                OrderConfirmation.id == confirmation_id,
                OrderConfirmation.user_id == user_id
            )
        )

        if confirmation is None:

            raise HTTPException(
                status_code=404,
                detail="Order confirmation not found."
            )

        # 3. Prevent duplicate usage.

        if confirmation.used:

            raise HTTPException(
                status_code=409,
                detail="Confirmation has already been used."
            )

        # 4. Check expiration.

        now = datetime.now(timezone.utc)

        expires_at = normalize_datetime(
            confirmation.expires_at
        )

        if now >= expires_at:

            raise HTTPException(
                status_code=410,
                detail="Confirmation has expired. Preview again."
            )

        # 5. Retrieve the current cart and profile.

        cart = get_user_cart(db, user_id)

        profile = get_user_profile(db, user_id)

        if cart.id != confirmation.cart_id:

            raise HTTPException(
                status_code=409,
                detail="Confirmation does not match your cart."
            )

        if cart.version != confirmation.cart_version:

            raise HTTPException(
                status_code=409,
                detail="Cart has changed. Preview your order again."
            )

        snapshot = confirmation.snapshot

        # 6. Revalidate current cart.

        current_cart = build_cart_response(
            db,
            user_id
        )

        if not current_cart["items"]:

            raise HTTPException(
                status_code=400,
                detail="Cannot place an empty order."
            )

        # 7. Compare current prices and quantities.

        def item_signature(items):

            return sorted(
                (
                    item["dish_id"],
                    item["quantity"],
                    item["unit_price"],
                    item.get("offer_id")
                )
                for item in items
            )

        if item_signature(
            current_cart["items"]
        ) != item_signature(
            snapshot["items"]
        ):

            raise HTTPException(
                status_code=409,
                detail="Order items or prices have changed."
            )

        total = current_cart["subtotal"]

        if total != confirmation.total:

            raise HTTPException(
                status_code=409,
                detail="Order total has changed. Preview again."
            )

        # 8. Check the approved budget.

        if total > snapshot["budget"]:

            raise HTTPException(
                status_code=400,
                detail="Order exceeds the approved budget."
            )

        # 9. Additional confirmation for expensive orders.

        if total > EXTRA_CONFIRMATION_LIMIT:

            if not extra_confirmed:

                raise HTTPException(
                    status_code=400,
                    detail=(
                        "Orders above Rs. 2000 require "
                        "additional confirmation."
                    )
                )

        # 10. Revalidate diet, allergens and availability.

        for item in current_cart["items"]:

            dish, restaurant = get_dish_and_restaurant(
                db,
                item["dish_id"]
            )

            validate_dish_safety(
                dish,
                restaurant,
                profile
            )

        # 11. Verify the delivery address.

        address_snapshot = snapshot["delivery_address"]

        address = resolve_delivery_address(
            db=db,
            user_id=user_id,
            city=profile.city,
            address_id=address_snapshot["id"]
        )

        current_address = {
            "id": address.id,
            "label": address.label,
            "address": address.address,
            "city": address.city,
            "latitude": address.latitude,
            "longitude": address.longitude
        }

        if current_address != address_snapshot:

            raise HTTPException(
                status_code=409,
                detail="Delivery address has changed. Preview again."
            )

        # 12. Check whether the delivery estimate changed.

        current_eta = calculate_order_eta(
            db,
            current_cart["items"],
            address
        )

        if current_eta != snapshot["estimated_delivery_minutes"]:

            raise HTTPException(
                status_code=409,
                detail="Delivery estimate has changed. Preview again."
            )

        # 13. Atomically claim the cart version.

        cart_result = db.execute(
            update(Cart)
            .where(
                Cart.id == cart.id,
                Cart.user_id == user_id,
                Cart.version == confirmation.cart_version
            )
            .values(
                version=Cart.version + 1
            )
            .execution_options(
                synchronize_session=False
            )
        )

        if cart_result.rowcount != 1:

            raise HTTPException(
                status_code=409,
                detail="Cart changed during checkout."
            )

        # 14. Atomically consume the confirmation.

        confirmation_result = db.execute(
            update(OrderConfirmation)
            .where(
                OrderConfirmation.id == confirmation_id,
                OrderConfirmation.user_id == user_id,
                OrderConfirmation.used.is_(False),
                OrderConfirmation.expires_at >
                    datetime.now(timezone.utc)
            )
            .values(used=True)
            .execution_options(
                synchronize_session=False
            )
        )

        if confirmation_result.rowcount != 1:

            raise HTTPException(
                status_code=409,
                detail="Confirmation is no longer available."
            )

        # Reserve surplus inventory inside
        # the same transaction as order placement.

        for item in current_cart["items"]:

            if not item.get("offer_id"):
                continue

            dish, restaurant = get_dish_and_restaurant(
                db,
                item["dish_id"]
            )

            quote = get_price_quote(
                db,
                dish,
                restaurant,
                quantity=item["quantity"]
            )

            if (
                quote["offer_id"] != item["offer_id"]
                or quote["unit_price"] != item["unit_price"]
            ):

                raise HTTPException(
                    status_code=409,
                    detail=(
                        "Rescue offer changed. "
                        "Preview the order again."
                    )
                )

            consume_surplus_stock(
                db,
                offer_id=item["offer_id"],
                dish_id=item["dish_id"],
                quantity=item["quantity"]
            )

        # 15. Create the order.

        order = Order(
            user_id=user_id,
            confirmation_id=confirmation_id,
            status="PLACED",
            total=total,
            delivery_address=current_address,
            estimated_delivery_minutes=current_eta
        )

        db.add(order)

        db.flush()

        order_items = []

        # 16. Create permanent order items.

        for item in current_cart["items"]:

            order_item = OrderItem(
                order_id=order.id,
                dish_id=item["dish_id"],
                dish_name=item["dish_name"],
                quantity=item["quantity"],
                unit_price=item["unit_price"]
            )

            db.add(order_item)

            order_items.append({
                "dish_id": item["dish_id"],
                "dish_name": item["dish_name"],
                "quantity": item["quantity"],
                "unit_price": item["unit_price"],
                "total_price": item["total_price"]
            })

        # 17. Record the initial order status.

        history = OrderStatusHistory(
            order_id=order.id,
            status="PLACED"
        )

        db.add(history)

        # 18. Empty the shopping cart.

        db.execute(
            delete(CartItem).where(
                CartItem.cart_id == cart.id
            )
        )

        db.flush()

        result = {
            "order_id": order.id,
            "confirmation_id": confirmation_id,
            "status": "PLACED",
            "items": order_items,
            "total": total,
            "delivery_address": current_address,
            "estimated_delivery_minutes": current_eta,
            "created_at": order.created_at,
            "message": "Order placed successfully."
        }

        # 19. Commit everything together.

        db.commit()

        return result

    except Exception:

        db.rollback()

        raise



def get_owned_order(
    db: Session,
    user_id: str,
    order_id: str
):

    order = db.scalar(
        select(Order).where(
            Order.id == order_id,
            Order.user_id == user_id
        )
    )

    if order is None:

        raise HTTPException(
            status_code=404,
            detail="Order not found."
        )

    return order


def build_order_tracking_response(
    db: Session,
    order: Order
):

    items = db.scalars(
        select(OrderItem)
        .where(
            OrderItem.order_id == order.id
        )
        .order_by(OrderItem.id)
    ).all()

    history = db.scalars(
        select(OrderStatusHistory)
        .where(
            OrderStatusHistory.order_id == order.id
        )
        .order_by(
            OrderStatusHistory.timestamp,
            OrderStatusHistory.id
        )
    ).all()

    elapsed = min(
        get_elapsed_seconds(order),
        SIMULATION_DURATION
    )

    if order.status == "CANCELLED":

        cancelled_entries = [
            entry
            for entry in history
            if entry.status == "CANCELLED"
        ]

        if cancelled_entries:

            cancelled_at = normalize_datetime(
                cancelled_entries[-1].timestamp
            )

            created_at = normalize_datetime(
                order.created_at
            )

            elapsed = max(
                0,
                int(
                    (
                        cancelled_at - created_at
                    ).total_seconds()
                )
            )

    remaining = max(
        0,
        SIMULATION_DURATION - elapsed
    )

    if order.status in {
        "CANCELLED",
        "DELIVERED"
    }:

        remaining = 0

    return {
        "order_id": order.id,
        "confirmation_id": order.confirmation_id,
        "status": order.status,
        "total": order.total,
        "delivery_address": order.delivery_address,
        "estimated_delivery_minutes":
            order.estimated_delivery_minutes,
        "created_at": order.created_at,
        "items": [
            {
                "dish_id": item.dish_id,
                "dish_name": item.dish_name,
                "quantity": item.quantity,
                "unit_price": item.unit_price,
                "total_price":
                    item.quantity * item.unit_price
            }
            for item in items
        ],
        "status_history": [
            {
                "status": entry.status,
                "timestamp": entry.timestamp
            }
            for entry in history
        ],
        "can_cancel":
            order.status in CANCELLABLE_STATUSES,
        "simulation_elapsed_seconds": elapsed,
        "simulation_remaining_seconds": remaining,
        "message": (
            f"Current order status: {order.status}"
        )
    }


def track_order(
    db: Session,
    user_id: str,
    order_id: str
):

    try:

        order = get_owned_order(
            db,
            user_id,
            order_id
        )

        synchronize_order_status(
            db,
            order
        )

        response = build_order_tracking_response(
            db,
            order
        )

        db.commit()

        return response

    except Exception:

        db.rollback()

        raise


def get_order_history(
    db: Session,
    user_id: str
):

    try:

        orders = db.scalars(
            select(Order)
            .where(
                Order.user_id == user_id
            )
            .order_by(
                Order.created_at.desc()
            )
        ).all()

        results = []

        for order in orders:

            synchronize_order_status(
                db,
                order
            )

            results.append(
                build_order_tracking_response(
                    db,
                    order
                )
            )

        db.commit()

        return {
            "total_orders": len(results),
            "orders": results
        }

    except Exception:

        db.rollback()

        raise


def cancel_order(
    db: Session,
    user_id: str,
    order_id: str
):

    try:

        order = get_owned_order(
            db,
            user_id,
            order_id
        )

        synchronize_order_status(
            db,
            order
        )

        if order.status == "CANCELLED":

            response = build_order_tracking_response(
                db,
                order
            )

            db.commit()

            return response

        if (
            order.status not in CANCELLABLE_STATUSES
            or calculate_current_status(order)
                not in CANCELLABLE_STATUSES
        ):

            raise HTTPException(
                status_code=409,
                detail=(
                    "Order cannot be cancelled "
                    "after preparation begins."
                )
            )

        now = datetime.now(timezone.utc)

        cancellation_cutoff = (
            now - timedelta(seconds=20)
        )

        result = db.execute(
            update(Order)
            .where(
                Order.id == order_id,
                Order.user_id == user_id,
                Order.status.in_(
                    CANCELLABLE_STATUSES
                ),
                Order.created_at >
                    cancellation_cutoff
            )
            .values(
                status="CANCELLED"
            )
            .execution_options(
                synchronize_session=False
            )
        )

        if result.rowcount != 1:

            raise HTTPException(
                status_code=409,
                detail=(
                    "Order status changed. "
                    "Cancellation is unavailable."
                )
            )

        history = OrderStatusHistory(
            order_id=order.id,
            status="CANCELLED",
            timestamp=now
        )

        db.add(history)

        db.flush()

        db.refresh(order)

        response = build_order_tracking_response(
            db,
            order
        )

        response["message"] = (
            "Order cancelled successfully."
        )

        db.commit()

        return response

    except Exception:

        db.rollback()

        raise
