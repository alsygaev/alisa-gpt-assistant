"""Per-user Windows install boundary. Also copied into the isolated launcher."""
import ctypes
from ctypes import wintypes as w
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tempfile
import time

UAC = "Закройте окно администратора и запустите START-WINDOWS.cmd из обычной консоли своего профиля."
REPAIR = "Для диагностики и ремонта запустите START-WINDOWS.cmd --repair-acl из распакованного пакета."


def safe_path(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    if (stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400
            or (stat.S_ISREG(info.st_mode) and info.st_nlink > 1)):
        raise RuntimeError(f"Недопустимая ссылка в папке установки {path}")
    return True


def system_folder():
    path = ctypes.create_unicode_buffer(32768)
    shell = ctypes.WinDLL("shell32", use_last_error=True)
    if shell.SHGetFolderPathW(None, 28, None, 0, path) or not path.value:
        raise RuntimeError("Не удалось определить LocalAppData для текущего пользователя.")
    return Path(path.value)


def verify_context(local, expected, elevated):
    if elevated:
        raise RuntimeError(UAC)
    if not local.is_absolute() or local != expected or str(local).startswith("\\\\"):
        raise RuntimeError("LOCALAPPDATA не соответствует текущему профилю. " + UAC)
    for path in [*reversed(local.parents), local, local / "AlisaVoice"]:
        safe_path(path)
    return local / "AlisaVoice"


def profile_base():
    local = Path(os.environ.get("LOCALAPPDATA", ""))
    if os.name != "nt":
        return local / "AlisaVoice"
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    adv = ctypes.WinDLL("advapi32", use_last_error=True)
    kernel.GetCurrentProcess.restype = w.HANDLE
    token, size, elevated = w.HANDLE(), w.DWORD(), w.DWORD()
    if not adv.OpenProcessToken(w.HANDLE(kernel.GetCurrentProcess()), 8, ctypes.byref(token)):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        if not adv.GetTokenInformation(token, 20, ctypes.byref(elevated), 4, ctypes.byref(size)):
            raise ctypes.WinError(ctypes.get_last_error())
        return verify_context(local, system_folder(), elevated.value)
    finally:
        kernel.CloseHandle(token)


class Security:
    def __init__(self):
        self.kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        self.adv = ctypes.WinDLL("advapi32", use_last_error=True)
        self.kernel.LocalFree.argtypes = [ctypes.c_void_p]
        self.kernel.GetCurrentProcess.restype = w.HANDLE
        token, size = w.HANDLE(), w.DWORD()
        if not self.adv.OpenProcessToken(w.HANDLE(self.kernel.GetCurrentProcess()), 8, ctypes.byref(token)):
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            self.adv.GetTokenInformation(token, 1, None, 0, ctypes.byref(size))
            data = ctypes.create_string_buffer(size.value)
            if not self.adv.GetTokenInformation(token, 1, data, size, ctypes.byref(size)):
                raise ctypes.WinError(ctypes.get_last_error())
            sid = ctypes.c_void_p.from_buffer(data)
            text = w.LPWSTR()
            if not self.adv.ConvertSidToStringSidW(sid, ctypes.byref(text)):
                raise ctypes.WinError(ctypes.get_last_error())
            try:
                self.sid = text.value
            finally:
                self.kernel.LocalFree(text)
        finally:
            self.kernel.CloseHandle(token)
        if not re.fullmatch(r"S-1-\d+(?:-\d+)+", self.sid):
            raise RuntimeError("Не удалось проверить SID пользователя.")

    def read(self, path):
        # OWNER + DACL only. Leave audit policy, group and integrity labels alone.
        size = w.DWORD()
        self.adv.GetFileSecurityW(str(path), 5, None, 0, ctypes.byref(size))
        data = ctypes.create_string_buffer(size.value)
        if not size.value or not self.adv.GetFileSecurityW(str(path), 5, data, size, ctypes.byref(size)):
            raise RuntimeError(f"Не удаётся прочитать права {path}. Нужна проверка владельца NTFS. {REPAIR}")
        text = w.LPWSTR()
        if not self.adv.ConvertSecurityDescriptorToStringSecurityDescriptorW(data, 1, 5, ctypes.byref(text), None):
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            return text.value
        finally:
            self.kernel.LocalFree(text)

    def set_dacl(self, path, sddl):
        safe_path(path)
        descriptor = ctypes.c_void_p()
        if not self.adv.ConvertStringSecurityDescriptorToSecurityDescriptorW(sddl, 1, ctypes.byref(descriptor), None):
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            protected = "P" in sddl.split("D:", 1)[1].split("(")[0]
            flags = w.DWORD(4 | (0x80000000 if protected else 0x20000000))
            if not self.adv.SetFileSecurityW(str(path), flags, descriptor):
                raise RuntimeError(f"Не удалось изменить права {path}. Проверьте владельца NTFS.")
        finally:
            self.kernel.LocalFree(descriptor)


def private_acl(sddl, sid, directory):
    owner, _, dacl = sddl.partition("D:")
    if owner not in ("O:" + sid, "O:SY", "O:BA"):
        raise RuntimeError("Папка или файл принадлежит другому пользователю. Ремонт остановлен.")
    full = False
    for ace in re.findall(r"\(([^()]*)\)", dacl):
        fields = ace.split(";")
        if len(fields) != 6 or fields[0] != "A" or fields[5] not in ("SY", "BA", sid):
            return False
        if fields[5] == sid and fields[2] == "FA" and "IO" not in fields[1]:
            full |= not directory or ("CI" in fields[1] and "OI" in fields[1])
    return full


def inspect_tree(base, security):
    pending = []
    def visit(path, recurse):
        if not safe_path(path):
            return
        value = security.read(path)
        try:
            safe = private_acl(value, security.sid, path.is_dir())
        except RuntimeError as error:
            raise RuntimeError(f"{path} — {error}") from None
        if not safe:
            pending.append((path, value))
        if recurse and path.is_dir():
            for child in path.iterdir():
                visit(child, True)
    visit(base, False)
    for name in ("app", "state", "launchers", "alisa.cmd"):
        visit(base / name, True)
    return pending


def repair(base, security, pending, private, confirm=input):
    if not pending:
        return
    if not (base / "app/windows-package.json").is_file() or not (base / "alisa.cmd").is_file():
        raise RuntimeError("Не удалось подтвердить существующую установку. Права не изменены.")
    print(f"Проблемы ACL у {len(pending)} объектов. Первый путь — {pending[0][0]}")
    if confirm("Сохранить ACL и ограничить доступ текущим пользователем и SYSTEM? Введите ДА: ") != "ДА":
        raise RuntimeError("Ремонт отменён. Права не изменены.")
    backup = base.parent / ("AlisaVoice-ACL-" + str(time.time_ns()))
    private(backup)
    with (backup / "permissions.json").open("x", encoding="utf-8") as file:
        json.dump({str(p.relative_to(base)): acl for p, acl in pending}, file)
        file.flush()
        os.fsync(file.fileno())
    print("Копия ACL сохранена в", backup)
    changed = []
    try:
        for path, old in pending:
            if security.read(path) != old:
                raise RuntimeError(f"Права изменились во время ремонта {path}")
            flags = "OICI" if path.is_dir() else ""
            security.set_dacl(path, f"D:P(A;{flags};FA;;;SY)(A;{flags};FA;;;{security.sid})")
            changed.append((path, old))
        if inspect_tree(base, security):
            raise RuntimeError("Контрольная проверка ACL не прошла.")
        check_files(base)
    except BaseException as error:
        failed = []
        for path, old in reversed(changed):
            try:
                security.set_dacl(path, old)
                if security.read(path) != old:
                    failed.append(path)
            except Exception:
                failed.append(path)
        detail = f"Откат ACL неполный, проверьте {failed[0]}" if failed else "Прежние ACL восстановлены."
        raise RuntimeError(f"{error} {detail}") from None


def check_files(base):
    for relative in ("alisa.cmd", "app/alisa.py", "app/windows/runtime/python.exe"):
        path = base / relative
        if safe_path(path):
            with path.open("rb") as stream:
                stream.read(1)
    for folder in (base, base / "launchers", base / "state"):
        if safe_path(folder):
            with tempfile.TemporaryFile(dir=folder):
                pass


def preflight(base, private, requested):
    if os.name != "nt":
        private(base)
        return
    if not safe_path(base):
        if requested:
            raise RuntimeError("Установка не найдена. Ремонт не требуется.")
        private(base)
    security = Security()
    pending = inspect_tree(base, security)
    if pending and not requested:
        raise RuntimeError(f"Неподходящие права доступа к {pending[0][0]}. {REPAIR}")
    if requested:
        repair(base, security, pending, private)
    check_files(base)


def snapshot(base):
    state = base / "state"
    if os.name != "nt" or not state.is_dir():
        return
    size = sum(path.stat().st_size for path in state.rglob("*") if path.is_file())
    if shutil.disk_usage(base).free < size + 16 * 1024**2:
        raise RuntimeError("Недостаточно места для закрытой копии state. Установка сохранена.")
    backup = base / ("state.previous-" + str(time.time_ns()))
    shutil.copytree(state, backup, copy_function=shutil.copyfile)
    print("Копия состояния сохранена в", backup)


def write_launcher(base, text):
    with tempfile.TemporaryDirectory(dir=base) as temp:
        path = Path(temp) / "alisa.cmd"
        path.write_text(text, encoding="utf-8", newline="\r\n")
        os.replace(path, base / "alisa.cmd")


def smoke(base, version):
    if os.name != "nt":
        return
    check_files(base)
    cmd = Path(os.environ["SystemRoot"]) / "System32/cmd.exe"
    test = subprocess.run([str(cmd), "/d", "/c", r".\alisa.cmd", "--version"], cwd=base,
                          capture_output=True, timeout=45)
    if test.returncode or test.stdout.strip() != version.encode():
        raise RuntimeError(f"Не запустилась команда {base / 'alisa.cmd'}. {REPAIR}")
