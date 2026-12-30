"""Russian command line, terminal dashboard, wizard and process handoff."""
import argparse
from copy import deepcopy
import json
import os
import subprocess
import sys

from . import (__version__, accounts, autostart, dependencies, devices, doctor, menus, network,
               runtime, ssh_setup, storage, ui, uninstall, updates, vpn, workflows)
from .contracts import capture_report
from .errors import PublicError
from .firmware import apply_model
from .state import MODES, VOICES, STYLES, LED_SCOPES, load, save, validate
from .verification import friendly, verify

NAMES = {"native": "На Станции — после настройки ПК можно выключить",
         "bridge": "Мост — нужен работающий компьютер с Linux"}
OPERATIONS = {
    "install": ("components",), "status": ("capture",), "login": ("change",),
    "settings": ("led", "phrases", "display", "listen-on", "listen-off", "midi-fire-on",
                 "midi-fire-off", "led-scope", "stun", "stun-on", "stun-off"),
    "vpn": ("configure", "start", "stop", "status", "disable", "remove", "autostart",
            "autostart-on", "autostart-off"),
    "autostart": ("on", "off", "configure", "status"), "voice": VOICES,
    "update": ("check", "ask-on", "ask-off"),
}
ACTIONS = (*OPERATIONS, "devices", "doctor", "storage", "network", "ssh", "help", "start", "run",
           "stop", "toggle", "logout", "uninstall", "verify")
def installation_options(config, network_result):
    return workflows.options(config, network_result, settings, yes)


def show(value):
    ui.show(value)


def show_storage(result):
    if ui.interactive():
        for line in storage.lines(result):
            ui.note(line)
    else:
        show(result)


def yes(title, default=False):
    return ui.confirm(title, default)


def pick(title, items):
    return ui.select(title, items)


def setup_key(config, allow_saved=False):
    return ssh_setup.form(config, ui, allow_saved=allow_saved)


def start_mode(config, foreground=False):
    if config["mode"] == "native":
        policy = config["vpn"]
        if policy.get("required") and not policy.get("enabled"):
            raise RuntimeError("Обязательный VPN отключён. Прямой запуск запрещён.")
        if policy.get("enabled"):
            health = vpn.operate(config, "status")
            if not health["running"]:
                health = vpn.operate(config, "start")
            if health.get("https_ok") is False:
                raise RuntimeError(health["message"] + " Прямой запуск запрещён.")
    return runtime.start(config, foreground=foreground)


def toggle_mode(config):
    current = runtime.status(config)
    if current.get("agent_connected") or current.get("phase") in ("running", "starting", "opening", "active"):
        runtime.stop(config)
        return dict(mode=config["mode"], phase="stopped")
    return start_mode(config)


def verify_with_stun_retry(config):
    try:
        return verify(config)
    except RuntimeError as err:
        if (str(err) != "ice_gather_timeout" or config["mode"] != "native" or config.get("disable_stun")
                or not ui.interactive() or not yes("Тайм-аут ICE. Перезапустить GPT и повторить без STUN?", False)):
            raise
    before = deepcopy(config)
    trial = dict(deepcopy(config), disable_stun=True)
    runtime.stop(config)
    try:
        start_mode(trial)
        reply = verify(trial)
        if not reply.get("real_reply_verified"):
            raise RuntimeError("Проверка не подтвердила голосовой ответ")
        save(trial)
    except BaseException:
        try:
            runtime.stop(trial)
            start_mode(before)
            save(before)
        except Exception as exc:
            raise RuntimeError("Не удалось восстановить STUN. Проверьте состояние колонки.") from exc
        raise
    config.update(trial)
    return reply


def stun_settings(config, operation=None):
    if config["mode"] != "native":
        raise ValueError("STUN доступен только в native")
    active = not config.get("disable_stun", False)
    enabled = (operation == "stun-on" if operation in ("stun-on", "stun-off") else
               ui.select("STUN", [("Включён", True), ("Отключён", False)], default=active))
    if enabled != active:
        save(dict(config, disable_stun=not enabled))
        config["disable_stun"] = not enabled
        ui.note("Изменение вступит в силу после перезапуска GPT.")


def save_preferences(config, previous):
    if config == previous:
        ui.note("Настройки не изменились.")
        return
    runtime.update_preferences(config, previous)
    try:
        save(config)
    except BaseException:
        runtime.update_preferences(previous, config)
        raise
    ui.note("Настройки сохранены.", "green")


def settings(config, apply=True, fields=("phrases", "led")):
    candidate = deepcopy(config)
    workflows.edit(candidate, fields)
    if apply:
        save_preferences(candidate, config)
    config.update(candidate)


def vpn_configure(config, source):
    client, selection = workflows.proxy_input(source)
    boot = yes("Включить автозапуск VPN?", config["vpn"].get("autostart", False))
    result = vpn.configure(config, source, client=client, selection=selection)
    autostart.station_flag(config, "vpn-autostart", boot)
    config["vpn"]["autostart"] = boot
    save(config)
    return dict(result, autostart=boot)


