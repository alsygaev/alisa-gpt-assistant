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


# This is the station's bundled libcurl client. No host DNS, IP lookup or
# direct host requests. Do not copy raw SSH diagnostics into status or logs.
VPN = "/data/opt/alisa-cli/vpn.sh"
PROBE = ("test -r /data/opt/alisa-cli/mark.so && "
         "env NO_PROXY= no_proxy= ALISA_VPN_REQUIRED=1 ALISA_PROXY_URL=socks5h://127.0.0.1:18081 "
         "LD_PRELOAD=/data/opt/alisa-cli/mark.so "
         "/data/opt/alisa-standalone/bin/alisa-standalone vpn-health")
# Also works before upgrading vpn.sh on the station.
LISTEN = r"""awk '$2=="0100007F:46A1" && $4=="0A" {found=1} END {exit !found}' /proc/net/tcp"""
DIAGNOSIS = {
    "dns_timeout": "Таймаут DNS на Станции.",
    "nxdomain": "DNS вернул NXDOMAIN.",
    "tcp": "Соединение с сервером недоступно (TCP).",
    "tls": "Ошибка согласования TLS или REALITY. Причина не установлена.",
    "timeout": "Истекло время HTTPS-пробы через VPN.",
    "unknown": "Не удалось подтвердить HTTPS через VPN Станции.",
}


def vpn_health(station):
    result = dict(running=False, socks_listening=False, routes_ready=False,
                  https_ok=False, chatgpt_http_status=None, voice_verified=None)
    def failed(message):
        return {**result, "message": message}

    if station.run(VPN + " status", check=False, timeout=10).returncode:
        return failed("Процесс VPN не запущен.")
    result["running"] = True
    result["socks_listening"] = not station.run(LISTEN, check=False, timeout=10).returncode
    result["routes_ready"] = not station.run(VPN + " ready", check=False, timeout=10).returncode
    if not result["socks_listening"]:
        return failed("SOCKS Станции не слушает 127.0.0.1 на порту 18081.")
    if not result["routes_ready"]:
        return failed("Маршруты VPN Станции не готовы.")
    # Only classify messages appended by the current probe, on the device.
    command = ("log=/tmp/alisa-vless.log; offset=$(wc -c < \"$log\" 2>/dev/null || echo 0); "
               + PROBE + """ || {
        printf '\\n'
        tail -c "+$((offset+1))" "$log" 2>/dev/null | awk '
          {s=tolower($0)}
          s ~ /nxdomain|no such host/ {print "nxdomain";exit}
          s ~ /(lookup |dns ).*(timeout|deadline exceeded)/ {print "dns_timeout";exit}
          s ~ /connection refused|network is unreachable|no route to host/ {print "tcp";exit}
          s ~ /(tls|reality).*handshake|certificate verify failed/ {print "tls";exit}
          s ~ /timeout|deadline exceeded/ {timeout=1}
          END {if(timeout) print "timeout"}'
        exit 1
    }""")
    try:
        proc = station.run(command, timeout=16, check=False)
    except subprocess.TimeoutExpired:
        return failed("Истекло время ожидания результата по SSH.")
    if proc.returncode:
        codes = proc.stdout.decode(errors="replace").splitlines()
        reason = next((code for code in codes if code in DIAGNOSIS), "unknown")
        return failed(DIAGNOSIS[reason])
    try:
        code = json.loads(proc.stdout)["chatgpt_http_status"]
    except (ValueError, KeyError, TypeError):
        code = None
    if type(code) is not int or not 100 <= code <= 599:
        return failed(DIAGNOSIS["unknown"])
    result.update(chatgpt_http_status=code, https_ok=True,
                  message="Получен ответ HTTPS. Голос и вход проверяются отдельно через native verify.")
    return result


def require_vpn(station):
    result = vpn_health(station)
    if not result["https_ok"]:
        raise RuntimeError(result["message"] + " Прямой выход GPT запрещён.")
    return result
