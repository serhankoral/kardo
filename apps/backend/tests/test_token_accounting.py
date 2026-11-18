from __future__ import annotations

import concurrent.futures
import json
import tempfile
import threading
import unittest
from pathlib import Path

from kardo_backend.database import connect, migrate
from kardo_backend.token_accounting import AccountingError, TokenAccountingService, context_fingerprint


class TokenAccountingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.database = Path(self.temporary.name) / "tokens.sqlite3"
        self.assertEqual(migrate(self.database), 14)
        self.now = [1_800_000_000]
        self.service = TokenAccountingService(self.database, clock=lambda: self.now[0])

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_task_agent_and_model_boundaries_include_pending_reservations(self) -> None:
        self.service.set_budget("task", "task-a", total_tokens=20)
        self.service.set_budget("agent", "agent-a", output_tokens=11)
        self.service.set_budget("model", "provider/model-a", input_tokens=10)

        accepted = self.service.reserve(
            "op-1", task_id="task-a", agent_id="agent-a", model_id="provider/model-a",
            input_tokens=10, output_tokens=10,
        )
        self.assertTrue(accepted.allowed)
        over_task = self.service.reserve(
            "op-2", task_id="task-a", agent_id="agent-a", model_id="provider/model-a",
            input_tokens=0, output_tokens=1,
        )
        self.assertFalse(over_task.allowed)
        self.assertEqual(over_task.code, "total_budget_exceeded")
        self.service.clear_budget("task", "task-a")
        self.assertTrue(self.service.cancel_reservation("op-1"))
        self.assertFalse(self.service.cancel_reservation("op-1"))

        allowed_at_boundary = self.service.reserve(
            "op-3", task_id="task-a", agent_id="agent-a", model_id="provider/model-a",
            input_tokens=10, output_tokens=10,
        )
        self.assertTrue(allowed_at_boundary.allowed)
        denied_model = self.service.reserve(
            "op-4", task_id="task-a", agent_id="agent-a", model_id="provider/model-a",
            input_tokens=1, output_tokens=0,
        )
        self.assertEqual(denied_model.code, "input_budget_exceeded")
        with connect(self.database) as connection:
            event_types = [row[0] for row in connection.execute(
                "SELECT event_type FROM token_usage_events ORDER BY event_id"
            )]
            denial = connection.execute(
                "SELECT details_json FROM token_usage_events WHERE operation_id='op-2'"
            ).fetchone()
        self.assertIn("budget_denied", event_types)
        self.assertIn("reservation_cancelled", event_types)
        denial_details = json.loads(denial[0])
        self.assertEqual(denial_details["code"], "total_budget_exceeded")
        self.assertEqual(denial_details["scopes"][0]["scope_id"], "task-a")

    def test_concurrent_reservations_cannot_both_exceed_task_budget(self) -> None:
        self.service.set_budget("task", "task-a", total_tokens=10)
        barrier = threading.Barrier(2)

        def reserve(operation_id: str):
            barrier.wait(timeout=3)
            return self.service.reserve(
                operation_id, task_id="task-a", agent_id=None, model_id=None,
                input_tokens=6, output_tokens=0,
            )

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
            decisions = list(executor.map(reserve, ("op-a", "op-b")))
        self.assertEqual(sum(decision.allowed for decision in decisions), 1)
        self.assertEqual(sum(not decision.allowed for decision in decisions), 1)

    def test_estimate_is_never_reported_as_actual_and_can_be_reconciled(self) -> None:
        self.service.set_budget("task", "task-a", total_tokens=100)
        self.service.reserve(
            "op-1", task_id="task-a", agent_id=None, model_id="model-a",
            input_tokens=40, output_tokens=20,
        )
        self.service.record_usage(
            "op-1", input_tokens=30, output_tokens=12,
            provenance="estimated", provider_id="fixture-provider",
        )
        with connect(self.database) as connection:
            estimate = connection.execute(
                "SELECT input_tokens, output_tokens, provenance FROM token_usage WHERE operation_id='op-1'"
            ).fetchone()
        self.assertEqual(tuple(estimate), (30, 12, "estimated"))

        self.service.record_usage(
            "op-1", input_tokens=35, output_tokens=15,
            provenance="reported",
        )
        with connect(self.database) as connection:
            actual = connection.execute(
                "SELECT input_tokens, output_tokens, provenance FROM token_usage WHERE operation_id='op-1'"
            ).fetchone()
            events = [row[0] for row in connection.execute(
                "SELECT event_type FROM token_usage_events ORDER BY event_id"
            )]
        self.assertEqual(tuple(actual), (35, 15, "reported"))
        self.assertIn("estimate_replaced", events)
        self.assertEqual(
            self.service.usage_summary("task", "task-a"),
            {
                "reported_input_tokens": 35,
                "reported_output_tokens": 15,
                "reported_operations": 1,
                "estimated_input_tokens": 0,
                "estimated_output_tokens": 0,
                "estimated_operations": 0,
            },
        )
        with self.assertRaisesRegex(AccountingError, "usage_already_final"):
            self.service.record_usage(
                "op-1", task_id="task-a", input_tokens=35, output_tokens=15,
                provenance="reported",
            )

    def test_repeated_context_stores_only_fingerprint_not_source_text(self) -> None:
        self.assertEqual(context_fingerprint("Ａ\r\n", ["line\r\n"]),
                         context_fingerprint("A\n", ["line\n"]))
        first = self.service.observe_context("task-a", "private prompt", context=["secret context"])
        repeated = self.service.observe_context("task-a", "private prompt", context=["secret context"])
        changed = self.service.observe_context("task-a", "private prompt", context=["new evidence"])
        self.assertFalse(first.duplicate)
        self.assertTrue(repeated.duplicate)
        self.assertEqual(repeated.seen_count, 2)
        self.assertFalse(changed.duplicate)
        with connect(self.database) as connection:
            rows = connection.execute("SELECT fingerprint FROM context_fingerprints").fetchall()
            self.assertTrue(all(len(row[0]) == 64 for row in rows))
        stored = self.database.read_bytes()
        self.assertNotIn(b"private prompt", stored)
        self.assertNotIn(b"secret context", stored)

    def test_actual_usage_overrun_is_recorded_instead_of_hidden(self) -> None:
        self.service.set_budget("task", "task-a", total_tokens=5)
        self.service.reserve(
            "op-1", task_id="task-a", agent_id=None, model_id="model-a",
            input_tokens=2, output_tokens=3,
        )
        self.service.record_usage(
            "op-1", task_id="task-a", input_tokens=4, output_tokens=3,
            provenance="reported",
        )
        with connect(self.database) as connection:
            events = [row[0] for row in connection.execute(
                "SELECT event_type FROM token_usage_events ORDER BY event_id"
            )]
        self.assertIn("budget_overrun", events)

    def test_invalid_counts_and_empty_budget_are_rejected(self) -> None:
        with self.assertRaisesRegex(AccountingError, "invalid_token_count"):
            self.service.set_budget("task", "task-a", total_tokens=True)
        with self.assertRaisesRegex(AccountingError, "empty_budget"):
            self.service.set_budget("task", "task-a")
        with self.assertRaisesRegex(AccountingError, "invalid_token_count"):
            self.service.reserve(
                "op-1", task_id="task-a", agent_id=None, model_id=None,
                input_tokens=-1, output_tokens=0,
            )

    def test_budget_can_be_removed_for_rollback_and_is_audited(self) -> None:
        self.service.set_budget("task", "task-a", total_tokens=0)
        self.assertTrue(self.service.clear_budget("task", "task-a"))
        self.assertFalse(self.service.clear_budget("task", "task-a"))
        decision = self.service.reserve(
            "op-1", task_id="task-a", agent_id=None, model_id=None,
            input_tokens=1, output_tokens=0,
        )
        self.assertTrue(decision.allowed)
        with connect(self.database) as connection:
            events = [row[0] for row in connection.execute(
                "SELECT event_type FROM token_usage_events ORDER BY event_id"
            )]
        self.assertIn("budget_updated", events)
        self.assertIn("budget_removed", events)

    def test_upgrade_from_schema_five_preserves_existing_settings(self) -> None:
        database = Path(self.temporary.name) / "schema-five.sqlite3"
        self.assertEqual(migrate(database, target_version=5), 5)
        with connect(database) as connection:
            connection.execute(
                "INSERT INTO app_settings(key, value) VALUES ('theme', 'dark')"
            )
            connection.commit()
        self.assertEqual(migrate(database), 14)
        with connect(database) as connection:
            self.assertEqual(
                connection.execute("SELECT value FROM app_settings WHERE key='theme'").fetchone()[0],
                "dark",
            )
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 14)


if __name__ == "__main__":
    unittest.main()
