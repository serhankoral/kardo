from __future__ import annotations

import hashlib
import ipaddress
import json
import math
import os
import re
import secrets
import subprocess
import time
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Callable, Iterable, Mapping, Sequence
from urllib.parse import urlsplit
from uuid import uuid4

from starlette.responses import PlainTextResponse

from .database import connect


class Capability(str, Enum):
    READ = "READ"
    PROPOSE = "PROPOSE"
    EXECUTE = "EXECUTE"
    ADMIN = "ADMIN"
    APPROVAL = "APPROVAL"


class ActorKind(str, Enum):
    USER = "user"
    DESKTOP = "desktop"
    MODEL = "model"
    BACKEND = "backend"


class SecurityError(RuntimeError):
    def __init__(self, reason_code: str) -> None:
        super().__init__(reason_code)
        self.reason_code = reason_code


@dataclass(frozen=True)
class Principal:
    kind: ActorKind
    resources: frozenset[str]


@dataclass(frozen=True)
class ActionRequest:
    capability: Capability
    operation: str
    resource: str
    target: str = ""
    arguments: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.capability, Capability):
            raise SecurityError("invalid_capability")
        if not isinstance(self.operation, str) or not self.operation or len(self.operation) > 128 or "\x00" in self.operation:
            raise SecurityError("invalid_operation")
        if not isinstance(self.resource, str) or not self.resource or len(self.resource) > 512 or "\x00" in self.resource:
            raise SecurityError("invalid_resource")
        if not isinstance(self.target, str) or len(self.target) > 4096 or "\x00" in self.target:
            raise SecurityError("invalid_target")
        if len(self.arguments) > 256 or any(
            not isinstance(value, str) or "\x00" in value or len(value) > 4096
            for value in self.arguments
        ):
            raise SecurityError("invalid_arguments")

    @property
    def scope_digest(self) -> str:
        encoded = json.dumps(
            {
                "capability": self.capability.value,
                "operation": self.operation,
                "resource": self.resource,
                "target": self.target,
                "arguments": self.arguments,
            },
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        ).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()


@dataclass(frozen=True)
class IssuedApproval:
    approval_id: str
    token: str
    expires_at: int


