"""Report only the egress of the selected voice endpoint."""
import ipaddress
import json
import re
import subprocess
import urllib.request
from .ssh import Station

SOURCES = ("https://ipapi.co/json/", "https://ipwho.is/")
STATION_GEO = "http://ip-api.com/json/?fields=status,countryCode,query"


def classify(country, status=None):
    if not country:
        return "Не удалось определить страну IP"
    return "Требуется VPN" if country == "RU" else "Пройдена"


def location(data):
    if not isinstance(data, dict) or data.get("success") is False or data.get("status") == "fail":
        return None
    code = data.get("country_code") or data.get("countryCode")
    address = data.get("ip") or data.get("query")
    if isinstance(code, str) and re.fullmatch("[a-zA-Z]{2}", code) and isinstance(address, str):
        try:
            return code.upper(), str(ipaddress.ip_address(address))
        except ValueError:
            pass
    return None


def report(country=None, ip=None, message=None):
    result = dict(country=country, ip=ip, network_status=classify(country))
    if message:
        result["message"] = message
    return result


def check(config):
    if config["mode"] == "bridge":
        for url in SOURCES:
            try:
                with urllib.request.urlopen(urllib.request.Request(url), timeout=8) as response:
                    point = location(json.loads(response.read(65536)))
                if point:
                    return report(*point)
            except (OSError, ValueError):
                continue
        return report(message="Не удалось определить внешний IP компьютера")
    station = Station(config)
    cmd = f"wget -q -T 8 -O - '{STATION_GEO}'"
    vpn = config["vpn"]
    if vpn.get("enabled") or vpn.get("required"):
        if station.run("/data/opt/alisa-cli/vpn.sh status", check=False).returncode:
            return report(message="VLESS выключен. Проверка без туннеля запрещена.")
        cmd = ("set -e; /data/opt/alisa-cli/vpn.sh ready; test -r /data/opt/alisa-cli/mark.so; "
               "export ALISA_VPN_REQUIRED=1 LD_PRELOAD=/data/opt/alisa-cli/mark.so; " + cmd)
    try:
        proc = station.run(cmd, check=False, timeout=15)
        point = location(json.loads(proc.stdout)) if proc.returncode == 0 else None
        if point:
            return report(*point)
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError):
        pass
    return report(message="Не удалось определить внешний IP колонки")
