
import json
from pathlib import Path

from sqlalchemy import select, func

from backend.database.connection import (
    Base,
    engine,
    SessionLocal
)

from backend.database.models import Restaurant, Dish


ROOT = Path(__file__).resolve().parents[2]

RAW_DIR = ROOT / "data" / "raw"

RESTAURANTS_FILE = RAW_DIR / "restaurants.json"
DISHES_FILE = RAW_DIR / "dishes.json"


def load_json(path):

    if not path.exists():
        raise FileNotFoundError(
            f"Dataset file not found: {path}"
        )

    with open(path, "r", encoding="utf-8-sig") as file:
        return json.load(file)


def validate_dataset(restaurants, dishes):

    if not isinstance(restaurants, list):
        raise ValueError("Restaurants must be a list.")

    if not isinstance(dishes, list):
        raise ValueError("Dishes must be a list.")

    restaurant_ids = [r["id"] for r in restaurants]
    dish_ids = [d["id"] for d in dishes]

    if len(restaurants) != 120:
        raise ValueError("Expected 120 restaurants.")

    if len(dishes) != 3000:
        raise ValueError("Expected 3000 dishes.")

    if len(set(restaurant_ids)) != len(restaurant_ids):
        raise ValueError("Duplicate restaurant IDs.")

    if len(set(dish_ids)) != len(dish_ids):
        raise ValueError("Duplicate dish IDs.")

    valid_restaurant_ids = set(restaurant_ids)

    for dish in dishes:

        if dish["restaurant_id"] not in valid_restaurant_ids:
            raise ValueError(
                f"Invalid restaurant for dish {dish['id']}"
            )

        if dish["price"] < 0:
            raise ValueError(
                f"Invalid price for dish {dish['id']}"
            )

        if dish["veg_type"] not in {
            "veg", "egg", "nonveg"
        }:
            raise ValueError(
                f"Invalid dietary type: {dish['id']}"
            )

        if not 0 <= dish["spice_level"] <= 5:
            raise ValueError(
                f"Invalid spice level: {dish['id']}"
            )

        if not isinstance(dish["allergens"], list):
            raise ValueError(
                f"Invalid allergens: {dish['id']}"
            )

    print("Dataset validation successful.")


def seed_database():

    print("=" * 60)
    print("TWIGGY GENIE - DATABASE SEEDING")
    print("=" * 60)

    restaurants = load_json(RESTAURANTS_FILE)
    dishes = load_json(DISHES_FILE)

    print(f"Restaurants loaded: {len(restaurants)}")
    print(f"Dishes loaded: {len(dishes)}")

    validate_dataset(restaurants, dishes)

    Base.metadata.create_all(bind=engine)

    db = SessionLocal()

    try:

        existing_restaurants = {
            r.id: r
            for r in db.scalars(
                select(Restaurant)
            ).all()
        }

        inserted_restaurants = 0
        updated_restaurants = 0

        for record in restaurants:

            restaurant = existing_restaurants.get(
                record["id"]
            )

            if restaurant is None:

                restaurant = Restaurant(id=record["id"])
                db.add(restaurant)
                inserted_restaurants += 1

            else:
                updated_restaurants += 1

            restaurant.name = record["name"]
            restaurant.city = record["city"]
            restaurant.cuisine = record["cuisine"]
            restaurant.description = record.get("description")
            restaurant.lat = record["lat"]
            restaurant.lng = record["lng"]
            restaurant.rating = record["rating"]
            restaurant.open_hours = record.get("open_hours")
            restaurant.is_open = record["is_open"]
            restaurant.price_band = record.get("price_band")

        # Insert restaurants before their dishes
        db.flush()

        existing_dishes = {
            d.id: d
            for d in db.scalars(
                select(Dish)
            ).all()
        }

        inserted_dishes = 0
        updated_dishes = 0

        for record in dishes:

            dish = existing_dishes.get(record["id"])

            if dish is None:

                dish = Dish(id=record["id"])
                db.add(dish)
                inserted_dishes += 1

            else:
                updated_dishes += 1

            dish.restaurant_id = record["restaurant_id"]
            dish.name = record["name"]
            dish.veg_type = record["veg_type"]
            dish.jain_friendly = record["jain_friendly"]
            dish.spice_level = record["spice_level"]
            dish.allergens = record["allergens"]
            dish.price = record["price"]
            dish.prep_minutes = record["prep_minutes"]
            dish.rating = record["rating"]

        db.flush()

        restaurant_count = db.scalar(
            select(func.count()).select_from(Restaurant)
        )

        dish_count = db.scalar(
            select(func.count()).select_from(Dish)
        )

        if restaurant_count != 120 or dish_count != 3000:
            raise ValueError("Unexpected database record counts.")

        db.commit()

        print("\nDatabase seeding successful.")

        print(f"Restaurants inserted: {inserted_restaurants}")
        print(f"Restaurants updated: {updated_restaurants}")

        print(f"Dishes inserted: {inserted_dishes}")
        print(f"Dishes updated: {updated_dishes}")

        print(f"\nTotal restaurants: {restaurant_count}")
        print(f"Total dishes: {dish_count}")

    except Exception:

        db.rollback()

        print("Seeding failed. Changes rolled back.")

        raise

    finally:

        db.close()

    print("=" * 60)


if __name__ == "__main__":
    seed_database()