def wizard(config):
    again = config.get("installed", False)
    if again:
        ui.note("Уже установлено. Можно изменить настройки и обновить компоненты.")
    ui.step(2, "Подключение по SSH")
    setup_key(config, allow_saved=True)
    ui.step(3, "Совместимость")
    report = doctor.inspect(config)
    if report["host_missing"] and yes("Установить недостающие зависимости на компьютере?"):
        dependencies.install(config["mode"], missing=report["host_missing"])
        report = doctor.inspect(config)
    show(report)
    doctor.require(config, report=report, warn=False)
    apply_model(config, report.get("model"))
    ui.step(4, "Сеть")
    net = network.check(config)
    show(net)
    ui.step(5, "Параметры разговора")
    plan = installation_options(config, net)
    engine = None
    if plan["use_vpn"]:
        chosen = (plan.get("selection") or {}).get("selected")
        engine = chosen.get("_engine", "sing-box") if chosen else config["vpn"].get("engine", "sing-box")
    ui.step(6, "Состав и свободное место")
    space = storage.report(config, vpn_engine=engine)
    show_storage(space)
    storage.require(space)
    question = ("Применить настройки и обновить установленную программу?" if again
                else "Применить эти настройки и установить?")
    if not yes(question, True):
        ui.note("Установка отменена.")
        return
    ui.step(7, "Установка")
    from .install import install
    show(install(config, activate=False))
    workflows.apply_network(config, plan)
    result = start_mode(config)
    show(result)
    autostart.set_enabled(config, config["autostart"])
    save(config)
    logged_in = result.get("login_saved", False)
    if yes("Обновить вход ChatGPT?" if logged_in else "Войти в ChatGPT сейчас?", not logged_in):
        accounts.login(config)
    if yes("Проверить голос коротким тестовым ответом?", True):
        try:
            show(verify_with_stun_retry(config))
        except (RuntimeError, ValueError, OSError, subprocess.SubprocessError) as error:
            detail = friendly(str(error)) if isinstance(error, RuntimeError) else "Проверьте вход и сеть."
            ui.note("Проверка голоса не пройдена. " + detail, "yellow")
    ui.note("Обновление завершено." if again else "Установка завершена.", "green")


def panel(mode, page="main"):
    pending = []

    def execute(action, operation=None):
        try:
            return main([mode, action] + ([operation] if operation else []))
        except devices.Switch as switch:
            pending.append(switch)
            return devices.SWITCHED

    result = menus.run(mode, execute, start_page=page)
    if pending:
        raise pending[-1]
    return result


def interactive(requested, modes):
    ui.banner()
    updates.clean_downloads()
    updates.show_result()
    updates.startup_offer()
    while True:
        mode = requested or pick("1/7 Alisa GPT Assistant — выберите режим", [(NAMES[k], k) for k in modes] + [("Выход", "exit")])
        if mode == "exit":
            return 0
        devices.enter(mode, [mode])
        config = load(mode)
        if sys.platform == "win32":
            from .winssh import prepare
            prepare(config)
        if not config.get("installed"):
            try:
                wizard(config)
            except ui.Back:
                if mode == "native" and len(devices.catalog()["devices"]) > 1:
                    devices.choose()
                requested = None
                continue
        result = panel(mode) if load(mode).get("installed") else 0
        if requested or result == 130:
            return result


def deploy(config, args):
    from .install import install
    if args.operation == "components":
        if args.dry_run:
            return install(config, activate=False, dry_run=True)
        status = runtime.status(config)
        if status.get("phase") in ("active", "opening", "starting", "stopping", "connecting"):
            raise RuntimeError("Сначала закройте голосовой чат.")
        return install(config, activate=bool(status.get("agent_connected")))
    if args.yes or args.dry_run:
        return install(config, activate=not args.no_start, dry_run=args.dry_run)
    return wizard(config)


