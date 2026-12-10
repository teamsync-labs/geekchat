# 'security.py' - сущности безопасности.
import bcrypt
from jwt import encode, decode, ExpiredSignatureError, InvalidTokenError
from datetime import datetime, timedelta, timezone
from core.config import settings as s
from typing import Optional
from app_logger import app_logger as al
from core.program_codes import UserState, LogLevel


class UserPassword:
    @staticmethod
    def hash_password(password):
        salt = bcrypt.gensalt(rounds=12)
        hashed = bcrypt.hashpw(password.encode('utf-8'), salt)

        return hashed.decode('utf-8')

    @staticmethod
    def verify_password(plain_password, hashed_password):
        return bcrypt.checkpw(plain_password.encode('utf-8'), hashed_password.encode('utf-8'))


class JwtToken:
    @staticmethod
    def create_access_token(user_id, expires_delta: Optional[timedelta] = None):
        if expires_delta:
            expire = datetime.now(timezone.utc) + expires_delta
        else:
            expire = datetime.now(timezone.utc) + timedelta(minutes=s.ACCESS_TOKEN_EXPIRE_MINUTES)

        token = encode(
            payload={'user_id': user_id, 'exp': expire, 'type': 'access'},
            key=s.JWT_SECRET,
            algorithm=s.JWT_ALGORITHM
        )

        al.create_log_line(LogLevel.INFO, UserState.CODE_5010, f'user-id: {user_id}')

        return token

    @staticmethod
    def verify_token(token, token_type = 'access'):
        try:
            payload = decode(token, s.JWT_SECRET, algorithms=[s.JWT_ALGORITHM])

            if payload.get('type') != token_type:
                al.create_log_line(LogLevel.ERROR, UserState.CODE_5020,
                                   f'reference {token_type}, current {payload.get('type')}')

                raise ValueError(UserState.CODE_5020)

            user_id = payload.get('user_id')

            if not user_id:
                al.create_log_line(LogLevel.ERROR, UserState.CODE_5021)

                raise ValueError(UserState.CODE_5021)

            return { 'user_id': user_id }

        except ExpiredSignatureError:
            al.create_log_line(LogLevel.ERROR, UserState.CODE_5022)

            raise ValueError(UserState.CODE_5022)

        except InvalidTokenError as e:
            al.create_log_line(LogLevel.ERROR, UserState.CODE_5023, f'{e}')

            raise ValueError(UserState.CODE_5023)
