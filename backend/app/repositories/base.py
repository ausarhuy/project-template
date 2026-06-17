from typing import TypeVar
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import SQLModel

ModelType = TypeVar("ModelType", bound=SQLModel)


class BaseRepository:
    """Generic base repository for SQLModel database operations."""

    async def get_by_id(
        self, session: AsyncSession, model: type[ModelType], id: UUID
    ) -> ModelType | None:
        return await session.get(model, id)

    async def get_all(
        self,
        session: AsyncSession,
        model: type[ModelType],
        skip: int = 0,
        limit: int = 100,
    ) -> list[ModelType]:
        statement = select(model).offset(skip).limit(limit)
        result = await session.execute(statement)
        return list(result.scalars().all())

    async def create(self, session: AsyncSession, obj: ModelType) -> ModelType:
        session.add(obj)
        await session.commit()
        await session.refresh(obj)
        return obj

    async def delete(
        self, session: AsyncSession, model: type[ModelType], id: UUID
    ) -> bool:
        obj = await self.get_by_id(session, model, id)
        if not obj:
            return False
        await session.delete(obj)
        await session.commit()
        return True

    async def update(
        self, session: AsyncSession, model: type[ModelType], id: UUID, obj_in: dict
    ) -> ModelType | None:
        obj = await self.get_by_id(session, model, id)
        if not obj:
            return None
        for field, value in obj_in.items():
            setattr(obj, field, value)
        session.add(obj)
        await session.commit()
        await session.refresh(obj)
        return obj
