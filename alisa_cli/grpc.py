"""Whitelist independent VLESS gRPC nodes. Never import routes or proxy chains."""
import re
from urllib.parse import parse_qs

INVALID = "Неподдерживаемые параметры VLESS gRPC. Проверьте экспорт отдельного сервера."


def only(mapping, fields):
    if not isinstance(mapping, dict) or set(mapping).difference(fields.split()):
        raise ValueError(INVALID)


def alpn(value):
    if value is None:
        return None
    if not isinstance(value, list) or not value or not all(
            isinstance(v, str) and re.fullmatch(r"[a-zA-Z0-9._/-]{1,255}", v) for v in value):
        raise ValueError("Некорректный ALPN для gRPC")
    return ",".join(value)


def parse(uri, q, result):
    only(q, "type security encryption serviceName mode authority sni fp pbk sid spx alpn allowInsecure flow")
    fields = parse_qs(uri.query, keep_blank_values=True, errors="strict")
    if (uri.password is not None or uri.path not in ("", "/") or uri.port == 0
            or any(len(vals) != 1 for vals in fields.values()) or q.get("flow")
            or q.get("mode") not in (None, "", "gun", "multi")
            or q.get("allowInsecure", "").lower() not in ("", "false", "0")):
        raise ValueError(INVALID)
    transport = {"type": "grpc", "service_name": q.get("serviceName", "")}
    if q.get("authority"):
        transport["authority"] = q["authority"]
    if q.get("mode") == "multi":
        transport["multi_mode"] = True
    if any(not v.isprintable() for v in q.values()):
        raise ValueError(INVALID)
    tls = result.get("tls", {})
    reality = tls.get("reality")
    if not reality and any(q.get(k) for k in ("pbk", "sid", "spx")):
        raise ValueError(INVALID)
    if q.get("spx"):
        reality["spider_x"] = q["spx"]
    if not tls and any(q.get(k) for k in ("sni", "fp", "alpn")):
        raise ValueError(INVALID)
    if q.get("alpn"):
        protocols = q["alpn"].split(",")
        alpn(protocols)
        # Xray REALITY has no configurable ALPN field. gRPC requires HTTP/2.
        if "h2" not in protocols or (reality and protocols != ["h2"]):
            raise ValueError("Для gRPC нужен h2. REALITY не поддерживает произвольный список ALPN.")
        tls["alpn"] = protocols
    result.update(_engine="xray", transport=transport)


def xray(item, stream, tls, peer, user):
    only(item, "protocol settings streamSettings tag mux")
    only(item.get("mux", {}), "enabled")
    only(item["settings"], "vnext address port users id encryption flow")
    only(peer, "address port users id encryption flow")
    if peer is not user:
        only(user, "id encryption flow email level")
    only(stream, "network security grpcSettings realitySettings tlsSettings")
    reality = stream.get("security") == "reality"
    if ("tlsSettings" if reality else "realitySettings") in stream:
        raise ValueError(INVALID)
    only(tls, "serverName fingerprint alpn allowInsecure publicKey password shortId spiderX")
    if "password" in tls and "publicKey" in tls and tls["password"] != tls["publicKey"]:
        raise ValueError(INVALID)
    tr = stream.get("grpcSettings", {})
    only(tr, "serviceName authority multiMode")
    if not isinstance(tr.get("multiMode", False), bool):
        raise ValueError(INVALID)
    return dict(serviceName=tr.get("serviceName", ""), authority=tr.get("authority"),
                mode="multi" if tr.get("multiMode") else None, alpn=alpn(tls.get("alpn")),
                pbk=tls.get("publicKey") or tls.get("password"), spx=tls.get("spiderX"))


def clash(item, reality):
    only(item, "type name network server port uuid flow tls servername sni client-fingerprint "
               "reality-opts skip-cert-verify grpc-opts alpn udp")
    tr = item.get("grpc-opts", {})
    only(tr, "grpc-service-name")
    only(reality, "public-key short-id spider-x")
    return dict(serviceName=tr.get("grpc-service-name", ""), alpn=alpn(item.get("alpn")),
                spx=reality.get("spider-x"))


def sing_box(item, tr, tls, reality):
    only(item, "type tag server server_port uuid flow tls transport packet_encoding")
    only(tr, "type service_name")
    only(tls, "enabled server_name insecure utls reality alpn")
    only(tls.get("utls", {}), "enabled fingerprint")
    only(reality, "enabled public_key short_id spider_x")
    if (item.get("packet_encoding", "xudp") != "xudp" or tls.get("utls", {}).get("enabled") is False
            or (reality.get("enabled") and tls.get("enabled") is not True)):
        raise ValueError(INVALID)
    return dict(alpn=alpn(tls.get("alpn")), spx=reality.get("spider_x"))


def stream(transport, tls):
    options = {"serviceName": transport["service_name"]}
    if transport.get("multi_mode"):
        options["multiMode"] = True
    if transport.get("authority"):
        options["authority"] = transport["authority"]
    return {"network": "grpc", "grpcSettings": options,
            "security": "reality" if tls.get("reality", {}).get("enabled") else
                        "tls" if tls.get("enabled") else "none"}
