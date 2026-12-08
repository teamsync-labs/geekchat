# 'room.py' - сервис комнаты (бизнес).
from datetime import datetime, timezone, timedelta
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from models.room import Room
from schemas.room import RoomCreate
from db.room_status import RoomStatus
from core.program_codes import RoomState, LogLevel
from app_logger import app_logger as al


class RoomService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, data: RoomCreate, creator_id):
        room = Room(
            creator_id=creator_id,
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=data.ttl)
        )

        self.db.add(room)
        await self.db.commit()
        await self.db.refresh(room)

        al.create_log_line(RoomState.CODE_9010, LogLevel.INFO, f'creator-id: {creator_id}')

        return room

    async def get_creator_by_room_id(self, room_id):
        stmt = select(Room.creator_id).where(Room.room_id == room_id)
        result = await self.db.execute(stmt)

        return result.scalar_one()

    async def get_room_by_id(self, room_id):
        stmt = select(Room).where(Room.room_id == room_id)
        result = await self.db.execute(stmt)

        return result.scalars().first()

    @staticmethod
    async def check_room_joinable(room: Room):
        if room.status == RoomStatus.ENDED:
            al.create_log_line(RoomState.CODE_9002, LogLevel.INFO)

            return RoomState.CODE_9002
        elif datetime.now(timezone.utc) > room.expires_at:
            al.create_log_line(RoomState.CODE_9003, LogLevel.INFO)

            return RoomState.CODE_9003
        else:
            return True