def _audit(
    connection,
    *,
    actor: ActorKind,
    event_type: str,
    action: ActionRequest,
    outcome: str,
    reason_code: str,
    request_id: str,
    occurred_at: int,
) -> None:
    connection.execute(
        """INSERT INTO security_audit_events
           (occurred_at, actor_kind, event_type, capability, scope_digest,
            outcome, reason_code, request_id)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            occurred_at,
            actor.value,
            event_type,
            action.capability.value,
            action.scope_digest,
            outcome,
            reason_code,
            request_id,
        ),
    )


class AuthorizationService:
    """Deny by default; model actors can read/propose but never execute or approve."""

    MAX_APPROVAL_TTL_SECONDS = 600

    def __init__(self, database_path: Path, *, clock: Callable[[], float] = time.time) -> None:
        self.database_path = database_path
        self.clock = clock

    def issue_approval(
        self,
        principal: Principal,
        action: ActionRequest,
        *,
        expires_in_seconds: int = 300,
    ) -> IssuedApproval:
        now = int(self.clock())
        if principal.kind is not ActorKind.USER:
            self._record_denial(principal.kind, action, "approval_requires_user", now)
            raise SecurityError("approval_requires_user")
        if action.resource not in principal.resources:
            self._record_denial(principal.kind, action, "resource_out_of_scope", now)
            raise SecurityError("resource_out_of_scope")
        if action.capability not in {Capability.EXECUTE, Capability.ADMIN}:
            self._record_denial(principal.kind, action, "approval_scope_not_executable", now)
            raise SecurityError("approval_scope_not_executable")
        if not 1 <= expires_in_seconds <= self.MAX_APPROVAL_TTL_SECONDS:
            self._record_denial(principal.kind, action, "invalid_approval_ttl", now)
            raise SecurityError("invalid_approval_ttl")

        approval_id = str(uuid4())
        token = secrets.token_urlsafe(32)
        token_digest = hashlib.sha256(token.encode("ascii")).hexdigest()
        expires_at = now + expires_in_seconds
        request_id = str(uuid4())
        with connect(self.database_path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                connection.execute(
                    """INSERT INTO security_approvals
                       (approval_id, token_digest, capability, resource_digest,
                        scope_digest, issued_at, expires_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (
                        approval_id,
                        token_digest,
                        action.capability.value,
                        self._resource_digest(action.resource),
                        action.scope_digest,
                        now,
                        expires_at,
                    ),
                )
                _audit(
                    connection,
                    actor=principal.kind,
                    event_type="approval_issued",
                    action=action,
                    outcome="ALLOW",
                    reason_code="user_approved",
                    request_id=request_id,
                    occurred_at=now,
                )
                connection.commit()
            except Exception:
                connection.rollback()
                raise
        return IssuedApproval(approval_id, token, expires_at)

    def revoke_approval(self, principal: Principal, approval_id: str) -> bool:
        now = int(self.clock())
        if principal.kind is not ActorKind.USER:
            raise SecurityError("revocation_requires_user")
        with connect(self.database_path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                row = connection.execute(
                    "SELECT capability, resource_digest, scope_digest, revoked_at, consumed_at FROM security_approvals WHERE approval_id = ?",
                    (approval_id,),
                ).fetchone()
                if row is None or row["revoked_at"] is not None or row["consumed_at"] is not None:
                    connection.commit()
                    return False
                if row["resource_digest"] not in {
                    self._resource_digest(resource) for resource in principal.resources
                }:
                    connection.execute(
                        """INSERT INTO security_audit_events
                           (occurred_at, actor_kind, event_type, capability, scope_digest,
                            outcome, reason_code, request_id)
                           VALUES (?, ?, 'approval_revocation', ?, ?, 'DENY', 'resource_out_of_scope', ?)""",
                        (
                            now,
                            principal.kind.value,
                            row["capability"],
                            row["scope_digest"],
                            str(uuid4()),
                        ),
                    )
                    connection.commit()
                    raise SecurityError("resource_out_of_scope")
                connection.execute(
                    "UPDATE security_approvals SET revoked_at = ? WHERE approval_id = ? AND revoked_at IS NULL AND consumed_at IS NULL",
                    (now, approval_id),
                )
                connection.execute(
                    """INSERT INTO security_audit_events
                       (occurred_at, actor_kind, event_type, capability, scope_digest,
                        outcome, reason_code, request_id)
                       VALUES (?, ?, 'approval_revoked', ?, ?, 'ALLOW', 'user_revoked', ?)""",
                    (now, principal.kind.value, row["capability"], row["scope_digest"], str(uuid4())),
                )
                connection.commit()
                return True
            except Exception:
                connection.rollback()
                raise

    def authorize(
        self,
        principal: Principal,
        action: ActionRequest,
        *,
        approval_token: str | None = None,
    ) -> None:
        now = int(self.clock())
        if action.resource not in principal.resources:
            self._record_denial(principal.kind, action, "resource_out_of_scope", now)
            raise SecurityError("resource_out_of_scope")

        if action.capability in {Capability.READ, Capability.PROPOSE}:
            allowed_kinds = {
                Capability.READ: {ActorKind.USER, ActorKind.DESKTOP, ActorKind.MODEL, ActorKind.BACKEND},
                Capability.PROPOSE: {ActorKind.USER, ActorKind.DESKTOP, ActorKind.MODEL},
            }[action.capability]
            if principal.kind not in allowed_kinds:
                self._record_denial(principal.kind, action, "capability_denied", now)
                raise SecurityError("capability_denied")
            self._record_allow(principal.kind, action, "policy_granted", now)
            return

        if action.capability in {Capability.EXECUTE, Capability.ADMIN}:
            if principal.kind is not ActorKind.BACKEND:
                self._record_denial(principal.kind, action, "execution_actor_denied", now)
                raise SecurityError("execution_actor_denied")
            if not approval_token:
                self._record_denial(principal.kind, action, "approval_required", now)
                raise SecurityError("approval_required")
            self._consume_approval(principal.kind, action, approval_token, now)
            return

        self._record_denial(principal.kind, action, "approval_capability_requires_user_flow", now)
        raise SecurityError("approval_capability_requires_user_flow")

    def _consume_approval(
        self,
        actor: ActorKind,
        action: ActionRequest,
        token: str,
        now: int,
    ) -> None:
        token_digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
        request_id = str(uuid4())
        with connect(self.database_path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                row = connection.execute(
                    """SELECT approval_id, capability, scope_digest, expires_at,
                              consumed_at, revoked_at
                       FROM security_approvals WHERE token_digest = ?""",
                    (token_digest,),
                ).fetchone()
                reason = "approval_unknown"
                if row is not None:
                    if row["capability"] != action.capability.value or row["scope_digest"] != action.scope_digest:
                        reason = "approval_scope_mismatch"
                    elif row["revoked_at"] is not None:
                        reason = "approval_revoked"
                    elif row["consumed_at"] is not None:
                        reason = "approval_replayed"
                    elif now >= row["expires_at"]:
                        reason = "approval_expired"
                    else:
                        updated = connection.execute(
                            """UPDATE security_approvals SET consumed_at = ?
                               WHERE approval_id = ? AND consumed_at IS NULL
                                 AND revoked_at IS NULL AND expires_at > ?""",
                            (now, row["approval_id"], now),
                        ).rowcount
                        reason = "approval_consumed" if updated == 1 else "approval_unavailable"

                outcome = "ALLOW" if reason == "approval_consumed" else "DENY"
                _audit(
                    connection,
                    actor=actor,
                    event_type="approval_consumed",
                    action=action,
                    outcome=outcome,
                    reason_code=reason,
                    request_id=request_id,
                    occurred_at=now,
                )
                connection.commit()
            except Exception:
                connection.rollback()
                raise
        if reason != "approval_consumed":
            raise SecurityError(reason)

    def _record_denial(
        self, actor: ActorKind, action: ActionRequest, reason: str, now: int
    ) -> None:
        self._record_event(actor, action, "DENY", reason, now)

    def _record_allow(self, actor: ActorKind, action: ActionRequest, reason: str, now: int) -> None:
        self._record_event(actor, action, "ALLOW", reason, now)

    def _record_event(
        self, actor: ActorKind, action: ActionRequest, outcome: str, reason: str, now: int
    ) -> None:
        with connect(self.database_path) as connection:
            _audit(
                connection,
                actor=actor,
                event_type="authorization",
                action=action,
                outcome=outcome,
                reason_code=reason,
                request_id=str(uuid4()),
                occurred_at=now,
            )
            connection.commit()

    @staticmethod
    def _resource_digest(resource: str) -> str:
        return hashlib.sha256(resource.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class WorkspaceBoundary:
    root: Path

    def __post_init__(self) -> None:
        try:
            root = self.root.expanduser().resolve(strict=True)
        except (OSError, RuntimeError) as exc:
            raise SecurityError("workspace_root_unavailable") from exc
        if not root.is_dir():
            raise SecurityError("workspace_root_not_directory")
        object.__setattr__(self, "root", root)

    def resolve(self, candidate: str | Path, *, must_exist: bool = False) -> Path:
        try:
            path = Path(candidate).expanduser()
            if not path.is_absolute():
                path = self.root / path
            resolved = path.resolve(strict=must_exist)
            resolved.relative_to(self.root)
        except (OSError, RuntimeError, ValueError) as exc:
            raise SecurityError("path_outside_workspace_or_invalid") from exc
        return resolved


@dataclass(frozen=True)
class ProcessSpec:
    executable: Path
    arguments: tuple[str, ...]
    working_directory: Path
    timeout_seconds: float
    resource: str
    environment: tuple[tuple[str, str], ...] = ()

    def action(self) -> ActionRequest:
        environment_digest = hashlib.sha256(
            json.dumps(self.environment, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        ).hexdigest()
        return ActionRequest(
            capability=Capability.EXECUTE,
            operation="process.launch",
            resource=self.resource,
            target=str(self.working_directory),
            arguments=(str(self.executable), *self.arguments, f"environment-sha256:{environment_digest}"),
        )


class ProcessBoundary:
    def __init__(
        self,
        workspace: WorkspaceBoundary,
        allowed_executables: Iterable[Path],
        *,
        maximum_timeout_seconds: float = 60.0,
    ) -> None:
        self.workspace = workspace
        self.allowed_executables = frozenset(
            path.expanduser().resolve(strict=True) for path in allowed_executables
        )
        self.maximum_timeout_seconds = maximum_timeout_seconds

    def run(
        self,
        spec: ProcessSpec,
        *,
        authorization: AuthorizationService,
        principal: Principal,
        approval_token: str | None,
    ) -> subprocess.CompletedProcess[bytes]:
        normalized = self.prepare(spec)
        environment = self._child_environment(dict(normalized.environment))
        authorization.authorize(
            principal,
            normalized.action(),
            approval_token=approval_token,
        )
        return subprocess.run(
            [str(normalized.executable), *normalized.arguments],
            cwd=normalized.working_directory,
            env=environment,
            shell=False,
            check=False,
            capture_output=True,
            timeout=normalized.timeout_seconds,
        )

    def prepare(self, spec: ProcessSpec) -> ProcessSpec:
        try:
            executable = spec.executable.expanduser().resolve(strict=True)
        except (OSError, RuntimeError) as exc:
            raise SecurityError("executable_unavailable") from exc
        if not executable.is_file() or executable not in self.allowed_executables:
            raise SecurityError("executable_not_allowlisted")
        working_directory = self.workspace.resolve(spec.working_directory, must_exist=True)
        if not working_directory.is_dir():
            raise SecurityError("working_directory_not_directory")
        if (
            not math.isfinite(spec.timeout_seconds)
            or spec.timeout_seconds <= 0
            or spec.timeout_seconds > self.maximum_timeout_seconds
        ):
            raise SecurityError("process_timeout_out_of_range")
        if any(not isinstance(arg, str) or "\x00" in arg or len(arg) > 4096 for arg in spec.arguments):
            raise SecurityError("invalid_process_arguments")
        overrides = dict(spec.environment)
        self._child_environment(overrides)
        return ProcessSpec(
            executable=executable,
            arguments=tuple(spec.arguments),
            working_directory=working_directory,
            timeout_seconds=spec.timeout_seconds,
            resource=spec.resource,
            environment=tuple(sorted(overrides.items())),
        )

    @staticmethod
    def _child_environment(overrides: Mapping[str, str]) -> dict[str, str]:
        safe_names = {"SYSTEMROOT", "WINDIR", "TEMP", "TMP", "PATH", "PATHEXT"}
        environment = {
            name: value
            for name, value in os.environ.items()
            if name.upper() in safe_names
        }
        for name, value in overrides.items():
            if not isinstance(name, str) or not isinstance(value, str):
                raise SecurityError("invalid_environment")
            normalized_name = name.upper()
            if not name or "=" in name or "\x00" in name or "\x00" in value:
                raise SecurityError("invalid_environment")
            if any(marker in normalized_name for marker in ("TOKEN", "SECRET", "PASSWORD", "API_KEY", "CREDENTIAL")):
                raise SecurityError("secret_environment_forbidden")
            environment[name] = value
        return environment


_SECRET_ASSIGNMENT = re.compile(
    r"(?i)(\b(?:authorization|api[_ -]?key|access[_ -]?token|refresh[_ -]?token|token|client[_ -]?secret|password|secret)\b\s*[:=]\s*)(?:(?:bearer|basic)\s+)?(\"[^\"]*\"|'[^']*'|[^\s,;]+)"
)
_AUTH_HEADER = re.compile(r"(?i)(\bauthorization\s*:\s*)(?:bearer|basic)\s+[^\s,;]+")
_KNOWN_TOKEN = re.compile(
    r"(?i)\b(?:sk-[A-Za-z0-9_-]{8,}|gh[pousr]_[A-Za-z0-9_]{8,}|github_pat_[A-Za-z0-9_]{8,}|gho_[A-Za-z0-9_]{8,}|xox[baprs]-[A-Za-z0-9-]{8,}|AIza[A-Za-z0-9_-]{20,})\b"
)
_SENSITIVE_KEY = re.compile(r"(?i)(token|secret|password|credential|api[_-]?key|private[_-]?key|authorization)")


def redact_secrets(value: str) -> str:
    redacted = _AUTH_HEADER.sub(r"\1[REDACTED]", value)
    redacted = _SECRET_ASSIGNMENT.sub(r"\1[REDACTED]", redacted)
    return _KNOWN_TOKEN.sub("[REDACTED]", redacted)


def redact_mapping(value):
    if isinstance(value, Mapping):
        return {
            str(key): "[REDACTED]" if (
                _SENSITIVE_KEY.search(str(key))
                and not (
                    str(key).casefold() in {
                        "input_tokens", "output_tokens", "total_tokens",
                        "cached_input_tokens", "reasoning_output_tokens",
                    }
                    and isinstance(item, int) and not isinstance(item, bool) and item >= 0
                )
            ) else redact_mapping(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [redact_mapping(item) for item in value]
    if isinstance(value, tuple):
        return tuple(redact_mapping(item) for item in value)
    if isinstance(value, str):
        return redact_secrets(value)
    return value


class LocalRequestBoundaryMiddleware:
    """Reject non-loopback peers and browser origins outside the explicit allowlist."""

    def __init__(self, app, *, allowed_origins: Iterable[str]) -> None:
        self.app = app
        self.allowed_origins = frozenset(allowed_origins)

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        client = scope.get("client")
        try:
            peer = ipaddress.ip_address(client[0]) if client else None
        except ValueError:
            peer = None
        if peer is None or not peer.is_loopback:
            await PlainTextResponse("Loopback clients only", status_code=403)(scope, receive, send)
            return

        headers = scope.get("headers", [])
        origins = [value.decode("latin-1") for name, value in headers if name.lower() == b"origin"]
        if len(origins) > 1 or (origins and origins[0] not in self.allowed_origins):
            await PlainTextResponse("Origin not allowed", status_code=403)(scope, receive, send)
            return

        host_values = [value.decode("latin-1") for name, value in headers if name.lower() == b"host"]
        if len(host_values) != 1 or not self._is_loopback_host(host_values[0]):
            await PlainTextResponse("Loopback host required", status_code=403)(scope, receive, send)
            return

        await self.app(scope, receive, send)

    @staticmethod
    def _is_loopback_host(value: str) -> bool:
        try:
            parsed = urlsplit(f"//{value}")
            if (
                parsed.username is not None
                or parsed.password is not None
                or parsed.path
                or parsed.query
                or parsed.fragment
            ):
                return False
            parsed.port  # Validate numeric range and syntax.
            hostname = parsed.hostname
            if hostname == "localhost":
                return True
            return hostname is not None and ipaddress.ip_address(hostname).is_loopback
        except ValueError:
            return False
