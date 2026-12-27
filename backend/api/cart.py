
from fastapi import (
    APIRouter,
    Depends
)

from sqlalchemy.orm import Session

from backend.database.connection import get_db

from backend.database.models import User

from backend.core.dependencies import (
    get_current_user
)

from backend.schemas.cart import (
    AddCartItemRequest,
    UpdateCartItemRequest,
    CartResponse
)

from backend.services.cart_service import (
    build_cart_response,
    add_cart_item,
    update_cart_item,
    remove_cart_item,
    clear_cart
)


router = APIRouter(
    prefix="/api/cart",
    tags=["Cart"]
)


@router.get(
    "",
    response_model=CartResponse
)
def view_cart(

    current_user: User = Depends(
        get_current_user
    ),

    db: Session = Depends(get_db)

):

    return build_cart_response(
        db,
        current_user.id
    )


@router.post(
    "/items",
    response_model=CartResponse
)
def add_item(

    data: AddCartItemRequest,

    current_user: User = Depends(
        get_current_user
    ),

    db: Session = Depends(get_db)

):

    return add_cart_item(
        db=db,
        user_id=current_user.id,
        dish_id=data.dish_id,
        quantity=data.quantity
    )


@router.patch(
    "/items/{item_id}",
    response_model=CartResponse
)
def update_item(

    item_id: str,

    data: UpdateCartItemRequest,

    current_user: User = Depends(
        get_current_user
    ),

    db: Session = Depends(get_db)

):

    return update_cart_item(
        db=db,
        user_id=current_user.id,
        item_id=item_id,
        quantity=data.quantity
    )


@router.delete(
    "/items/{item_id}",
    response_model=CartResponse
)
def remove_item(

    item_id: str,

    current_user: User = Depends(
        get_current_user
    ),

    db: Session = Depends(get_db)

):

    return remove_cart_item(
        db=db,
        user_id=current_user.id,
        item_id=item_id
    )


@router.delete(
    "",
    response_model=CartResponse
)
def empty_cart(

    current_user: User = Depends(
        get_current_user
    ),

    db: Session = Depends(get_db)

):

    return clear_cart(
        db=db,
        user_id=current_user.id
    )


from pydantic import BaseModel, Field

from backend.services.cart_service import swap_cart_item


class SwapCartItemRequest(BaseModel):

    dish_id: str = Field(
        pattern=r"^D[0-9]{4}$"
    )

    expected_version: int = Field(ge=0)

    budget: int | None = Field(
        default=None, ge=1
    )


@router.post(
    "/items/{item_id}/swap",
    response_model=CartResponse
)
def swap_item(
    item_id: str,
    data: SwapCartItemRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    return swap_cart_item(
        db=db,
        user_id=current_user.id,
        item_id=item_id,
        dish_id=data.dish_id,
        expected_version=data.expected_version,
        budget=data.budget
    )
