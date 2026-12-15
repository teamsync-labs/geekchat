# 'test_ws_rooms_logging.py' - тесты логирования событий WebSocket комнат.
import logging
import uuid
import pytest
from starlette.websockets import WebSocketDisconnect
from core.program_codes import UserState as us, RoomState as rs, WebsocketState as ws


WS_PREFIX = '/ws'
CREATOR_ID = 1
GUEST_ID = 0

def _logged(caplog, code):
    marker = f' - {code} - '
    return [record for record in caplog.records if marker in record.getMessage()]

def _ws_url(room_id: uuid.UUID, user_id: int):
    return f'{WS_PREFIX}/rooms/{room_id}/{user_id}'

def _setup_joinable_room(mock_room_service, mock_auth_service, room_id: uuid.UUID,
                         total_users: int = 10):
    mock_room_service.get_room_by_id.return_value = {'room_id': str(room_id), 'status': 'active'}
    mock_room_service.check_room_joinable.return_value = True
    mock_room_service.get_creator_by_room_id.return_value = CREATOR_ID
    mock_auth_service.get_count_users.return_value = total_users

def test_room_not_found_logs_error(ws_client, mock_room_service, caplog):
    caplog.set_level(logging.INFO)
    room_id = uuid.uuid4()
    mock_room_service.get_room_by_id.return_value = None

    with pytest.raises(WebSocketDisconnect):
        with ws_client.websocket_connect(_ws_url(room_id, CREATOR_ID)) as socket:
            socket.receive_json()

    records = _logged(caplog, rs.CODE_9001)
    assert len(records) == 1
    assert records[0].levelno == logging.ERROR

def test_room_not_joinable_logs_warning(ws_client, mock_room_service, caplog):
    caplog.set_level(logging.INFO)
    room_id = uuid.uuid4()
    mock_room_service.get_room_by_id.return_value = {'room_id': str(room_id), 'status': 'ended'}
    mock_room_service.check_room_joinable.return_value = rs.CODE_9002

    with pytest.raises(WebSocketDisconnect):
        with ws_client.websocket_connect(_ws_url(room_id, CREATOR_ID)) as socket:
            socket.receive_json()

    records = _logged(caplog, rs.CODE_9002)
    assert len(records) == 1
    assert records[0].levelno == logging.WARNING

@pytest.mark.parametrize(('user_id', 'total_users', 'code'), [
    (GUEST_ID, 10, ws.CODE_7002),
    (999, 10, us.CODE_5201),
    (CREATOR_ID, 0, ws.CODE_7001),
])
def test_join_rejection_logs_error(ws_client, mock_room_service, mock_auth_service,
                                   caplog, user_id, total_users, code):
    caplog.set_level(logging.INFO)
    room_id = uuid.uuid4()
    _setup_joinable_room(mock_room_service, mock_auth_service, room_id, total_users)

    with pytest.raises(WebSocketDisconnect):
        with ws_client.websocket_connect(_ws_url(room_id, user_id)) as socket:
            socket.receive_json()

    records = _logged(caplog, code)
    assert len(records) == 1
    assert records[0].levelno == logging.ERROR

def test_busy_room_rejection_logs_error(ws_client, mock_room_service, mock_auth_service, caplog):
    caplog.set_level(logging.INFO)
    room_id = uuid.uuid4()
    _setup_joinable_room(mock_room_service, mock_auth_service, room_id)

    with ws_client.websocket_connect(_ws_url(room_id, CREATOR_ID)):
        with ws_client.websocket_connect(_ws_url(room_id, GUEST_ID)):
            with pytest.raises(WebSocketDisconnect):
                with ws_client.websocket_connect(_ws_url(room_id, GUEST_ID)) as socket:
                    socket.receive_json()

    records = _logged(caplog, rs.CODE_9004)
    assert len(records) == 1
    assert records[0].levelno == logging.ERROR

def test_join_and_disconnect_events_log_user_ids(
        ws_client, mock_room_service, mock_auth_service, caplog):
    caplog.set_level(logging.INFO)
    room_id = uuid.uuid4()
    _setup_joinable_room(mock_room_service, mock_auth_service, room_id)

    with ws_client.websocket_connect(_ws_url(room_id, CREATOR_ID)) as owner:
        with ws_client.websocket_connect(_ws_url(room_id, GUEST_ID)):
            owner.receive_json()

    joined_records = _logged(caplog, ws.CODE_7010)
    assert len(joined_records) == 2
    assert all(record.levelno == logging.INFO for record in joined_records)
    assert {
        user_id for user_id in (CREATOR_ID, GUEST_ID)
        if any(f'user-id: {user_id}' in record.getMessage() for record in joined_records)
    } == {CREATOR_ID, GUEST_ID}

    disconnected_records = _logged(caplog, ws.CODE_7011)
    assert len(disconnected_records) == 2
    assert all(record.levelno == logging.INFO for record in disconnected_records)
    assert {
        user_id for user_id in (CREATOR_ID, GUEST_ID)
        if any(f'user-id: {user_id}' in record.getMessage() for record in disconnected_records)
    } == {CREATOR_ID, GUEST_ID}

@pytest.mark.parametrize(('message_type', 'payload', 'secret'), [
    ('offer', {'sdp': 'offer-private-sdp'}, 'offer-private-sdp'),
    ('answer', {'sdp': 'answer-private-sdp'}, 'answer-private-sdp'),
    ('ice-candidate', {'candidate': 'private-ice-candidate'}, 'private-ice-candidate'),
])
def test_signaling_relay_logs_metadata_without_payload(
        ws_client, mock_room_service, mock_auth_service, caplog,
        message_type, payload, secret):
    caplog.set_level(logging.INFO)
    room_id = uuid.uuid4()
    _setup_joinable_room(mock_room_service, mock_auth_service, room_id)

    with ws_client.websocket_connect(_ws_url(room_id, CREATOR_ID)) as owner:
        with ws_client.websocket_connect(_ws_url(room_id, GUEST_ID)) as guest:
            owner.receive_json()
            owner.send_json({'type': message_type, 'payload': payload})
            assert guest.receive_json()['type'] == message_type

    records = _logged(caplog, ws.CODE_7012)
    assert len(records) == 1
    assert records[0].levelno == logging.INFO
    assert f'user-id: {CREATOR_ID}' in records[0].getMessage()
    assert f'message-type: {message_type}' in records[0].getMessage()
    assert secret not in caplog.text

def test_signaling_without_peer_logs_warning_without_payload(
        ws_client, mock_room_service, mock_auth_service, caplog):
    caplog.set_level(logging.INFO)
    room_id = uuid.uuid4()
    _setup_joinable_room(mock_room_service, mock_auth_service, room_id)
    secret = 'offer-private-sdp'

    with ws_client.websocket_connect(_ws_url(room_id, CREATOR_ID)) as owner:
        owner.send_json({'type': 'offer', 'payload': {'sdp': secret}})
        assert owner.receive_json() == {'type': 'error', 'detail': ws.CODE_7003}

    records = _logged(caplog, ws.CODE_7003)
    assert len(records) == 1
    assert records[0].levelno == logging.WARNING
    assert f'user-id: {CREATOR_ID}' in records[0].getMessage()
    assert 'message-type: offer' in records[0].getMessage()
    assert secret not in caplog.text
