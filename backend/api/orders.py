
from fastapi import APIRouter, Depends

from sqlalchemy.orm import Session

from backend.database.connection import get_db

from backend.database.models import User
from backend.schemas.order import (
    OrderTrackingResponse,
    OrderHistoryResponse
)

from backend.services.order_service import (
    track_order,
    get_order_history,
    cancel_order
)
from backend.schemas.order import (
    PlaceOrderRequest,
    OrderResponse
)

from backend.services.order_service import (
    place_order
)

from backend.core.dependencies import (
    get_current_user
)

from backend.schemas.order import (
    PreviewOrderRequest,
    OrderPreviewResponse
)

from backend.services.order_service import (
    preview_order
)


router = APIRouter(
    prefix="/api/orders",
    tags=["Orders"]
)


@router.post(
    "/preview",
    response_model=OrderPreviewResponse
)
def create_order_preview(

    data: PreviewOrderRequest,

    current_user: User = Depends(
        get_current_user
    ),

    db: Session = Depends(get_db)

):

    return preview_order(
        db=db,
        user_id=current_user.id,
        address_id=data.address_id,
        budget=data.budget
    )

@router.post(
    "/place",
    response_model=OrderResponse,
    status_code=201
)
def create_order(

    data: PlaceOrderRequest,

    current_user: User = Depends(
        get_current_user
    ),

    db: Session = Depends(get_db)

):

    return place_order(
        db=db,
        user_id=current_user.id,
        confirmation_id=data.confirmation_id,
        confirmed=data.confirmed,
        extra_confirmed=data.extra_confirmed
    )

@router.get(
    "",
    response_model=OrderHistoryResponse
)
def list_orders(

    current_user: User = Depends(
        get_current_user
    ),

    db: Session = Depends(get_db)

):

    return get_order_history(
        db=db,
        user_id=current_user.id
    )


@router.get(
    "/{order_id}",
    response_model=OrderTrackingResponse
)
def get_order(

    order_id: str,

    current_user: User = Depends(
        get_current_user
    ),

    db: Session = Depends(get_db)

):

    return track_order(
        db=db,
        user_id=current_user.id,
        order_id=order_id
    )


@router.post(
    "/{order_id}/cancel",
    response_model=OrderTrackingResponse
)
def cancel_existing_order(

    order_id: str,

    current_user: User = Depends(
        get_current_user
    ),

    db: Session = Depends(get_db)

):

    return cancel_order(
        db=db,
        user_id=current_user.id,
        order_id=order_id
    )
