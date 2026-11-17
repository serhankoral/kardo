from __future__ import annotations

import ctypes
import os
import time
from ctypes import wintypes
from typing import Iterable, Mapping


class _FileTime(ctypes.Structure):
    _fields_ = [("low", wintypes.DWORD), ("high", wintypes.DWORD)]


class _ProcessEntry32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("th32DefaultHeapID", ctypes.c_size_t),
        ("th32ModuleID", wintypes.DWORD),
        ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD),
        ("pcPriClassBase", wintypes.LONG),
        ("dwFlags", wintypes.DWORD),
        ("szExeFile", wintypes.WCHAR * 260),
    ]


def _kernel32():
    if os.name != "nt":
        return None
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    kernel.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    kernel.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_ProcessEntry32W)]
    kernel.Process32FirstW.restype = wintypes.BOOL
    kernel.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_ProcessEntry32W)]
    kernel.Process32NextW.restype = wintypes.BOOL
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.GetProcessTimes.argtypes = [
        wintypes.HANDLE, ctypes.POINTER(_FileTime), ctypes.POINTER(_FileTime),
        ctypes.POINTER(_FileTime), ctypes.POINTER(_FileTime),
    ]
    kernel.GetProcessTimes.restype = wintypes.BOOL
    kernel.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
    kernel.TerminateProcess.restype = wintypes.BOOL
    kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel.WaitForSingleObject.restype = wintypes.DWORD
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.CloseHandle.restype = wintypes.BOOL
    return kernel


def _creation_time(kernel, pid: int) -> int | None:
    process = kernel.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not process:
        return None
    try:
        created, exited, kernel_time, user_time = _FileTime(), _FileTime(), _FileTime(), _FileTime()
        if not kernel.GetProcessTimes(
            process, ctypes.byref(created), ctypes.byref(exited),
            ctypes.byref(kernel_time), ctypes.byref(user_time),
        ):
            return None
        return (int(created.high) << 32) | int(created.low)
    finally:
        kernel.CloseHandle(process)


def process_creation_time(pid: int) -> int | None:
    kernel = _kernel32()
    return _creation_time(kernel, pid) if kernel is not None else None


def process_tree_snapshot(root_pid: int, root_creation_time: int | None) -> dict[str, object]:
    """Return the visible descendant process identities for a Windows-owned root PID."""
    kernel = _kernel32()
    if kernel is None:
        return {"status": "unsupported", "descendants": []}
    if root_creation_time is None:
        return {"status": "unavailable", "reason": "root_creation_time_unknown", "descendants": []}
    snapshot = kernel.CreateToolhelp32Snapshot(0x00000002, 0)  # TH32CS_SNAPPROCESS
    invalid = ctypes.c_void_p(-1).value
    if snapshot == invalid:
        return {"status": "unavailable", "reason": "process_snapshot_failed", "descendants": []}
    try:
        entries: dict[int, dict[str, object]] = {}
        entry = _ProcessEntry32W()
        entry.dwSize = ctypes.sizeof(_ProcessEntry32W)
        more = bool(kernel.Process32FirstW(snapshot, ctypes.byref(entry)))
        while more:
            pid = int(entry.th32ProcessID)
            entries[pid] = {
                "pid": pid,
                "parent_pid": int(entry.th32ParentProcessID),
                "image": str(entry.szExeFile),
            }
            more = bool(kernel.Process32NextW(snapshot, ctypes.byref(entry)))
        root = entries.get(root_pid)
        if root is None:
            # Never attribute new descendants to a dead/reused root. Cleanup still
            # checks identities captured while the original root was alive.
            return {"status": "root_exited", "descendants": []}
        current_root_creation = _creation_time(kernel, root_pid)
        if current_root_creation is None:
            return {"status": "unavailable", "reason": "root_identity_unavailable", "descendants": []}
        if current_root_creation != root_creation_time:
            return {"status": "root_pid_reused", "descendants": []}
        parents = {pid: int(item["parent_pid"]) for pid, item in entries.items()}
        descendants: list[dict[str, object]] = []
        for pid, item in entries.items():
            parent = parents[pid]
            visited: set[int] = set()
            while parent != root_pid and parent in parents and parent not in visited:
                visited.add(parent)
                parent = parents[parent]
            if parent == root_pid and pid != root_pid:
                descendants.append(item)
        for item in descendants:
            item["creation_time"] = _creation_time(kernel, int(item["pid"]))
        return {"status": "captured", "descendants": descendants}
    finally:
        kernel.CloseHandle(snapshot)


