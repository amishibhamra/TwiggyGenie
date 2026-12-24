
from sqlalchemy import select, func

from backend.database.connection import SessionLocal
from backend.database.models import Restaurant, Dish


def verify_database():

    db = SessionLocal()

    try:

        print("=" * 60)
        print("TWIGGY GENIE - DATABASE VERIFICATION")
        print("=" * 60)

        restaurant_count = db.scalar(
            select(func.count()).select_from(Restaurant)
        )

        dish_count = db.scalar(
            select(func.count()).select_from(Dish)
        )

        print(f"Total restaurants: {restaurant_count}")
        print(f"Total dishes: {dish_count}")

        print("\nCITY-WISE RESTAURANTS")

        cities = db.execute(
            select(
                Restaurant.city,
                func.count(Restaurant.id)
            )
            .group_by(Restaurant.city)
            .order_by(Restaurant.city)
        ).all()

        for city, count in cities:
            print(f"{city}: {count}")

        print("\nDIETARY DISTRIBUTION")

        diets = db.execute(
            select(
                Dish.veg_type,
                func.count(Dish.id)
            )
            .group_by(Dish.veg_type)
        ).all()

        for diet, count in diets:
            print(f"{diet}: {count}")

        closed_restaurants = db.scalar(
            select(func.count())
            .select_from(Restaurant)
            .where(Restaurant.is_open.is_(False))
        )

        print(f"\nClosed restaurants: {closed_restaurants}")

        orphan_dishes = db.scalar(
            select(func.count())
            .select_from(Dish)
            .outerjoin(
                Restaurant,
                Dish.restaurant_id == Restaurant.id
            )
            .where(Restaurant.id.is_(None))
        )

        print(f"Orphan dishes: {orphan_dishes}")

        menu_counts = db.execute(
            select(
                Restaurant.id,
                func.count(Dish.id)
            )
            .outerjoin(
                Dish,
                Restaurant.id == Dish.restaurant_id
            )
            .group_by(Restaurant.id)
        ).all()

        invalid_menus = [
            restaurant_id
            for restaurant_id, count in menu_counts
            if count != 25
        ]

        print(
            f"Restaurants with incorrect menu size: "
            f"{len(invalid_menus)}"
        )

        restaurant = db.get(Restaurant, "R001")
        dish = db.get(Dish, "D0001")

        assert restaurant is not None
        assert dish is not None

        print("\nSAMPLE RESTAURANT")

        print(f"ID: {restaurant.id}")
        print(f"Name: {restaurant.name}")
        print(f"City: {restaurant.city}")
        print(f"Rating: {restaurant.rating}")

        print("\nSAMPLE DISH")

        print(f"ID: {dish.id}")
        print(f"Name: {dish.name}")
        print(f"Price: Rs. {dish.price}")
        print(f"Diet: {dish.veg_type}")
        print(f"Allergens: {dish.allergens}")
        print(f"Preparation: {dish.prep_minutes} minutes")

        assert restaurant_count == 120
        assert dish_count == 3000
        assert len(cities) == 6
        assert all(count == 20 for _, count in cities)
        assert orphan_dishes == 0
        assert len(invalid_menus) == 0

        print("\nALL DATABASE INTEGRITY CHECKS PASSED")

    finally:

        db.close()

    print("=" * 60)


if __name__ == "__main__":
    verify_database()
