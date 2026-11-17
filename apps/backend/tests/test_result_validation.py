from __future__ import annotations

import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from kardo_backend.result_validation import validate_expected_artifact


class ExpectedArtifactValidationTests(unittest.TestCase):
    def test_matching_bytes_are_verified_and_hash_mismatch_fails(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            content = b"verified task artifact\n"
            (root / "result.txt").write_bytes(content)
            expected = hashlib.sha256(content).hexdigest()
            evidence = validate_expected_artifact({"path": "result.txt", "sha256": expected}, root)
            self.assertEqual(evidence["status"], "passed")
            self.assertEqual(evidence["bytes"], len(content))
            self.assertEqual(evidence["actual_sha256"], expected)
            mismatch = validate_expected_artifact({"path": "result.txt", "sha256": "0" * 64}, root)
            self.assertEqual(mismatch["status"], "failed")

    def test_rejects_escape_and_symlink_paths(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with self.assertRaisesRegex(ValueError, "path_invalid"):
                validate_expected_artifact({"path": "../outside", "sha256": "0" * 64}, root)
            with patch.object(Path, "is_symlink", return_value=True):
                with self.assertRaisesRegex(ValueError, "symlink_rejected"):
                    validate_expected_artifact({"path": "linked.txt", "sha256": "0" * 64}, root)


if __name__ == "__main__":
    unittest.main()