def close_owned_descendants(
    root_pid: int,
    root_creation_time: int | None,
    initially_observed: Iterable[Mapping[str, object]],
    *,
    grace_seconds: float = 0.5,
    exit_wait_ms: int = 1500,
) -> dict[str, object]:
    """Wait for descendants to exit, then terminate only observed, identity-matched children."""
    kernel = _kernel32()
    if kernel is None:
        return {"status": "unsupported", "observed": [], "remaining": []}
    if root_creation_time is None:
        return {"status": "unknown", "reason": "root_creation_time_unknown",
                "observed": [], "remaining": []}
    owned: dict[tuple[int, int], dict[str, object]] = {}
    unknown_identity = False
    for item in initially_observed:
        pid, created = item.get("pid"), item.get("creation_time")
        if isinstance(pid, int) and isinstance(created, int):
            owned[(pid, created)] = dict(item)
        else:
            unknown_identity = True
    deadline = time.monotonic() + max(0.0, grace_seconds)
    while True:
        current = process_tree_snapshot(root_pid, root_creation_time)
        if current.get("status") == "captured":
            for item in current.get("descendants", []):
                pid, created = item.get("pid"), item.get("creation_time")
                if isinstance(pid, int) and isinstance(created, int):
                    owned[(pid, created)] = dict(item)
                else:
                    unknown_identity = True
        alive = _matching_alive(kernel, owned)
        if not alive or time.monotonic() >= deadline:
            break
        time.sleep(0.05)

    terminated: list[int] = []
    denied: list[int] = []
    errors: list[dict[str, int | str]] = []
    for identity, item in list(owned.items())[::-1]:
        pid, expected_created = identity
        process = kernel.OpenProcess(0x1000 | 0x0001 | 0x00100000, False, pid)
        if not process:
            if _creation_time(kernel, pid) == expected_created:
                denied.append(pid)
                errors.append({"pid": pid, "stage": "open", "winerror": ctypes.get_last_error()})
            continue
        try:
            created, exited, kernel_time, user_time = _FileTime(), _FileTime(), _FileTime(), _FileTime()
            if not kernel.GetProcessTimes(
                process, ctypes.byref(created), ctypes.byref(exited),
                ctypes.byref(kernel_time), ctypes.byref(user_time),
            ):
                unknown_identity = True
                errors.append({"pid": pid, "stage": "identity", "winerror": ctypes.get_last_error()})
                continue
            actual_created = (int(created.high) << 32) | int(created.low)
            if actual_created != expected_created:
                continue
            terminated_ok = bool(kernel.TerminateProcess(process, 1))
            if not terminated_ok:
                result = int(kernel.WaitForSingleObject(process, 0))
                if result == 0:
                    continue
                denied.append(pid)
                errors.append({"pid": pid, "stage": "terminate", "winerror": ctypes.get_last_error()})
                continue
            result = int(kernel.WaitForSingleObject(process, exit_wait_ms))
            if result == 0:
                terminated.append(pid)
            else:
                denied.append(pid)
                errors.append({"pid": pid, "stage": "wait", "winerror": result})
        finally:
            kernel.CloseHandle(process)
    remaining = _matching_alive(kernel, owned)
    status = "closed" if not remaining and not denied and not unknown_identity else "unknown"
    return {
        "status": status,
        "observed": [owned[key] for key in sorted(owned)],
        "terminated_pids": terminated,
        "denied_pids": denied,
        "errors": errors,
        "remaining": remaining,
    }


def _matching_alive(kernel, identities: Mapping[tuple[int, int], Mapping[str, object]]) -> list[int]:
    alive: list[int] = []
    for pid, expected_created in identities:
        process = kernel.OpenProcess(0x1000 | 0x00100000, False, pid)
        if not process:
            if _creation_time(kernel, pid) == expected_created:
                alive.append(pid)
            continue
        try:
            created, exited, kernel_time, user_time = _FileTime(), _FileTime(), _FileTime(), _FileTime()
            if not kernel.GetProcessTimes(
                process, ctypes.byref(created), ctypes.byref(exited),
                ctypes.byref(kernel_time), ctypes.byref(user_time),
            ):
                alive.append(pid)
                continue
            actual_created = (int(created.high) << 32) | int(created.low)
            if actual_created == expected_created and kernel.WaitForSingleObject(process, 0) == 258:
                alive.append(pid)
        finally:
            kernel.CloseHandle(process)
    return alive
