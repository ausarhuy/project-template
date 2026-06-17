import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Column, DateTime
from sqlmodel import Field, Relationship

from app.models.base import master_metadata
from app.schemas.user import UserBase

if TYPE_CHECKING:
    from app.models.item import Item


from app.utils.common import get_datetime_utc


class User(UserBase, table=True):
    metadata = master_metadata

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    hashed_password: str
    created_at: datetime | None = Field(
        default_factory=get_datetime_utc,
        sa_column=Column(DateTime(timezone=True)),
    )
    items: list["Item"] = Relationship(back_populates="owner", cascade_delete=True)
