import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Item
from app.repositories.base import BaseRepository
from app.schemas.item import ItemCreate


class ItemRepository(BaseRepository):
    """Repository for Item database operations."""

    async def create_item(
        self, session: AsyncSession, item_in: ItemCreate, owner_id: uuid.UUID
    ) -> Item:
        db_item = Item.model_validate(item_in, update={"owner_id": owner_id})
        session.add(db_item)
        await session.commit()
        await session.refresh(db_item)
        return db_item
