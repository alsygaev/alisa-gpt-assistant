"""One loopback-only login tunnel. Check SOCKS5 and a verified TLS response."""
import socket
import ssl
import subprocess
import sys
import time

from . import network, ui


def check_tunnel(tunnel):
    if tunnel is not None and tunnel.poll() is not None:
        raise RuntimeError("SSH-туннель входа закрылся. Проверьте соединение и повторите вход.")


def exact(sock, length):
    data = b""
    while len(data) < length:
        chunk = sock.recv(length - len(data))
        if not chunk:
            raise RuntimeError("SOCKS Станции закрыл соединение. Проверьте local forwarding по SSH.")
        data += chunk
    return data


def greet(sock):
    sock.sendall(b"\x05\x01\x00")
    if exact(sock, 2) != b"\x05\x00":
        raise RuntimeError("Станция не подтвердила SOCKS5.")


def probe(tunnel, port):
    deadline = time.monotonic() + 6
    while True:
        check_tunnel(tunnel)
        try:
            sock = socket.create_connection(("127.0.0.1", port), timeout=1)
            break
        except ConnectionRefusedError:
            if time.monotonic() >= deadline:
                raise RuntimeError("Локальный порт SSH-туннеля не отвечает.") from None
            time.sleep(.1)
    with sock:
        sock.settimeout(8)
        greet(sock)
        host = b"chatgpt.com"
        sock.sendall(b"\x05\x01\x00\x03" + bytes([len(host)]) + host + b"\x01\xbb")
        reply = exact(sock, 4)
        if reply[:3] != b"\x05\x00\x00" or reply[3] not in (1, 3, 4):
            raise RuntimeError("SOCKS не смог подключиться к сайту входа.")
        size = exact(sock, 1)[0] if reply[3] == 3 else {1: 4, 4: 16}[reply[3]]
        exact(sock, size + 2)
        with ssl.create_default_context().wrap_socket(sock, server_hostname=host.decode()) as tls:
            tls.sendall(b"HEAD / HTTP/1.1\r\nHost: chatgpt.com\r\nConnection: close\r\n\r\n")
            if not exact(tls, 12).startswith((b"HTTP/1.1 ", b"HTTP/1.0 ")):
                raise RuntimeError("Не получен ответ HTTPS через локальный прокси.")
    check_tunnel(tunnel)


def release(tunnel):
    if tunnel is None:
        return
    tunnel.terminate()
    try:
        tunnel.wait(timeout=10)
    except subprocess.TimeoutExpired:
        tunnel.kill()
        tunnel.wait(timeout=5)


def connect(station):
    ui.note("Проверяю процесс, SOCKS, маршруты и HTTPS на Станции…")
    network.require_vpn(station)
    ui.note("Проверяю SSH local forwarding и HTTPS через локальный прокси…")
    tunnel = None
    try:
        port = 0
        if sys.platform != "win32":
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                port = sock.getsockname()[1]
        tunnel = station.forward_local(port)
        if sys.platform == "win32":
            tunnel.preflight()
        port = port or tunnel.port
        probe(tunnel, port)
        return tunnel, "socks5://127.0.0.1:" + str(port)
    except BaseException as error:
        release(tunnel)
        if isinstance(error, ssl.SSLError):
            raise RuntimeError("Не удалось проверить TLS сайта входа через прокси.") from None
        if isinstance(error, TimeoutError):
            raise RuntimeError("Истекло время проверки локального прокси и HTTPS.") from None
        if isinstance(error, OSError):
            raise RuntimeError("Локальный SSH-прокси недоступен. Проверьте local forwarding.") from None
        raise