def dispatch(cfg, args):
    action, op = args.action, args.operation
    if action == "install":
        return deploy(cfg, args)
    if action == "ssh":
        result = setup_key(cfg)
        return {key: bool(result[key]) for key in ("ssh", "root", "key_saved") if key in (result or {})}
    if action == "status":
        report = runtime.status(cfg)
        if op == "capture":
            return capture_report(report)
        if report.get("error"):
            report["error_message"] = friendly(report["error"])
        return report
    if action == "settings":
        if op and op.startswith("stun"):
            return stun_settings(cfg, op)
        return workflows.preferences(cfg, args, save_preferences)
    if action == "voice":
        current = runtime.status(cfg).get("settings", {}).get("voice")
        voice = op or ui.select("Голос", [(s, s) for s in VOICES], default=current)
        if voice != current:
            runtime.native_action(cfg, "voice", voice)
        return {"voice": voice}
    if action == "storage":
        return show_storage(storage.report(cfg))
    if action == "start" or action == "run":
        return start_mode(cfg, foreground=action == "run")
    if action == "stop":
        runtime.stop(cfg)
        return {"phase": "stopped"}
    if action == "autostart":
        op = op or pick("Автозапуск", [("Состояние", "status"), ("Включить", "on"), ("Выключить", "off")])
        if op == "configure":
            panel(cfg["mode"], "autostart")
        elif op == "status":
            return {"enabled": autostart.enabled(cfg)}
        else:
            autostart.set_enabled(cfg, op == "on")
            save(cfg)
            return {"enabled": op == "on"}
        return None
    if action == "vpn":
        return workflows.vpn_command(cfg, args, vpn_configure)
    if action == "uninstall":
        plan = uninstall.plan(cfg)
        if args.dry_run:
            return plan
        ui.note("Копия будет сохранена на ПК. Освободится " + storage.size_text(plan["reclaim_bytes"]))
        if yes("Удалить программу выбранного режима, сохранив SSH, вход и чаты?", False):
            return uninstall.remove(cfg, plan)
        return None
    if action == "login":
        accounts.login(cfg, change=op == "change")
        return None
    handlers = {"doctor": doctor.inspect, "toggle": toggle_mode, "network": network.check,
                "logout": accounts.logout, "verify": verify_with_stun_retry}
    return handlers[action](cfg)


def parser(modes):
    p = argparse.ArgumentParser(prog="alisa", description="Alisa GPT Assistant · Яндекс Станция",
                                epilog="Обновления: alisa update [check|ask-on|ask-off]")
    p.add_argument("--version", action="version", version=__version__)
    p.add_argument("mode", choices=modes, nargs="?")
    p.add_argument("action", choices=ACTIONS, nargs="?")
    p.add_argument("operation", nargs="?")
    for option in ("host", "user", "identity"):
        p.add_argument("--" + option)
    p.add_argument("--port", type=int)
    for option in ("dry-run", "yes", "no-start"):
        p.add_argument("--" + option, action="store_true")
    p.add_argument("--led", choices=STYLES)
    p.add_argument("--led-scope", choices=LED_SCOPES)
    return p


def run(argv):
    modes = ("native",) if sys.platform != "linux" else MODES
    if argv[:1] == ["update"]:
        devices.enter("native", argv)
        return updates.command(argv[1:])
    if argv[:1] == ["bridge"] and "bridge" not in modes:
        raise ValueError("Браузерный мост доступен только в Linux.")
    p = parser(modes)
    args = p.parse_args(argv)
    action, op, mode = args.action, args.operation, args.mode
    if action == "help":
        p.print_help()
        ui.note("Начните с ssh → doctor → storage → install --dry-run. Установку подтвердите в мастере.")
        return 0
    if op and op not in OPERATIONS.get(action, ()):
        raise ValueError("Неизвестная операция для команды " + action)
    if mode == "bridge" and (action in ("vpn", "devices", "voice") or op in ("components", "capture")):
        raise ValueError("Действие доступно только в native")
    if args.dry_run and action not in ("install", "uninstall") and (action, op) != ("vpn", "remove"):
        raise ValueError("Для этой команды нет предварительного просмотра")
    if (args.yes or args.no_start) and action != "install":
        raise ValueError("--yes и --no-start применяются только при установке")
    devices.enter(mode or "native", argv)
    if not action:
        return interactive(mode, modes)
    if action == "devices":
        devices.choose()
        return 0
    if action == "update":
        return updates.command([op] if op else [])
    cfg = load(mode)
    for key in ("host", "user", "identity", "port"):
        if getattr(args, key) is not None:
            cfg[key] = getattr(args, key)
    if args.identity is not None:
        cfg.pop("ssh_auth", None)
    devices.require_current(cfg, action)
    wizard_entry = action == "install" and not (args.dry_run or args.yes or op)
    if action != "ssh" and not wizard_entry:
        validate(cfg)
        if sys.platform == "win32":
            from .winssh import prepare
            prepare(cfg)
    output = dispatch(cfg, args)
    if output is not None:
        show(output)
    return 0


def main(argv=None):
    try:
        return run(sys.argv[1:] if argv is None else list(argv))
    except devices.Switch as change:
        if argv is not None:
            raise
        devices.restart(change)
    except ui.Back:
        ui.note("Действие отменено.")
        return 0
    except (KeyboardInterrupt, EOFError):
        return 130
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        if isinstance(exc, PublicError) and os.getenv("ALISA_UPDATE_WORKER") == "1":
            print(json.dumps({"update_error": exc.code}))
        elif isinstance(exc, (subprocess.SubprocessError, OSError)):
            ui.note("Не удалось выполнить системную операцию. Проверьте doctor и status.", "red")
        else:
            ui.note(str(exc), "red")
        return 1
