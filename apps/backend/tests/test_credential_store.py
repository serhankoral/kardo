from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from kardo_backend.credential_store import (
    CredentialError,
    CredentialStore,
    WindowsDpapiProtector,
)


class _TestProtector:
    def protect(self, plaintext: bytes) -> bytes:
        return bytes(byte ^ 0x5A for byte in plaintext)

    def unprotect(self, ciphertext: bytes) -> bytes:
        return bytes(byte ^ 0x5A for byte in ciphertext)


class CredentialStoreTests(unittest.TestCase):
    def test_encrypted_atomic_roundtrip_and_delete(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nested" / "credential.bin"
            store = CredentialStore(path, _TestProtector())
            store.save("synthetic-test-credential")
            self.assertTrue(store.configured())
            self.assertEqual(store.load(), "synthetic-test-credential")
            self.assertNotIn(b"synthetic-test-credential", path.read_bytes())
            self.assertEqual(list(path.parent.glob("*.tmp")), [])
            store.delete()
            self.assertFalse(store.configured())
            with self.assertRaises(CredentialError) as missing:
                store.load()
            self.assertEqual(missing.exception.code, "omniroute_credential_not_configured")

    def test_invalid_values_and_corrupt_blob_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "credential.bin"
            store = CredentialStore(path, _TestProtector())
            for invalid in ("", "contains space", "line\nbreak", "x" * 16_385):
                with self.subTest(invalid=invalid[:20]), self.assertRaises(CredentialError):
                    store.save(invalid)
            path.write_bytes(b"not-a-kardo-credential")
            with self.assertRaises(CredentialError) as invalid_blob:
                store.load()
            self.assertEqual(invalid_blob.exception.code, "credential_storage_invalid")

    @unittest.skipUnless(os.name == "nt", "Windows DPAPI is only available on Windows")
    def test_current_user_dpapi_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = CredentialStore(Path(directory) / "credential.bin", WindowsDpapiProtector())
            store.save("synthetic-dpapi-test-value")
            self.assertEqual(store.load(), "synthetic-dpapi-test-value")
            self.assertNotIn(b"synthetic-dpapi-test-value", store.path.read_bytes())

    @unittest.skipUnless(os.name == "nt", "Windows DPAPI is only available on Windows")
    def test_dpapi_purposes_are_separated(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "management.bin"
            management = CredentialStore(path, WindowsDpapiProtector("omniroute-management"))
            inference = CredentialStore(path, WindowsDpapiProtector("omniroute"))
            management.save("synthetic-management-value")
            with self.assertRaises(CredentialError):
                inference.load()


if __name__ == "__main__":
    unittest.main()
