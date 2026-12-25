
from datetime import datetime, timezone, timedelta

from sqlalchemy import update

from sqlalchemy.orm import Session

from backend.database.models import (
    Order,
    OrderStatusHistory
)


STATUS_TIMELINE = [
    (0, "PLACED"),
    (10, "ACCEPTED"),
    (20, "PREPARING"),
    (60, "OUT_FOR_DELIVERY"),
    (120, "DELIVERED")
]


SIMULATION_DURATION = 120


CANCELLABLE_STATUSES = {
    "PLACED",
    "ACCEPTED"
}


def normalize_datetime(value):

    if value.tzinfo is None:

        return value.replace(
            tzinfo=timezone.utc
        )

    return value.astimezone(timezone.utc)


def get_elapsed_seconds(order):

    created_at = normalize_datetime(
        order.created_at
    )

    now = datetime.now(timezone.utc)

    return max(
        0,
        int(
            (now - created_at).total_seconds()
        )
    )


def calculate_current_status(order):

    if order.status == "CANCELLED":

        return "CANCELLED"

    if order.status == "DELIVERED":

        return "DELIVERED"

    elapsed = get_elapsed_seconds(order)

    current_status = "PLACED"

    for seconds, status in STATUS_TIMELINE:

        if elapsed >= seconds:

            current_status = status

    return current_status


def synchronize_order_status(
    db: Session,
    order: Order
):

    if order.status in {
        "CANCELLED",
        "DELIVERED"
    }:

        return order

    statuses = [
        status
        for _, status in STATUS_TIMELINE
    ]

    current_index = statuses.index(
        order.status
    )

    target_status = calculate_current_status(
        order
    )

    target_index = statuses.index(
        target_status
    )

    if target_index <= current_index:

        return order

    previous_status = order.status

    result = db.execute(
        update(Order)
        .where(
            Order.id == order.id,
            Order.status == previous_status
        )
        .values(
            status=target_status
        )
        .execution_options(
            synchronize_session=False
        )
    )

    if result.rowcount != 1:

        db.refresh(order)

        return order

    created_at = normalize_datetime(
        order.created_at
    )

    for index in range(
        current_index + 1,
        target_index + 1
    ):

        seconds, status = STATUS_TIMELINE[index]

        history = OrderStatusHistory(
            order_id=order.id,
            status=status,
            timestamp=(
                created_at
                + timedelta(seconds=seconds)
            )
        )

        db.add(history)

    db.flush()

    db.refresh(order)

    return order
