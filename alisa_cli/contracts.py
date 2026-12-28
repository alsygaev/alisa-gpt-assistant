"""Executable OpenSpec evidence. Uses the actual selected adapters, no live connections."""
import json
from pathlib import Path
import sys
from . import ROOT, PROJECT, firmware, state

REFERENCE = PROJECT / "openspec/changes/recreate-alisa-voice/evidence/reference.json"


def capture_report(sample):
    def typed(group, keys, kind):
        if not isinstance(group, dict):
            return {}
        return {key: group[key] for key in keys.split() if type(group.get(key)) is kind}

    audio = sample.get("audio") or sample.get("last_call")
    result = typed(audio, "microphone_frames microphone_nonzero microphone_read_errors "
                          "muted_frames sent received audible_blocks", int)
    result.update(typed(audio, "channel_open microphone_bound open_cue_played", bool))
    result.update(typed(sample.get("native"), "focus_ready native_state commands", int))
    phase = sample.get("phase")
    result["phase"] = phase if phase in ("stopped", "idle", "connecting", "active", "stopping") else "unknown"
    if sample.get("open_source") in ("control", "voice_command"):
        result["open_source"] = sample["open_source"]
    error = sample.get("error")
    if error:
        known = ("microphone_setup_failed", "microphone_bind_failed", "native_focus_not_ready",
                 "station_agent_unavailable")
        result["error"] = error if error in known else "other"
    return result


def selftest(path=REFERENCE):
    from . import lighting, network, storage
    sys.path.insert(0, str(ROOT / "engines/bridge"))
    try:
        from browser_control import conversation_url
    finally:
        sys.path.pop(0)
    expected = json.loads(Path(path).read_bytes())
    checks = {
        "INS-2": lambda args: firmware.classify(*args),
        "INS-3": lambda a: storage.calculate([("part", bytes(a["new_size"]), False)],
                                             {"part": (a["old_size"], "")}, a["free_bytes"]),
        "CTL-1": state.normalize_phrase,
        "LED-1": lambda args: lighting.frame(*args).decode(),
        "DIA-2": capture_report,
        "NET-1": network.classify,
        "BRG-2": conversation_url,
    }
    failed = []
    for n, case in enumerate(expected["vectors"], 1):
        try:
            actual = checks[case["requirement"]](case["input"])
        except ValueError:
            actual = {"error": "ValueError"}
        if json.dumps(actual, sort_keys=True) != json.dumps(case["expected"], sort_keys=True):
            failed.append(f"{case['requirement']} #{n}")
    for mode in state.MODES:
        if state.defaults(mode) != expected["defaults"][mode]:
            failed.append(mode)
    if (list(state.VOICES) != expected["native_voices"] or list(state.STYLES) != expected["styles"]
            or state.command_file(state.DEFAULT_PHRASES).decode() != expected["default_commands_utf8"]):
        failed.append("settings")
    print(json.dumps({"examples": len(expected["vectors"]), "failed": failed}, ensure_ascii=False))
    return int(bool(failed))
