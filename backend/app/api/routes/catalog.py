from typing import Annotated

from app.api.dependencies import get_current_user, get_db
from app.models.ops import Category
from app.schemas.catalog import CatalogItemOut
from fastapi import APIRouter, Depends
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
    """Lista as categorias ativas, incluindo sua classificação."""

    statement = (
        select(Category)
        .where(Category.is_active.is_(True))
        .order_by(Category.display_order, Category.name)
    )

    return db.scalars(statement).all()
