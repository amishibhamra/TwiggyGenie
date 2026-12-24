
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status
)

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from backend.database.connection import get_db

from backend.database.models import (
    User,
    UserProfile,
    Address,
    Cart
)

from backend.core.dependencies import (
    get_current_user
)

from backend.schemas.address import (
    AddressCreate,
    AddressResponse
)


router = APIRouter(
    prefix="/api/addresses",
    tags=["Delivery Addresses"]
)


def invalidate_confirmation(
    db: Session,
    user_id: str
):

    db.execute(
        update(Cart)
        .where(Cart.user_id == user_id)
        .values(version=Cart.version + 1)
    )


def get_owned_address(
    db: Session,
    address_id: str,
    user_id: str
):

    address = db.scalar(
        select(Address).where(
            Address.id == address_id,
            Address.user_id == user_id
        )
    )

    if address is None:

        raise HTTPException(
            status_code=404,
            detail="Address not found."
        )

    return address


@router.post(
    "",
    response_model=AddressResponse,
    status_code=status.HTTP_201_CREATED
)
def create_address(

    data: AddressCreate,

    current_user: User = Depends(
        get_current_user
    ),

    db: Session = Depends(get_db)

):

    profile = db.get(
        UserProfile,
        current_user.id
    )

    if profile is None:

        raise HTTPException(
            status_code=404,
            detail="Profile not found."
        )

    if data.city != profile.city:

        raise HTTPException(
            status_code=400,
            detail="Address city must match profile city."
        )

    existing_default = db.scalar(
        select(Address.id).where(
            Address.user_id == current_user.id,
            Address.is_default.is_(True)
        ).limit(1)
    )

    make_default = (
        data.is_default
        or existing_default is None
    )

    try:

        if make_default:

            db.execute(
                update(Address)
                .where(
                    Address.user_id == current_user.id
                )
                .values(is_default=False)
            )

        address = Address(
            user_id=current_user.id,
            label=data.label,
            address=data.address,
            city=data.city,
            latitude=data.latitude,
            longitude=data.longitude,
            is_default=make_default
        )

        db.add(address)

        if make_default:

            invalidate_confirmation(
                db,
                current_user.id
            )

        db.commit()
        db.refresh(address)

        return address

    except Exception:

        db.rollback()
        raise


@router.get(
    "",
    response_model=list[AddressResponse]
)
def list_addresses(

    current_user: User = Depends(
        get_current_user
    ),

    db: Session = Depends(get_db)

):

    return db.scalars(
        select(Address)
        .where(
            Address.user_id == current_user.id
        )
        .order_by(
            Address.is_default.desc(),
            Address.id
        )
    ).all()


@router.patch(
    "/{address_id}/default",
    response_model=AddressResponse
)
def set_default_address(

    address_id: str,

    current_user: User = Depends(
        get_current_user
    ),

    db: Session = Depends(get_db)

):

    address = get_owned_address(
        db,
        address_id,
        current_user.id
    )

    profile = db.get(
        UserProfile,
        current_user.id
    )

    if profile is None or address.city != profile.city:

        raise HTTPException(
            status_code=400,
            detail="Address city must match profile city."
        )

    try:

        db.execute(
            update(Address)
            .where(
                Address.user_id == current_user.id
            )
            .values(is_default=False)
        )

        address.is_default = True

        # Explicit update ensures the new default
        # is persisted after the bulk update.
        db.execute(
            update(Address)
            .where(Address.id == address.id)
            .values(is_default=True)
        )

        invalidate_confirmation(
            db,
            current_user.id
        )

        db.commit()
        db.refresh(address)

        return address

    except Exception:

        db.rollback()
        raise


@router.delete("/{address_id}")
def delete_address(

    address_id: str,

    current_user: User = Depends(
        get_current_user
    ),

    db: Session = Depends(get_db)

):

    address = get_owned_address(
        db,
        address_id,
        current_user.id
    )

    was_default = address.is_default

    try:

        db.delete(address)
        db.flush()

        if was_default:

            profile = db.get(
                UserProfile,
                current_user.id
            )

            if profile is not None:

                replacement = db.scalar(
                    select(Address)
                    .where(
                        Address.user_id == current_user.id,
                        Address.city == profile.city
                    )
                    .order_by(Address.id)
                    .limit(1)
                )

                if replacement is not None:

                    replacement.is_default = True

            invalidate_confirmation(
                db,
                current_user.id
            )

        db.commit()

        return {
            "message": "Address deleted successfully."
        }

    except Exception:

        db.rollback()
        raise
