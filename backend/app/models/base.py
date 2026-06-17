from sqlalchemy import MetaData
from sqlmodel import SQLModel

master_metadata = MetaData()


class Base(SQLModel):
    metadata = master_metadata
