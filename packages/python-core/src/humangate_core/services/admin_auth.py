from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from humangate_core.models.entities import AdminSession, User
from humangate_core.security.hashing import hash_sensitive_value
from humangate_core.security.passwords import verify_password
from humangate_core.security.tokens import TokenDecodeError, decode_token, sign_token, token_fingerprint
from humangate_core.services.exceptions import AuthenticationError, DisabledError, ValidationError

ADMIN_ACCESS_TOKEN_TYPE = "admin_access"


@dataclass(frozen=True)
class AdminTokenClaims:
    user_id: UUID
    session_id: UUID
    email: str
    role: str
    expires_at: datetime


class AdminAuthService:
    """Admin password login and short-lived bearer token verification."""

    def __init__(
        self,
        session: AsyncSession | None,
        *,
        signing_secret: str,
        token_ttl_seconds: int = 3600,
        privacy_salt: str = "",
    ) -> None:
        self.session = session
        self.signing_secret = signing_secret
        self.token_ttl_seconds = token_ttl_seconds
        self.privacy_salt = privacy_salt

    async def authenticate(self, *, email: str, password: str) -> User:
        if self.session is None:
            raise RuntimeError("AdminAuthService.authenticate requires a database session.")

        normalized_email = email.strip().lower()
        user = await self.session.scalar(select(User).where(User.email == normalized_email))
        if user is None or not verify_password(password, user.password_hash):
            raise AuthenticationError("Invalid email or password.", error_code="invalid_credentials")
        if not user.is_active:
            raise DisabledError("Admin user is disabled.", error_code="user_disabled")
        return user

    async def get_user_from_token(self, token: str) -> User:
        if self.session is None:
            raise RuntimeError("AdminAuthService.get_user_from_token requires a database session.")

        user, _session = await self.get_user_and_session_from_token(token)
        return user

    async def get_user_and_session_from_token(self, token: str) -> tuple[User, AdminSession]:
        if self.session is None:
            raise RuntimeError("AdminAuthService.get_user_and_session_from_token requires a database session.")

        claims = self.verify_access_token(token)
        admin_session = await self.session.get(AdminSession, claims.session_id)
        if admin_session is None:
            raise AuthenticationError("Admin session is invalid.", error_code="invalid_session")
        if admin_session.user_id != claims.user_id:
            raise AuthenticationError("Admin session subject is invalid.", error_code="invalid_session")
        if admin_session.token_hash != token_fingerprint(token):
            raise AuthenticationError("Admin session token is invalid.", error_code="invalid_token")

        now = datetime.now(timezone.utc)
        if admin_session.revoked_at is not None:
            raise AuthenticationError("Admin session has been revoked.", error_code="revoked_token")
        if self._is_expired(admin_session.expires_at, now):
            raise AuthenticationError("Admin session has expired.", error_code="expired_token")

        user = await self.session.get(User, claims.user_id)
        if user is None:
            raise AuthenticationError("Admin token subject is invalid.", error_code="invalid_token")
        if not user.is_active:
            raise DisabledError("Admin user is disabled.", error_code="user_disabled")

        admin_session.last_used_at = now
        await self.session.flush()
        return user, admin_session

    async def create_session_token(
        self,
        user: User,
        *,
        remote_ip: str | None = None,
        user_agent: str | None = None,
        now: datetime | None = None,
    ) -> tuple[str, AdminSession]:
        if self.session is None:
            raise RuntimeError("AdminAuthService.create_session_token requires a database session.")

        issued_at = now or datetime.now(timezone.utc)
        expires_at = issued_at + timedelta(seconds=self.token_ttl_seconds)
        admin_session = AdminSession(
            id=uuid4(),
            user_id=user.id,
            token_hash="pending",
            remote_ip_hash=self._hash_optional(remote_ip),
            user_agent_hash=self._hash_optional(user_agent),
            expires_at=expires_at,
            last_used_at=issued_at,
        )
        token = self.create_access_token(user, now=issued_at, session_id=admin_session.id)
        admin_session.token_hash = token_fingerprint(token)
        self.session.add(admin_session)
        await self.session.flush()
        return token, admin_session

    async def revoke_token(self, token: str) -> AdminSession:
        if self.session is None:
            raise RuntimeError("AdminAuthService.revoke_token requires a database session.")

        claims = self.verify_access_token(token)
        admin_session = await self.session.get(AdminSession, claims.session_id)
        if admin_session is None or admin_session.token_hash != token_fingerprint(token):
            raise AuthenticationError("Admin session is invalid.", error_code="invalid_session")
        if admin_session.revoked_at is None:
            admin_session.revoked_at = datetime.now(timezone.utc)
            await self.session.flush()
        return admin_session

    async def revoke_session(self, session_id: UUID) -> AdminSession:
        if self.session is None:
            raise RuntimeError("AdminAuthService.revoke_session requires a database session.")

        admin_session = await self.session.get(AdminSession, session_id)
        if admin_session is None:
            raise AuthenticationError("Admin session is invalid.", error_code="invalid_session")
        if admin_session.revoked_at is None:
            admin_session.revoked_at = datetime.now(timezone.utc)
            await self.session.flush()
        return admin_session

    async def list_sessions(self, *, user_id: UUID | None = None) -> list[AdminSession]:
        if self.session is None:
            raise RuntimeError("AdminAuthService.list_sessions requires a database session.")

        stmt = select(AdminSession).order_by(AdminSession.created_at.desc())
        if user_id is not None:
            stmt = stmt.where(AdminSession.user_id == user_id)
        result = await self.session.scalars(stmt)
        return list(result.all())

    async def revoke_user_sessions(
        self,
        user_id: UUID,
        *,
        except_session_id: UUID | None = None,
    ) -> int:
        sessions = await self.list_sessions(user_id=user_id)
        now = datetime.now(timezone.utc)
        revoked = 0
        for admin_session in sessions:
            if admin_session.id == except_session_id or admin_session.revoked_at is not None:
                continue
            admin_session.revoked_at = now
            revoked += 1
        await self.session.flush()
        return revoked

    def create_access_token(
        self,
        user: User,
        *,
        now: datetime | None = None,
        session_id: UUID | None = None,
    ) -> str:
        issued_at = now or datetime.now(timezone.utc)
        expires_at = issued_at.timestamp() + self.token_ttl_seconds
        token_session_id = session_id or uuid4()
        payload = {
            "token_type": ADMIN_ACCESS_TOKEN_TYPE,
            "sub": str(user.id),
            "sid": str(token_session_id),
            "email": user.email,
            "role": user.role.value if hasattr(user.role, "value") else str(user.role),
            "iat": int(issued_at.timestamp()),
            "exp": int(expires_at),
            "nonce": secrets.token_urlsafe(16),
        }
        return sign_token(payload, self.signing_secret)

    def verify_access_token(self, token: str, *, now: datetime | None = None) -> AdminTokenClaims:
        try:
            payload = decode_token(token, self.signing_secret)
        except TokenDecodeError as exc:
            raise AuthenticationError("Admin token is invalid.", error_code=exc.code) from exc

        if payload.get("token_type") != ADMIN_ACCESS_TOKEN_TYPE:
            raise AuthenticationError("Admin token type is invalid.", error_code="invalid_token")

        try:
            expires_at_raw = int(str(payload["exp"]))
            user_id = UUID(str(payload["sub"]))
            session_id = UUID(str(payload["sid"]))
            email = str(payload["email"])
            role = str(payload["role"])
        except (KeyError, TypeError, ValueError) as exc:
            raise AuthenticationError("Admin token payload is invalid.", error_code="invalid_token") from exc

        current_time = now or datetime.now(timezone.utc)
        expires_at = datetime.fromtimestamp(expires_at_raw, tz=timezone.utc)
        if expires_at <= current_time:
            raise AuthenticationError("Admin token has expired.", error_code="expired_token")

        if not email:
            raise ValidationError("Admin token email is invalid.", error_code="invalid_token")

        return AdminTokenClaims(
            user_id=user_id,
            session_id=session_id,
            email=email,
            role=role,
            expires_at=expires_at,
        )

    def _hash_optional(self, value: str | None) -> str | None:
        if not value:
            return None
        return hash_sensitive_value(value, self.privacy_salt)

    def _is_expired(self, expires_at: datetime, now: datetime) -> bool:
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        return expires_at <= now
