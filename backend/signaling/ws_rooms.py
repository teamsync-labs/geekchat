# 'ws_rooms.py' - эндпоинт вебсокет соединения.
from uuid import UUID
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status, Depends
from pydantic import ValidationError
from api.deps.services import get_room_service, get_auth_service
from services.room import RoomService
from services.auth import AuthService
from signaling.manager import manager
from signaling.schema import SignalMessage
from core.program_codes import RoomState as rs, WebsocketState as ws, LogLevel
from app_logger import app_logger as al


router = APIRouter()

@router.websocket('/rooms/{room_id}/{user_id}')
async def ws_room(websocket: WebSocket, room_id: UUID, user_id: int,
                  room_service: RoomService = Depends(get_room_service),
                  user_service: AuthService = Depends(get_auth_service)):

    await websocket.accept()

    room = await room_service.get_room_by_id(room_id)
    if room is None:
        al.create_log_line(LogLevel.ERROR, rs.CODE_9001)
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason=rs.CODE_9001)

        return

    availability_status = await room_service.check_room_joinable(room)
    if availability_status is not True:
        al.create_log_line(LogLevel.WARNING, availability_status)
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason=availability_status)

        return

    creator_id = await room_service.get_creator_by_room_id(room_id)
    total_users = await user_service.get_count_users()

    join_status, error_code, session_id = await manager.try_join(room_id, user_id, websocket,
                                                                 creator_id=creator_id, total_users=total_users)

    if not join_status:
        al.create_log_line(LogLevel.ERROR, error_code)
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason=error_code)

        return

    al.create_log_line(LogLevel.INFO, ws.CODE_7010, f'user-id: {user_id}')
    await manager.broadcast(room_id, {'type': 'peer-joined', 'user_id': user_id}, exclude_session_id=session_id)

    try:
        while True:
            raw_data = await websocket.receive_json()

            try:
                message = SignalMessage(**raw_data)
            except ValidationError as e:
                await websocket.send_json({'type': 'error', 'detail': e.errors()})

                continue

            delivered = await manager.send_to_peer(
                room_id, sender_session_id=session_id,
                message={
                    'type': message.type,
                    'from_user_id': user_id,
                    'payload': message.payload
                },
            )
            if not delivered:
                al.create_log_line(
                    LogLevel.WARNING, ws.CODE_7003,
                    f'user-id: {user_id} - message-type: {message.type}')
                await websocket.send_json({'type': 'error', 'detail': ws.CODE_7003})
            else:
                al.create_log_line(
                    LogLevel.INFO, ws.CODE_7012,
                    f'user-id: {user_id} - message-type: {message.type}')

    except WebSocketDisconnect:
        pass

    finally:
        al.create_log_line(LogLevel.INFO, ws.CODE_7011, f'user-id: {user_id} - session-id: {session_id}')

        await manager.remove(room_id, session_id)
        await manager.broadcast(room_id, {'type': 'peer-left', 'user_id': user_id}, exclude_session_id=session_id)
