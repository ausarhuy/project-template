from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import col, select

from app.core.security import get_password_hash, verify_password
from app.models import User
from app.repositories.base import BaseRepository
from app.schemas.user import UserCreate, UserUpdate

# Dummy hash for constant-time comparisons in prevention of timing attacks
DUMMY_HASH = "$argon2id$v=19$m=65536,t=3,p=4$MjQyZWE1MzBjYjJlZTI0Yw$YTU4NGM5ZTZmYjE2NzZlZjY0ZWY3ZGRkY2U2OWFjNjk"


class UserRepository(BaseRepository):
    """Repository for User database operations."""

    async def get_by_email(self, session: AsyncSession, email: str) -> User | None:
        statement = select(User).where(col(User.email) == email)
        result = await session.execute(statement)
        return result.scalars().first()

    async def create_user(self, session: AsyncSession, user_create: UserCreate) -> User:
        db_obj = User.model_validate(
            user_create,
            update={"hashed_password": get_password_hash(user_create.password)},
        )
        session.add(db_obj)
        await session.commit()
        await session.refresh(db_obj)
        return db_obj

    async def update_user(
        self, session: AsyncSession, db_user: User, user_in: UserUpdate
    ) -> User:
        user_data = user_in.model_dump(exclude_unset=True)
        extra_data = {}
        if "password" in user_data:
            password = user_data["password"]
            hashed_password = get_password_hash(password)
            extra_data["hashed_password"] = hashed_password
        db_user.sqlmodel_update(user_data, update=extra_data)
        session.add(db_user)
        await session.commit()
        await session.refresh(db_user)
        return db_user

    async def authenticate(
        self, session: AsyncSession, email: str, password: str
    ) -> User | None:
        db_user = await self.get_by_email(session=session, email=email)
        if not db_user:
            verify_password(password, DUMMY_HASH)
            return None
        verified, updated_password_hash = verify_password(
            password, db_user.hashed_password
        )
        if not verified:
            return None
        if updated_password_hash:
            db_user.hashed_password = updated_password_hash
            session.add(db_user)
            await session.commit()
            await session.refresh(db_user)
        return db_user
