# 'test_room_logging.py' - тесты логирования событий комнаты.
import logging
from unittest.mock import MagicMock
from core.program_codes import RoomState
from schemas.room import RoomCreate
from services.room import RoomService


async def test_create_room_logs_creator_id(mock_db_session, caplog):
    caplog.set_level(logging.INFO)
    mock_db_session.add = MagicMock()

    await RoomService(mock_db_session).create(RoomCreate(ttl=60), creator_id=42)

    records = [
        record for record in caplog.records
        if f' - {RoomState.CODE_9010} - ' in record.getMessage()
    ]
    assert len(records) == 1
    assert records[0].levelno == logging.INFO
    assert 'creator-id: 42' in records[0].getMessage()
