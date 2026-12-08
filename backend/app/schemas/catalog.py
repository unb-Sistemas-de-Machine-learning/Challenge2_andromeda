from pydantic import BaseModel, ConfigDict


class CatalogItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str
    name: str
    description: str | None
    category_type: str
    display_order: int
    is_active: bool
