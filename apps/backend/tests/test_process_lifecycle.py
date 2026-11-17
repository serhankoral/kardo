from __future__ import annotations

import os
import subprocess
import unittest
from pathlib import Path

from kardo_backend.process_lifecycle import close_owned_descendants, process_creation_time, process_tree_snapshot


@unittest.skipUnless(os.name == "nt", "Windows process-tree identity is required")
class WindowsProcessTreeTests(unittest.TestCase):
    def test_owned_child_is_detected_and_closed_after_parent_exit(self) -> None:
        root_pid = os.getpid()
        root_creation = process_creation_time(root_pid)
        self.assertIsInstance(root_creation, int)
        timeout = Path(os.environ["SystemRoot"]) / "System32" / "timeout.exe"
        child = subprocess.Popen(
                [str(timeout), "/t", "60", "/nobreak"],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
        try:
            before = process_tree_snapshot(root_pid, root_creation)
            self.assertEqual(before["status"], "captured")
            before_records = before["descendants"]
            self.assertIn(child.pid, {item["pid"] for item in before_records})

            cleanup = close_owned_descendants(
                root_pid,
                root_creation,
                before_records,
                grace_seconds=0.1,
            )

            self.assertEqual(cleanup["status"], "closed", cleanup)
            self.assertNotIn(child.pid, cleanup["remaining"])
            after = process_tree_snapshot(root_pid, root_creation)
            self.assertEqual(after["status"], "captured")
            self.assertNotIn(child.pid, {item["pid"] for item in after["descendants"]})
        finally:
            if child.poll() is None:
                child.terminate()
                child.wait(timeout=5)
            if child.stdout is not None:
                child.stdout.close()


if __name__ == "__main__":
    unittest.main()
