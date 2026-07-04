from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ServiceError(Exception):
    code: str
    message: str
    status_code: int = 400
    details: dict[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        Exception.__init__(self, self.message)


class NotFoundError(ServiceError):
    def __init__(self, message: str = "Resource was not found.", **details: object) -> None:
        super().__init__("not_found", message, 404, details)


class ConflictError(ServiceError):
    def __init__(self, message: str = "Resource already exists.", **details: object) -> None:
        super().__init__("conflict", message, 409, details)


class ValidationError(ServiceError):
    def __init__(self, message: str = "Invalid input.", **details: object) -> None:
        super().__init__("validation_error", message, 422, details)


class DisabledError(ServiceError):
    def __init__(self, message: str = "Resource is disabled.", **details: object) -> None:
        super().__init__("disabled", message, 403, details)


class AuthenticationError(ServiceError):
    def __init__(self, message: str = "Authentication failed.", **details: object) -> None:
        super().__init__("authentication_failed", message, 401, details)


class AuthorizationError(ServiceError):
    def __init__(self, message: str = "Access is forbidden.", **details: object) -> None:
        super().__init__("forbidden", message, 403, details)
