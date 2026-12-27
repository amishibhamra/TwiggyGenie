import argparse

from datetime import (
    datetime,
    timedelta,
    timezone,
    time
)

from sqlalchemy import select

from backend.database.connection import SessionLocal
from backend.database.models import Dish, Restaurant
from backend.database.rescue_models import SurplusOffer

from backend.services.rescue_service import (
    normalize_datetime
)


IST = timezone(timedelta(hours=5, minutes=30))


def get_schedule(restaurant, now):

    hours = restaurant.open_hours

    if not isinstance(hours, str):
        return None

    try:

        opening_text, closing_text = hours.split("-")

        opening = time.fromisoformat(
            opening_text.strip()
        )

        closing = time.fromisoformat(
            closing_text.strip()
        )

    except ValueError:

        return None

    local_now = now.astimezone(IST)

    for offset in [-1, 0, 1]:

        date = (
            local_now.date()
            + timedelta(days=offset)
        )

        opens_at = datetime.combine(
            date,
            opening,
            tzinfo=IST
        )

        closes_at = datetime.combine(
            date,
            closing,
            tzinfo=IST
        )

        if closes_at <= opens_at:

            closes_at += timedelta(days=1)

        if closes_at > local_now:

            starts_at = max(
                opens_at,
                closes_at - timedelta(minutes=60)
            )

            return (
                starts_at.astimezone(timezone.utc),
                closes_at.astimezone(timezone.utc)
            )

    return None


def seed(demo=False):

    db = SessionLocal()

    now = datetime.now(timezone.utc)

    restaurant_counts = {}

    created = 0
    skipped = 0

    try:

        rows = db.execute(
            select(Dish, Restaurant)
            .join(
                Restaurant,
                Restaurant.id == Dish.restaurant_id
            )
            .where(
                Restaurant.is_open.is_(True),
                Dish.veg_type == "veg",
                Dish.prep_minutes <= 30,
                Dish.price > 1
            )
            .order_by(
                Restaurant.id,
                Dish.id
            )
        ).all()

        for dish, restaurant in rows:

            count = restaurant_counts.get(
                restaurant.id,
                0
            )

            if count >= 3:
                continue

            existing = db.scalar(
                select(SurplusOffer).where(
                    SurplusOffer.dish_id == dish.id
                )
            )

            if existing is not None:

                if normalize_datetime(
                    existing.expires_at
                ) > now:

                    skipped += 1

                    restaurant_counts[
                        restaurant.id
                    ] = count + 1

                    continue

                db.delete(existing)
                db.flush()

            if demo:

                starts_at = (
                    now - timedelta(minutes=1)
                )

                closing_at = (
                    now + timedelta(minutes=45)
                )

            else:

                schedule = get_schedule(
                    restaurant, now
                )

                if schedule is None:
                    continue

                starts_at, closing_at = schedule

            expires_at = (
                closing_at - timedelta(minutes=1)
            )

            if expires_at <= now:
                continue

            offer = SurplusOffer(
                dish_id=dish.id,
                initial_stock=5,
                remaining_stock=5,
                starts_at=starts_at,
                closing_at=closing_at,
                expires_at=expires_at,
                is_active=True
            )

            db.add(offer)

            restaurant_counts[
                restaurant.id
            ] = count + 1

            created += 1

        db.commit()

        print("=" * 50)
        print("TWIGGY RESCUE INVENTORY")
        print("=" * 50)

        print(
            "Mode:",
            "SIMULATED LIVE DEMO"
            if demo
            else "DATASET CLOSING SCHEDULE"
        )

        print("Created offers:", created)

        print(
            "Existing offers skipped:",
            skipped
        )

        print("Stock per new offer: 5 portions")

        print("Inventory source: simulated")

        print("=" * 50)

    except Exception:

        db.rollback()
        raise

    finally:

        db.close()


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--demo",
        action="store_true"
    )

    arguments = parser.parse_args()

    seed(demo=arguments.demo)