from __future__ import annotations

import asyncio
import tempfile
import unittest
from pathlib import Path

import httpx

from kardo_backend.app import create_app
from kardo_backend.config import Settings
from kardo_backend.database import connect
from kardo_backend.security import (
    ActionRequest,
    ActorKind,
    AuthorizationService,
    Capability,
    Principal,
)


class Sprint16IntegrationTests(unittest.TestCase):
    def test_task_approval_completion_and_scoped_memory_share_app_database(self) -> None:
        asyncio.run(self._exercise())

    async def _exercise(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            database = Path(temporary) / "integration.sqlite3"
            token = "sprint16-integration-test-token"
            app = create_app(Settings(database, token))
            async with app.router.lifespan_context(app):
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app),
                    base_url="http://127.0.0.1:49174",
                    headers={"Authorization": f"Bearer {token}"},
                ) as client:
                    created = await client.post(
                        "/api/tasks",
                        headers={"Idempotency-Key": "s16-e2e-task"},
                        json={
                            "resource": "project:sprint16",
                            "title": "Integration fixture",
                            "prompt": "Complete a fixture task",
                        },
                    )
                    self.assertEqual(created.status_code, 201)
                    task = created.json()["task"]
                    task_id = task["task_id"]

                    memory = await client.post(
                        "/api/memory",
                        json={
                            "scope_type": "project",
                            "scope_id": "sprint16",
                            "content": "Integration acceptance uses a temporary SQLite database.",
                            "provenance": "user-confirmed",
                            "consent": True,
                        },
                    )
                    self.assertEqual(memory.status_code, 200)
                    search = await client.post(
                        "/api/memory/search",
                        json={"query": "temporary SQLite acceptance", "scope_type": "project", "scope_id": "sprint16"},
                    )
                    self.assertEqual(search.status_code, 200)
                    self.assertEqual(search.json()["source"], "sqlite")
                    self.assertEqual(len(search.json()["items"]), 1)

                    with connect(database) as connection:
                        request_digest = connection.execute(
                            "SELECT request_digest FROM tasks WHERE task_id = ?", (task_id,)
                        ).fetchone()["request_digest"]
                    resource = "project:sprint16"
                    user = Principal(ActorKind.USER, frozenset({resource}))
                    backend = Principal(ActorKind.BACKEND, frozenset({resource}))
                    authorization = AuthorizationService(database)
                    approval = authorization.issue_approval(
                        user,
                        ActionRequest(
                            Capability.EXECUTE,
                            "task.execute",
                            resource,
                            target=task_id,
                            arguments=(request_digest,),
                        ),
                    )
                    claimed = app.state.task_service.claim(
                        task_id,
                        principal=backend,
                        approval_token=approval.token,
                        lease_seconds=30,
                    )
                    self.assertEqual(claimed["status"], "running")
                    app.state.task_service.finish(
                        task_id,
                        lease_token=claimed["lease_token"],
                        status="completed",
                        result={"fixture": "complete"},
                    )

                    detail = await client.get(f"/api/tasks/{task_id}")
                    self.assertEqual(detail.status_code, 200)
                    self.assertEqual(detail.json()["status"], "completed")
                    self.assertEqual(
                        [event["event_type"] for event in detail.json()["events"]],
                        ["task_created", "task_claimed", "task_finished"],
                    )
                    remote_without_consent = await client.post(
                        "/api/memory/mem0/search",
                        json={
                            "query": "temporary SQLite",
                            "scope_type": "project",
                            "scope_id": "sprint16",
                            "consent_to_remote": False,
                        },
                    )
                    self.assertEqual(remote_without_consent.status_code, 422)
