"""Interactive setup and live configuration; persistence only after explicit choices."""
from copy import deepcopy

from . import autostart, display, lighting, state, ui, vpn
from .firmware import supports_lighting, LIGHTING_UNAVAILABLE


def edit(config, fields):
    if "phrases" in fields:
        for action, title in (("open", "Открыть"), ("close", "Закрыть"), ("new", "Создать"),
                              ("previous", "Вернуться к предыдущему")):
            config["phrases"][action] = ui.text(title, config["phrases"][action])
    if "led" in fields:
        config["led"] = lighting.choose(config)
    if "display" in fields:
        choice = display.choose(config)
        if config.get("model") == "cucumber":
            config.update(midi_eyes=choice == "eyes", midi_matrix=choice == "matrix")
        else:
            config["display"] = choice
    state.validate(config)


def preferences(config, args, commit):
    operation = args.operation
    if not supports_lighting(config.get("model")) and (args.led not in (None, "off") or operation == "listen-on"):
        raise ValueError(LIGHTING_UNAVAILABLE)
    old = deepcopy(config)
    if args.led:
        config["led"] = args.led
    if args.led_scope or operation == "led-scope":
        if config["mode"] != "native":
            raise ValueError("Настройка доступна только в native")
        config["led_scope"] = args.led_scope or lighting.choose_scope(config)
    elif operation in ("listen-off", "listen-on", "midi-fire-off", "midi-fire-on"):
        fire = operation.startswith("midi")
        if config["mode"] != "native" or (fire and config.get("model") != "cucumber"):
            raise ValueError("Эта настройка недоступна на выбранном устройстве")
        config["midi_fire" if fire else "listen_led"] = operation.endswith("-on")
    elif not args.led:
        edit(config, [operation] if operation else ["phrases", "led"])
    state.validate(config)
    commit(config, old)


def proxy_input(source):
    client = "standard"
    if not vpn.is_proxy_link(source):
        client = ui.select("Формат подписки", [("Стандартный", "standard"), ("Incy", "incy"),
                                               ("Happ", "happ")], default="standard")
    return client, vpn.select_server(source, client=client)


def options(config, network_result, settings, confirm):
    plan = dict(source=None, selection=None, use_vpn=False, vpn_autostart=False)
    if config["mode"] == "native":
        choices = [("Настроить VPN для GPT", "configure"), ("Без VPN", "off")]
        default = "configure" if network_result.get("country") == "RU" else "off"
        if config["vpn"].get("enabled"):
            choices.insert(0, ("Сохранить текущий VPN", "keep"))
            default = "keep"
        action = ui.select("Сетевое подключение GPT", choices, default=default)
        plan["use_vpn"] = action != "off"
        if action == "configure":
            plan["source"] = ui.secret("Ссылка сервера или подписки")
            plan["client"], plan["selection"] = proxy_input(plan["source"])
    config["autostart"] = confirm("Включить автозапуск GPT?", config["autostart"])
    if plan["use_vpn"]:
        plan["vpn_autostart"] = confirm("Запускать VPN при включении Станции?",
                                          config["autostart"] or config["vpn"].get("autostart", False))
    ui.note("\n".join("Алиса, " + phrase for phrase in config["phrases"].values()))
    phrases = ui.select("Голосовые фразы", [("Оставить", "keep"), ("Изменить", "change")], default="keep")
    if phrases == "change":
        settings(config, apply=False, fields=("phrases",))
    if supports_lighting(config.get("model")):
        settings(config, apply=False, fields=("led",))
    if config["mode"] == "native" and config.get("model") in {"cucumber", "bergamot"}:
        settings(config, apply=False, fields=("display",))
    return plan


def apply_network(config, plan):
    if config["mode"] != "native":
        return
    if plan["source"]:
        ui.show(vpn.configure(config, plan["source"], client=plan.get("client", "standard"),
                              selection=plan["selection"]))
    elif config["vpn"].get("enabled") and not plan["use_vpn"]:
        vpn.operate(config, "disable")
    autostart.station_flag(config, "vpn-autostart", plan["vpn_autostart"])
    config["vpn"]["autostart"] = plan["vpn_autostart"]


def vpn_command(config, args, configure):
    op = args.operation or ui.select("VPN", [
        ("Состояние", "status"), ("Настроить", "configure"), ("Запустить", "start"),
        ("Остановить", "stop"), ("Автозапуск", "autostart"), ("Отключить", "disable"),
        ("Удалить", "remove")])
    if op == "configure":
        return configure(config, ui.secret("Ссылка сервера или подписки"))
    if op == "remove":
        review = vpn.removal_plan(config)
        if args.dry_run:
            return review
        ui.note(f"Будут удалены компоненты и настройки VPN. Освободится {review['reclaim_bytes']} байт.")
        if ui.confirm("Удалить VPN и разрешить прямое соединение?", False):
            return vpn.remove(config, review)
        return None
    if op.startswith("autostart"):
        enabled = (ui.confirm("Включить автозапуск VPN?", config["vpn"].get("autostart", False))
                   if op == "autostart" else op.endswith("-on"))
        if enabled and not config["vpn"].get("enabled"):
            raise ValueError("Сначала настройте VPN")
        autostart.station_flag(config, "vpn-autostart", enabled)
        config["vpn"]["autostart"] = enabled
        state.save(config)
        return {"enabled": enabled}
    return vpn.operate(config, op)
