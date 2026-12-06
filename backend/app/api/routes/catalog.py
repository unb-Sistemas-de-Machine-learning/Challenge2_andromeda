from typing import Annotated

from app.api.dependencies import get_current_user, get_db
from app.models.ops import Category, CategoryMovementType, MovementType
from app.schemas.catalog import CatalogItemOut
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

router = APIRouter(
    prefix="/catalog",
    tags=["Catalog"],
    dependencies=[Depends(get_current_user)],
)

DB = Annotated[Session, Depends(get_db)]


@router.get("/categories", response_model=list[CatalogItemOut])
def list_categories(db: DB):
    """Lista as categorias ativas do catálogo."""

    statement = (
        select(Category)
        .where(Category.is_active.is_(True))
        .order_by(Category.display_order, Category.name)
    )

    return db.scalars(statement).all()


@router.get("/movement-types", response_model=list[CatalogItemOut])
def list_movement_types(db: DB):
    """Lista as naturezas de movimentação ativas."""

    statement = (
        select(MovementType)
        .where(MovementType.is_active.is_(True))
        .order_by(MovementType.display_order, MovementType.name)
    )

    return db.scalars(statement).all()


@router.get(
    "/categories/{code}/movement-types",
    response_model=list[CatalogItemOut],
)
def list_category_movement_types(code: str, db: DB):
    """Lista as naturezas permitidas para determinada categoria."""

    category = db.scalar(
        select(Category).where(
            Category.code == code,
            Category.is_active.is_(True),
        )
    )

    if category is None:
        raise HTTPException(
            status_code=404,
            detail="Categoria não encontrada.",
        )

    statement = (
        select(MovementType)
        .join(
            CategoryMovementType,
            CategoryMovementType.movement_type_code == MovementType.code,
        )
        .where(
            CategoryMovementType.category_code == code,
            MovementType.is_active.is_(True),
        )
        .order_by(MovementType.display_order, MovementType.name)
    )

    return db.scalars(statement).all()