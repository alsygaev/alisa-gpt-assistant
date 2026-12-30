"""Transactional station-side core check, activation and rollback."""
import copy
import hashlib
import json
import secrets

from . import network
from .app_install import exclusive_lock
from .state import private_directory


def previous(station, path):
    result = station.run("cat " + path, check=False)
    if result.returncode == 0:
        return result.stdout
    station.run("test ! -e " + path)
    return None


def activate(api, station, config, engine, arm, value, selection, source):
    folder = api.HOME / "native"
    private_directory(folder)
    with exclusive_lock(folder / ".vpn.lock", "Идёт другое обновление VPN."):
        return switch(api, station, config, folder, engine, arm, value, selection, source)


def switch(api, station, config, folder, engine, arm, value, selection, source):
    base = api.TOOLS + "/"
    script = base + "vpn.sh"
    server = base + "vless.json"
    selector = base + "vpn-engine"
    core = base + engine
    token = secrets.token_hex(8)
    candidate = base + ".vpn-" + token + ".json"
    binary = core + "." + token
    saved = binary + ".previous"
    old = {path: previous(station, path) for path in (server, selector, script)}
    before = copy.deepcopy(config)
    files = {folder / "vless.json": value, folder / "servers.json": selection["servers"],
             folder / "subscription.txt": None if api.is_proxy_link(source) else source.strip().encode()}
    originals = {p: p.read_bytes() if p.exists() else None for p in files}
    data = arm.read_bytes()
    found = station.run("sha256sum " + core, check=False)
    replace = found.returncode or found.stdout.split()[:1] != [hashlib.sha256(data).hexdigest().encode()]
    try:
        same = (not replace and before["vpn"].get("enabled") and
                (old[selector] or b"sing-box").strip() == engine.encode() and
                json.loads(old[server] or b"null") == value)
    except ValueError:
        same = False
    started = False
    switched = False
    saved_core = False
    changed_local = False
    stopped = False
    vpn_stopping = False
    vpn_running = False
    was_running = False
    health = {}
    try:
        if replace:
            station.put(binary, data, 0o700)
        station.put(candidate, json.dumps(value).encode())
        check = (binary if replace else core) + (" run -test" if engine == "xray" else " check")
        result = station.run(check + " -c " + candidate, timeout=30, check=False)
        if result.returncode or (engine == "xray" and b"Configuration OK" not in result.stdout + result.stderr):
            raise RuntimeError("Ядро на Станции отклонило конфигурацию. Профиль сохранён.")
        if not same:
            was_running = api.status(config).get("agent_connected", False)
            vpn_running = station.run(script + " status", check=False).returncode == 0
            if replace and not found.returncode:
                # A hard link costs no second copy. Fail before stopping the working core.
                station.run("ln " + core + " " + saved)
                saved_core = True
            if was_running:
                api.stop(config)
                stopped = True
            if vpn_running:
                vpn_stopping = True
                station.run(script + " stop")
            switched = True
            if replace:
                station.run("mv " + binary + " " + core)
            station.put(script, (api.ROOT / "station/vpn.sh").read_bytes(), 0o700)
            station.run("mv " + candidate + " " + server)
            station.put(selector, (engine + "\n").encode())
            config["vpn"].update(enabled=True, required=True)
            api.apply_settings(config)
            station.run(script + " start", timeout=40)
            health = network.require_vpn(station)
            if was_running:
                station.run(api.NATIVE + "/run.sh start")
                started = True
        changed_local = True
        for path, content in files.items():
            if content is None:
                path.unlink(missing_ok=True)
            else:
                api.write_private(path, content)
        config["vpn"].update(engine=engine, client=selection["client"])
        api.save(config)
    except BaseException as error:
        if not (switched or stopped or changed_local or vpn_stopping):
            if saved_core:
                station.run("rm -f " + saved, check=False)
            raise
        config.clear()
        config.update(before)
        failures = []

        def restore(action, *args):
            try:
                action(*args)
            except Exception:
                failures.append(True)

        if switched:
            if started:
                restore(api.stop, config)
            restore(station.run, script + " stop")
            if saved_core:
                restore(station.run, "mv " + saved + " " + core)
            elif replace:
                restore(station.run, "rm -f " + core)
            for path, content in old.items():
                if content is None:
                    restore(station.run, "rm -f " + path)
                else:
                    restore(station.put, path, content, 0o700 if path == script else 0o600)
            restore(api.apply_settings, config)
        if changed_local:
            for path, content in originals.items():
                if content is None:
                    restore(lambda p: p.unlink(missing_ok=True), path)
                else:
                    restore(api.write_private, path, content)
            restore(api.save, config)
        if vpn_stopping and not failures:
            restore(station.run, script + " start")
            restore(network.require_vpn, station)
        if stopped and not failures:
            restore(station.run, api.NATIVE + "/run.sh start")
        message = ("Откат VPN не подтверждён. Проверьте native vpn status." if failures
                   else "Прежние настройки VPN восстановлены.")
        detail = str(error) if isinstance(error, RuntimeError) else "Смена VPN прервана."
        raise RuntimeError(detail + " " + message) from None
    finally:
        # Do not hide a rollback diagnostic behind a second SSH failure.
        import sys
        failed = sys.exc_info()[0] is not None
        try:
            station.run("rm -f " + candidate + " " + binary, timeout=10)
        except Exception:
            if not failed:
                raise RuntimeError("Профиль записан, очистка временных файлов не подтверждена.") from None
    if same:
        health.update(message="Этот сервер уже настроен. Перезапуск не потребовался.")
    else:
        unused = "sing-box" if engine == "xray" else "xray"
        station.run("rm -f " + saved + " " + base + unused, check=False)
        health.update(started=True)
    return dict(configured=True, servers_available=len(selection["servers"]),
                rejected=selection["rejected"], engine=engine, **health)
