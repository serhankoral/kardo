from __future__ import annotations

import hmac
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Response, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .config import Settings
from .database import migrate
from .doctor import collect_diagnostics
from .security import ActorKind, AuthorizationService, LocalRequestBoundaryMiddleware, Principal, SecurityError
from .tasks import TaskError, TaskService


class TaskCreateBody(BaseModel):
    model_config = {"extra": "forbid"}

    resource: str = Field(min_length=1, max_length=512)
    title: str = Field(min_length=1, max_length=500)
    prompt: str = Field(min_length=1, max_length=500_000)
    dependencies: list[str] = Field(default_factory=list, max_length=100)


class SubtaskCreateBody(BaseModel):
    model_config = {"extra": "forbid"}

    title: str = Field(min_length=1, max_length=500)


def create_app(settings: Settings | None = None) -> FastAPI:
    configuration = settings or Settings.from_environment()

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        migrate(configuration.database_path)
        app.state.task_service = TaskService(
            configuration.database_path,
            AuthorizationService(configuration.database_path),
        )
        app.state.task_service.recover_expired()
        yield

    app = FastAPI(title="Kardo local backend", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(configuration.cors_origins),
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type"],
    )
    app.add_middleware(
        LocalRequestBoundaryMiddleware,
        allowed_origins=configuration.cors_origins,
    )
    app.state.settings = configuration

    async def require_local_auth(authorization: str | None = Header(default=None)) -> None:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
        candidate = authorization.removeprefix("Bearer ")
        if not hmac.compare_digest(candidate, configuration.api_token):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication failed")

    @app.get("/health/live")
    async def live() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/health", dependencies=[Depends(require_local_auth)])
    async def health() -> dict[str, object]:
        return {
            "status": "ok",
            "schema_version": migrate(configuration.database_path),
        }

    @app.get("/api/doctor", dependencies=[Depends(require_local_auth)])
    async def doctor() -> dict[str, object]:
        return collect_diagnostics(configuration.database_path)

    def task_principal(resource: str) -> Principal:
        return Principal(ActorKind.DESKTOP, frozenset({resource}))

    def tasks() -> TaskService:
        return app.state.task_service

    @app.post("/api/tasks", dependencies=[Depends(require_local_auth)])
    async def create_task(
        body: TaskCreateBody,
        response: Response,
        idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ) -> dict[str, object]:
        if idempotency_key is None:
            raise HTTPException(status_code=422, detail="Idempotency-Key is required")
        try:
            record, created = tasks().create(
                task_principal(body.resource),
                resource=body.resource,
                idempotency_key=idempotency_key,
                request={"title": body.title, "prompt": body.prompt},
                dependencies=tuple(body.dependencies),
            )
        except TaskError as error:
            raise HTTPException(status_code=error.status_code, detail=error.code) from error
        except SecurityError as error:
            raise HTTPException(status_code=403, detail=error.reason_code) from error
        response.status_code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
        return {"created": created, "task": record}

    @app.get("/api/tasks", dependencies=[Depends(require_local_auth)])
    async def list_tasks(
        resource: str = Query(min_length=1, max_length=512),
        limit: int = Query(default=100, ge=1, le=200),
    ) -> dict[str, object]:
        try:
            return {"tasks": tasks().list(task_principal(resource), resource, limit=limit)}
        except TaskError as error:
            raise HTTPException(status_code=error.status_code, detail=error.code) from error
        except SecurityError as error:
            raise HTTPException(status_code=403, detail=error.reason_code) from error

    @app.get("/api/tasks/{task_id}", dependencies=[Depends(require_local_auth)])
    async def get_task(task_id: str) -> dict[str, object]:
        try:
            record = tasks().get(task_principal(tasks().resource_for(task_id)), task_id)
        except TaskError as error:
            raise HTTPException(status_code=error.status_code, detail=error.code) from error
        except SecurityError as error:
            raise HTTPException(status_code=403, detail=error.reason_code) from error
        return record

    @app.post("/api/tasks/{task_id}/resume", dependencies=[Depends(require_local_auth)])
    async def resume_task(task_id: str) -> dict[str, object]:
        try:
            return tasks().resume(task_principal(tasks().resource_for(task_id)), task_id)
        except TaskError as error:
            raise HTTPException(status_code=error.status_code, detail=error.code) from error
        except SecurityError as error:
            raise HTTPException(status_code=403, detail=error.reason_code) from error

    @app.post("/api/tasks/{task_id}/cancel", dependencies=[Depends(require_local_auth)])
    async def cancel_task(task_id: str) -> dict[str, object]:
        try:
            return tasks().cancel(task_principal(tasks().resource_for(task_id)), task_id)
        except TaskError as error:
            raise HTTPException(status_code=error.status_code, detail=error.code) from error
        except SecurityError as error:
            raise HTTPException(status_code=403, detail=error.reason_code) from error

    @app.post("/api/tasks/{task_id}/subtasks", dependencies=[Depends(require_local_auth)])
    async def create_subtask(task_id: str, body: SubtaskCreateBody) -> dict[str, object]:
        try:
            return tasks().add_subtask(task_principal(tasks().resource_for(task_id)), task_id, body.title)
        except TaskError as error:
            raise HTTPException(status_code=error.status_code, detail=error.code) from error
        except SecurityError as error:
            raise HTTPException(status_code=403, detail=error.reason_code) from error

    return app
