from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID, uuid4

from humangate_core.schemas.public import TokenPayload
from humangate_core.security.hashing import hash_sensitive_value
from humangate_core.security.tokens import TokenDecodeError, decode_token, sign_token, token_fingerprint
from humangate_core.services.exceptions import ValidationError


class TokenService:
    """Signed, short-lived, single-use challenge and response tokens."""

    def __init__(self, signing_secret: str, privacy_salt: str) -> None:
        self.signing_secret = signing_secret
        self.privacy_salt = privacy_salt

    def create_challenge_token(
        self,
        *,
        project_id: UUID,
        site_key: str,
        action: str,
        domain: str,
        challenge_id: UUID,
        ttl_seconds: int,
        remote_ip: str | None = None,
        session_id: str | None = None,
    ) -> str:
        return self._create_token(
            token_type="challenge",
            project_id=project_id,
            site_key=site_key,
            action=action,
            domain=domain,
            challenge_id=challenge_id,
            ttl_seconds=ttl_seconds,
            remote_ip=remote_ip,
            session_id=session_id,
        )

    def create_response_token(
        self,
        *,
        project_id: UUID,
        site_key: str,
        action: str,
        domain: str,
        challenge_id: UUID,
        ttl_seconds: int,
        remote_ip: str | None = None,
        session_id: str | None = None,
    ) -> str:
        return self._create_token(
            token_type="response",
            project_id=project_id,
            site_key=site_key,
            action=action,
            domain=domain,
            challenge_id=challenge_id,
            ttl_seconds=ttl_seconds,
            remote_ip=remote_ip,
            session_id=session_id,
        )

    def verify_challenge_token(self, token: str) -> TokenPayload:
        payload = self.decode_token(token)
        self._require_type(payload, "challenge")
        return payload

    def verify_response_token(self, token: str) -> TokenPayload:
        payload = self.decode_token(token)
        self._require_type(payload, "response")
        return payload

    def decode_token(self, token: str) -> TokenPayload:
        try:
            raw_payload = decode_token(token, self.signing_secret)
        except TokenDecodeError as exc:
            raise ValidationError(exc.message, error_code=exc.code) from exc

        now = datetime.now(timezone.utc)
        try:
            payload = TokenPayload(
                token_type=str(raw_payload["token_type"]),
                token_id=str(raw_payload["jti"]),
                project_id=str(raw_payload["project_id"]),
                site_key=str(raw_payload["site_key"]),
                action=str(raw_payload["action"]),
                domain=str(raw_payload["domain"]),
                challenge_id=str(raw_payload.get("challenge_id")) if raw_payload.get("challenge_id") else None,
                remote_ip_hash=str(raw_payload.get("remote_ip_hash")) if raw_payload.get("remote_ip_hash") else None,
                session_hash=str(raw_payload.get("session_hash")) if raw_payload.get("session_hash") else None,
                issued_at=datetime.fromtimestamp(int(raw_payload["iat"]), tz=timezone.utc),
                expires_at=datetime.fromtimestamp(int(raw_payload["exp"]), tz=timezone.utc),
                nonce=str(raw_payload["nonce"]),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise ValidationError("Token payload is invalid.", error_code="invalid_token") from exc

        if payload.expires_at <= now:
            raise ValidationError("Token is expired.", error_code="expired_token")
        return payload

    def hash_token(self, token: str) -> str:
        return token_fingerprint(token)

    def hash_ip(self, remote_ip: str | None) -> str | None:
        if not remote_ip:
            return None
        return hash_sensitive_value(remote_ip, self.privacy_salt)

    def hash_session(self, session_id: str | None) -> str | None:
        if not session_id:
            return None
        return hash_sensitive_value(session_id, self.privacy_salt)

    def _create_token(
        self,
        *,
        token_type: str,
        project_id: UUID,
        site_key: str,
        action: str,
        domain: str,
        challenge_id: UUID,
        ttl_seconds: int,
        remote_ip: str | None,
        session_id: str | None,
    ) -> str:
        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(seconds=ttl_seconds)
        payload: dict[str, Any] = {
            "token_type": token_type,
            "jti": str(uuid4()),
            "project_id": str(project_id),
            "site_key": site_key,
            "action": action,
            "domain": domain,
            "challenge_id": str(challenge_id),
            "remote_ip_hash": self.hash_ip(remote_ip),
            "session_hash": self.hash_session(session_id),
            "iat": int(now.timestamp()),
            "exp": int(expires_at.timestamp()),
            "nonce": uuid4().hex,
        }
        return sign_token(payload, self.signing_secret)

    def _require_type(self, payload: TokenPayload, expected_type: str) -> None:
        if payload.token_type != expected_type:
            raise ValidationError("Token type is invalid.", error_code="invalid_token")
