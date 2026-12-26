"""玩家本機設定檔讀寫（音量、靜音、解析度、全螢幕、自訂按鍵）。"""
import sys
import json
from pathlib import Path
import pygame
import config

BASE_DIR = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
SETTINGS_FILE = BASE_DIR / "settings.json"

CONTROL_ACTIONS: tuple[tuple[str, str, int], ...] = (
    ("left",       "Move Left",   pygame.K_a),
    ("right",      "Move Right",  pygame.K_d),
    ("jump",       "Jump",        pygame.K_SPACE),
    ("attack",     "Basic Swing", pygame.K_1),
    ("skill1",     "Slash Skill", pygame.K_2),
    ("skill2",     "Arrow Skill", pygame.K_3),
    ("use_potion", "Use Potion",  pygame.K_4),
    ("gear_info",  "Gear Info",   pygame.K_5),
)


def default_settings() -> dict:
    return {
        "bgm_volume": round(config.BGM_VOLUME, 2),
        "sfx_volume": round(config.SFX_VOLUME, 2),
        "muted": False,
        "resolution_index": config.DEFAULT_RESOLUTION_INDEX,
        "fullscreen": False,
        "show_hitbox": False,
        "controls": {action: key for action, _, key in CONTROL_ACTIONS},
    }


def load_settings() -> dict:
    cfg = default_settings()
    try:
        raw = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except (FileNotFoundError, OSError, ValueError):
        return cfg
    if not isinstance(raw, dict):
        return cfg

    for vol_key in ("bgm_volume", "sfx_volume"):
        v = raw.get(vol_key)
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            cfg[vol_key] = max(0.0, min(1.0, float(v)))

    if isinstance(raw.get("muted"), bool):
        cfg["muted"] = raw["muted"]

    res_idx = raw.get("resolution_index")
    if isinstance(res_idx, int) and not isinstance(res_idx, bool) and 0 <= res_idx < len(config.RESOLUTIONS):
        cfg["resolution_index"] = res_idx

    if isinstance(raw.get("fullscreen"), bool):
        cfg["fullscreen"] = raw["fullscreen"]

    if isinstance(raw.get("show_hitbox"), bool):
        cfg["show_hitbox"] = raw["show_hitbox"]

    raw_ctrl = raw.get("controls")
    if isinstance(raw_ctrl, dict):
        for action, _, _ in CONTROL_ACTIONS:
            k = raw_ctrl.get(action)
            if isinstance(k, int) and not isinstance(k, bool) and k > 0:
                cfg["controls"][action] = k
    return cfg


def save_settings(cfg: dict) -> None:
    try:
        SETTINGS_FILE.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    except OSError:
        pass
