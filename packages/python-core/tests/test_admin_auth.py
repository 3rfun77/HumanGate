from datetime import datetime, timedelta, timezone
from uuid import uuid4
import unittest

from humangate_core.domain.enums import UserRole
from humangate_core.models.entities import User
from humangate_core.security.passwords import hash_password, verify_password
from humangate_core.services.admin_auth import AdminAuthService
from humangate_core.services.exceptions import AuthenticationError


class PasswordHashTests(unittest.TestCase):
    def test_password_hash_verification(self) -> None:
        password_hash = hash_password("correct-password")

        self.assertTrue(verify_password("correct-password", password_hash))
        self.assertFalse(verify_password("wrong-password", password_hash))
        self.assertFalse(verify_password("correct-password", "not-a-valid-hash"))


class AdminAuthTokenTests(unittest.TestCase):
    def test_admin_access_token_round_trip(self) -> None:
        user_id = uuid4()
        user = User(
            id=user_id,
            email="admin@example.test",
            password_hash=hash_password("password"),
            role=UserRole.owner,
            is_active=True,
        )
        service = AdminAuthService(None, signing_secret="test-secret", token_ttl_seconds=60)
        now = datetime(2026, 1, 1, tzinfo=timezone.utc)

        token = service.create_access_token(user, now=now)
        claims = service.verify_access_token(token, now=now + timedelta(seconds=1))

        self.assertEqual(claims.user_id, user_id)
        self.assertIsNotNone(claims.session_id)
        self.assertEqual(claims.email, "admin@example.test")
        self.assertEqual(claims.role, "owner")

    def test_admin_access_token_expiry(self) -> None:
        user = User(
            id=uuid4(),
            email="admin@example.test",
            password_hash=hash_password("password"),
            role=UserRole.owner,
            is_active=True,
        )
        service = AdminAuthService(None, signing_secret="test-secret", token_ttl_seconds=1)
        now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        token = service.create_access_token(user, now=now)

        with self.assertRaises(AuthenticationError):
            service.verify_access_token(token, now=now + timedelta(seconds=2))


if __name__ == "__main__":
    unittest.main()
