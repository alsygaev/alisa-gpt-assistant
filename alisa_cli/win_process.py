"""Own only descendants of a new, dedicated Chromium instance on Windows."""
import ctypes
from ctypes import wintypes as w
import os
import subprocess
import time


def profile_free(profile):
    if os.name != "nt":
        return
    # Chromium's Windows ProcessSingleton advertises the exact user data path
    # through a message-only window. Never activate or terminate an existing one.
    find = ctypes.WinDLL("user32", use_last_error=True).FindWindowExW
    find.argtypes = [w.HWND, w.HWND, w.LPCWSTR, w.LPCWSTR]
    find.restype = w.HWND
    if find(-3, None, "Chrome_MessageWindow", str(profile.resolve())):
        raise RuntimeError("Отдельный профиль уже занят. Закройте его окно и повторите вход.")


class BrowserJob:
    """Assign the suspended launcher before it can hand off to another PID."""
    def __init__(self, argv, windows):
        import _winapi
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        self.windows = windows
        self.job = None
        self.kernel = kernel
        kernel.CreateJobObjectW.restype = w.HANDLE
        kernel.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
        kernel.QueryInformationJobObject.argtypes = [w.HANDLE, w.INT, w.LPVOID, w.DWORD, w.LPVOID]
        kernel.SetInformationJobObject.argtypes = [w.HANDLE, w.INT, w.LPVOID, w.DWORD]
        kernel.ResumeThread.argtypes = [w.HANDLE]
        kernel.TerminateJobObject.argtypes = [w.HANDLE, w.UINT]
        kernel.CloseHandle.argtypes = [w.HANDLE]
        self.job = kernel.CreateJobObjectW(None, None)
        if not self.job:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            # JOBOBJECT_EXTENDED_LIMIT_INFORMATION, Win64. Kill on last handle
            # close protects against abrupt termination of the Python host.
            limits = (w.DWORD * 36)()
            limits[4] = 0x2000
            if not kernel.SetInformationJobObject(self.job, 9, limits, ctypes.sizeof(limits)):
                raise ctypes.WinError(ctypes.get_last_error())
            proc, thread, self.initial, _ = _winapi.CreateProcess(
                argv[0], subprocess.list2cmdline(argv), None, None, False,
                0x00000004, None, None, subprocess.STARTUPINFO())
            try:
                if not kernel.AssignProcessToJobObject(self.job, proc) or kernel.ResumeThread(thread) == -1:
                    _winapi.TerminateProcess(proc, 1)
                    raise RuntimeError("Не удалось изолировать процесс браузера входа.")
            finally:
                _winapi.CloseHandle(thread)
                _winapi.CloseHandle(proc)
        except BaseException:
            self.terminate()
            raise

    def members(self):
        if not self.job:
            return []
        class Members(ctypes.Structure):
            _fields_ = [("total", w.DWORD), ("count", w.DWORD), ("ids", ctypes.c_size_t * 512)]
        info = Members()
        if not self.kernel.QueryInformationJobObject(self.job, 3, ctypes.byref(info), ctypes.sizeof(info), None):
            raise ctypes.WinError(ctypes.get_last_error())
        return list(info.ids[:info.count])

    @property
    def pid(self):
        pids = self.members()
        if self.initial in pids and self.windows(self.initial):
            return self.initial
        return next((pid for pid in pids if self.windows(pid)), pids[0] if pids else None)

    def poll(self):
        return None if self.members() else 0

    def wait(self, timeout):
        until = time.monotonic() + timeout
        while self.poll() is None:
            if time.monotonic() >= until:
                raise subprocess.TimeoutExpired("Chromium", timeout)
            time.sleep(.1)
        return 0

    def terminate(self):
        if self.job:
            try:
                self.kernel.TerminateJobObject(self.job, 1)
            finally:
                self.kernel.CloseHandle(self.job)
                self.job = None
