from __future__ import annotations

import ctypes
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


class CredentialError(RuntimeError):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class Protector(Protocol):
    def protect(self, plaintext: bytes) -> bytes: ...
    def unprotect(self, ciphertext: bytes) -> bytes: ...


class WindowsDpapiProtector:
    """User-scoped Windows DPAPI; the blob cannot be decrypted by another account."""

    _UI_FORBIDDEN = 0x1

    def __init__(self, purpose: str = "omniroute") -> None:
        if not purpose or not purpose.isascii() or not purpose.replace("-", "").isalnum():
            raise CredentialError("credential_purpose_invalid")
        self._entropy = f"Kardo/{purpose}/credential/v1".encode("ascii")

    class _Blob(ctypes.Structure):
        _fields_ = [("size", ctypes.c_ulong), ("data", ctypes.POINTER(ctypes.c_ubyte))]

    def _transform(self, payload: bytes, *, decrypt: bool) -> bytes:
        if os.name != "nt":
            raise CredentialError("dpapi_windows_only")
        if not payload:
            raise CredentialError("credential_empty")
        crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        input_buffer = ctypes.create_string_buffer(payload, len(payload))
        entropy_buffer = ctypes.create_string_buffer(self._entropy, len(self._entropy))
        input_blob = self._Blob(len(payload), ctypes.cast(input_buffer, ctypes.POINTER(ctypes.c_ubyte)))
        entropy_blob = self._Blob(len(self._entropy), ctypes.cast(entropy_buffer, ctypes.POINTER(ctypes.c_ubyte)))
        output_blob = self._Blob()
        if decrypt:
            call = crypt32.CryptUnprotectData
            call.argtypes = [
                ctypes.POINTER(self._Blob), ctypes.c_void_p, ctypes.POINTER(self._Blob),
                ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(self._Blob),
            ]
            call.restype = ctypes.c_int
            succeeded = call(
                ctypes.byref(input_blob), None, ctypes.byref(entropy_blob), None, None,
                self._UI_FORBIDDEN, ctypes.byref(output_blob),
            )
        else:
            call = crypt32.CryptProtectData
            call.argtypes = [
                ctypes.POINTER(self._Blob), ctypes.c_wchar_p, ctypes.POINTER(self._Blob),
                ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(self._Blob),
            ]
            call.restype = ctypes.c_int
            succeeded = call(
                ctypes.byref(input_blob), "Kardo OmniRoute credential", ctypes.byref(entropy_blob),
                None, None, self._UI_FORBIDDEN, ctypes.byref(output_blob),
            )
        try:
            if not succeeded:
                raise CredentialError("credential_protection_failed")
            return ctypes.string_at(output_blob.data, output_blob.size)
        finally:
            if output_blob.data:
                kernel32.LocalFree.argtypes = [ctypes.c_void_p]
                kernel32.LocalFree.restype = ctypes.c_void_p
                kernel32.LocalFree(output_blob.data)

    def protect(self, plaintext: bytes) -> bytes:
        return self._transform(plaintext, decrypt=False)

    def unprotect(self, ciphertext: bytes) -> bytes:
        return self._transform(ciphertext, decrypt=True)


@dataclass(frozen=True)
class CredentialStore:
    path: Path
    protector: Protector
    _MAGIC = b"KARDO-OR-1\x00"
    _MAX_CREDENTIAL_LENGTH = 16_384

    def save(self, credential: str) -> None:
        if (
            not isinstance(credential, str)
            or not credential
            or len(credential) > self._MAX_CREDENTIAL_LENGTH
            or any(not char.isprintable() or char.isspace() for char in credential)
        ):
            raise CredentialError("invalid_credential")
        encrypted = self.protector.protect(credential.encode("utf-8"))
        if not encrypted or len(encrypted) > self._MAX_CREDENTIAL_LENGTH * 4:
            raise CredentialError("credential_protection_failed")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb", dir=self.path.parent, prefix=".omniroute-", suffix=".tmp", delete=False
            ) as temporary:
                temporary_path = Path(temporary.name)
                temporary.write(self._MAGIC + encrypted)
                temporary.flush()
                os.fsync(temporary.fileno())
            os.replace(temporary_path, self.path)
        except OSError:
            raise CredentialError("credential_storage_failed") from None
        finally:
            if temporary_path is not None:
                try:
                    temporary_path.unlink(missing_ok=True)
                except OSError:
                    pass

    def load(self) -> str:
        try:
            raw = self.path.read_bytes()
        except FileNotFoundError:
            raise CredentialError("omniroute_credential_not_configured") from None
        except OSError:
            raise CredentialError("credential_storage_failed") from None
        if not raw.startswith(self._MAGIC) or len(raw) > self._MAX_CREDENTIAL_LENGTH * 4:
            raise CredentialError("credential_storage_invalid")
        try:
            value = self.protector.unprotect(raw[len(self._MAGIC):]).decode("utf-8")
        except (CredentialError, UnicodeDecodeError):
            raise CredentialError("credential_decryption_failed") from None
        if (
            not value
            or len(value) > self._MAX_CREDENTIAL_LENGTH
            or any(not char.isprintable() or char.isspace() for char in value)
        ):
            raise CredentialError("credential_decryption_failed")
        return value

    def delete(self) -> None:
        try:
            self.path.unlink(missing_ok=True)
        except OSError:
            raise CredentialError("credential_storage_failed") from None

    def configured(self) -> bool:
        try:
            return self.path.is_file() and self.path.stat().st_size > len(self._MAGIC)
        except OSError:
            return False


def for_windows(path: Path, *, purpose: str = "omniroute") -> CredentialStore:
    return CredentialStore(path, WindowsDpapiProtector(purpose))
