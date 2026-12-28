"""One probe owns one call. Successful signalling alone is insufficient."""
from contextlib import contextmanager
import json
import subprocess
import sys
import time

from . import ROOT, runtime

ERRORS = {
    "voice_daily_limit_reached": "Дневной лимит ChatGPT Voice исчерпан.",
    "browser_verification_required": "Завершите проверку браузера через bridge login.",
    "login_required": "Нужен повторный вход в аккаунт.",
    "voice_session_ended": "Голосовой сеанс завершён сервисом.",
    "voice_signaling_html_403": "HTTP 403 с HTML до подключения звука.",
    "voice_signaling_browser_challenge_403": "HTTP 403. Сервис запрашивает проверку браузера.",
    "voice_signaling_upstream_403": "Сервис отклонил соединение Voice (HTTP 403).",
    "voice_server_internal_error": "Ошибка Voice (internal_error). Возвращена Алиса.",
    "voice_server_upstream_error": "Внешний сервис Voice недоступен. Возвращена Алиса.",
    "voice_server_error": "Сервер Voice завершил сеанс. Возвращена Алиса.",
    "webrtc_connect_timeout": "Не открылся управляющий канал WebRTC.",
    "ice_gather_timeout": "Не удалось получить сетевые адреса Voice в отведённое время.",
    "session_refresh_html_403": "session_refresh_html_403",
}


def friendly(error):
    return ERRORS.get(error, "Ошибка голосового сервиса. Проверьте подключение и вход.")


def audible(audio):
    if not isinstance(audio, dict):
        return False
    count = audio.get("audible_blocks")
    return audio.get("assistant_text_seen") is True and type(count) is int and count >= 9


def await_state(config, predicate, timeout, failure):
    until = time.monotonic() + timeout
    while time.monotonic() < until:
        sample = runtime.status(config)
        if sample.get("error"):
            if sample["error"] == "ice_gather_timeout":
                raise RuntimeError("ice_gather_timeout")
            raise RuntimeError(friendly(sample["error"]))
        if predicate(sample):
            return sample
        time.sleep(0.3)
    raise RuntimeError(failure)


@contextmanager
def call(config):
    if config["mode"] == "native":
        previous = runtime.status(config)
        if previous.get("phase") in ("active", "connecting", "stopping"):
            raise RuntimeError("Сначала закройте текущий разговор. Проверка не начата.")
        if not previous.get("agent_connected"):
            runtime.start(config)
        try:
            runtime.native_action(config, "open")
            await_state(config, lambda s: s.get("phase") == "active", 45,
                        "Превышено время установления соединения")
            yield
        finally:
            runtime.native_action(config, "close")
    else:
        env, _ = runtime.bridge_env(config)
        def control(action, timeout):
            return subprocess.run([sys.executable, str(ROOT / "engines/bridge/voice.py"), action],
                                  capture_output=True, env=env, timeout=timeout)
        try:
            answer = control("open", 65)
            try:
                body = json.loads(answer.stdout)
            except ValueError:
                body = {}
            if answer.returncode or not isinstance(body, dict) or not (body.get("ok") and body.get("voice_active")):
                raise RuntimeError(friendly(body.get("error") if isinstance(body, dict) else None))
            yield
        finally:
            control("close", 15)


def verify(config):
    with call(config):
        if config["mode"] == "bridge":
            from .voice_probe import probe_bridge
            return dict(voice_ui_opened=True, **probe_bridge())
        runtime.native_action(config, "check")
        sample = await_state(config, lambda s: audible(s.get("audio") or {}), 30,
                             "Нет подтверждённого голосового ответа")
        time.sleep(3)
        audio = runtime.status(config).get("audio") or sample["audio"]
        return dict(real_reply_verified=True, account_tier_not_used_as_access_guarantee=True,
                    **{k: audio.get(k) for k in ("audio_engine", "alsa_underruns", "neteq")})
