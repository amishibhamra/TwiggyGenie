
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query
)

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from backend.database.connection import get_db

from backend.database.models import (
    User,
    UserProfile,
    Restaurant,
    Dish
)

from backend.core.dependencies import (
    get_current_user
)

from backend.schemas.restaurant import (
    RestaurantResponse,
    DishResponse
)


router = APIRouter(
    prefix="/api/restaurants",
    tags=["Restaurants"]
)


def get_profile(db, user_id):

    profile = db.get(
        UserProfile,
        user_id
    )

    if profile is None:

        raise HTTPException(
            status_code=404,
            detail="Profile not found."
        )

    return profile


def is_safe_dish(dish, profile):

    if profile.diet == "veg":

        if dish.veg_type != "veg":
            return False

    elif profile.diet == "jain":

        if dish.veg_type != "veg":
            return False

        if not dish.jain_friendly:
            return False

    elif profile.diet == "eggetarian":

        if dish.veg_type not in (
            "veg", "egg"
        ):
            return False

    elif profile.diet != "nonveg":

        return False

    user_allergens = set(
        profile.allergens or []
    )

    dish_allergens = set(
        dish.allergens or []
    )

    if user_allergens.intersection(
        dish_allergens
    ):

        return False

    return True


@router.get(
    "",
    response_model=list[RestaurantResponse]
)
def search_restaurants(

    cuisine: str | None = None,

    name: str | None = None,

    min_rating: float = Query(
        default=0,
        ge=0,
        le=5
    ),

    max_price: float | None = Query(
        default=None,
        ge=0
    ),

    limit: int = Query(
        default=20,
        ge=1,
        le=100
    ),

    current_user: User = Depends(
        get_current_user
    ),

    db: Session = Depends(get_db)

):

    profile = get_profile(
        db,
        current_user.id
    )

    query = select(Restaurant).where(
        Restaurant.city == profile.city,
        Restaurant.is_open.is_(True),
        Restaurant.rating >= min_rating
    )

    if cuisine:

        query = query.where(
            func.lower(Restaurant.cuisine)
            .contains(cuisine.lower())
        )

    if name:

        query = query.where(
            func.lower(Restaurant.name)
            .contains(name.lower())
        )

    restaurants = db.scalars(
        query.order_by(
            Restaurant.rating.desc(),
            Restaurant.id
        )
    ).all()

    if not restaurants:
        return []

    restaurant_ids = [
        restaurant.id
        for restaurant in restaurants
    ]

    dishes = db.scalars(
        select(Dish).where(
            Dish.restaurant_id.in_(
                restaurant_ids
            )
        )
    ).all()

    budget = (
        max_price
        if max_price is not None
        else profile.budget
    )

    suitable_restaurant_ids = set()

    for dish in dishes:

        if dish.price > budget:
            continue

        if is_safe_dish(dish, profile):

            suitable_restaurant_ids.add(
                dish.restaurant_id
            )

    results = [

        restaurant

        for restaurant in restaurants

        if restaurant.id
        in suitable_restaurant_ids

    ]

    return results[:limit]


@router.get(
    "/{restaurant_id}",
    response_model=RestaurantResponse
)
def get_restaurant(

    restaurant_id: str,

    current_user: User = Depends(
        get_current_user
    ),

    db: Session = Depends(get_db)

):

    profile = get_profile(
        db,
        current_user.id
    )

    restaurant = db.get(
        Restaurant,
        restaurant_id
    )

    if (
        restaurant is None
        or restaurant.city != profile.city
    ):

        raise HTTPException(
            status_code=404,
            detail="Restaurant not found."
        )

    return restaurant


@router.get(
    "/{restaurant_id}/menu",
    response_model=list[DishResponse]
)
def get_menu(

    restaurant_id: str,

    max_price: float | None = Query(
        default=None,
        ge=0
    ),

    max_spice: int = Query(
        default=5,
        ge=0,
        le=5
    ),

    min_rating: float = Query(
        default=0,
        ge=0,
        le=5
    ),

    current_user: User = Depends(
        get_current_user
    ),

    db: Session = Depends(get_db)

):

    profile = get_profile(
        db,
        current_user.id
    )

    restaurant = db.get(
        Restaurant,
        restaurant_id
    )

    if (
        restaurant is None
        or restaurant.city != profile.city
    ):

        raise HTTPException(
            status_code=404,
            detail="Restaurant not found."
        )

    if not restaurant.is_open:

        raise HTTPException(
            status_code=409,
            detail="Restaurant is closed."
        )

    budget = (
        max_price
        if max_price is not None
        else profile.budget
    )

    dishes = db.scalars(
        select(Dish)
        .where(
            Dish.restaurant_id == restaurant_id,
            Dish.price <= budget,
            Dish.spice_level <= max_spice,
            Dish.rating >= min_rating
        )
        .order_by(
            Dish.rating.desc(),
            Dish.price.asc(),
            Dish.id
        )
    ).all()

    return [

        dish

        for dish in dishes

        if is_safe_dish(dish, profile)

    ]
