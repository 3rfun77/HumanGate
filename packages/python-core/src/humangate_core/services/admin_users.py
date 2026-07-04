from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from humangate_core.domain.enums import UserRole
from humangate_core.models.entities import User
from humangate_core.schemas.admin import AdminUserCreate, AdminUserUpdate
from humangate_core.security.passwords import hash_password
from humangate_core.services.exceptions import ConflictError, NotFoundError, ValidationError


class AdminUserService:
    """Admin user and role management."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_users(self) -> Sequence[User]:
        result = await self.session.scalars(select(User).order_by(User.created_at.desc()))
        return result.all()

    async def get_user(self, user_id: UUID) -> User:
        user = await self.session.get(User, user_id)
        if user is None:
            raise NotFoundError("Admin user was not found.", user_id=str(user_id))
        return user

    async def create_user(self, data: AdminUserCreate) -> User:
        role = self._parse_role(data.role)
        user = User(
            email=self._normalize_email(data.email),
            password_hash=hash_password(data.password),
            role=role,
            is_active=data.is_active,
        )
        self.session.add(user)
        await self._flush_or_conflict("Admin user email already exists.")
        return user

    async def update_user(self, user_id: UUID, data: AdminUserUpdate) -> User:
        user = await self.get_user(user_id)
        update_data = data.model_dump(exclude_unset=True)
        if "email" in update_data and update_data["email"] is not None:
            user.email = self._normalize_email(update_data["email"])
        if "password" in update_data and update_data["password"] is not None:
            user.password_hash = hash_password(update_data["password"])
        if "role" in update_data and update_data["role"] is not None:
            user.role = self._parse_role(update_data["role"])
        if "is_active" in update_data and update_data["is_active"] is not None:
            user.is_active = bool(update_data["is_active"])
        await self._flush_or_conflict("Admin user update conflicts with existing data.")
        return user

    async def deactivate_user(self, user_id: UUID) -> User:
        user = await self.get_user(user_id)
        user.is_active = False
        await self.session.flush()
        return user

    def _parse_role(self, role: str) -> UserRole:
        try:
            return UserRole(role)
        except ValueError as exc:
            raise ValidationError("Invalid admin user role.", role=role) from exc

    def _normalize_email(self, email: str) -> str:
        value = email.strip().lower()
        if "@" not in value:
            raise ValidationError("Admin user email is invalid.", email=email)
        return value

    async def _flush_or_conflict(self, message: str) -> None:
        try:
            await self.session.flush()
        except IntegrityError as exc:
            await self.session.rollback()
            raise ConflictError(message) from exc
