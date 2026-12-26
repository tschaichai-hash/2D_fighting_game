"""鍵盤層：把「現在按住哪些鍵」轉成一個整數（bitmask）。
這一層可以 import pygame；遊戲邏輯（core/）不行。
"""
import pygame
import config

# 旗標 -> 鍵盤按鍵。要改按鍵、做設定畫面，都只動這兩張表。
# P1：A / D 左右、空白鍵跳躍、1 / 2 / 3 技能
KEY_MAP_P1 = {
    config.INPUT_LEFT:   pygame.K_a,
    config.INPUT_RIGHT:  pygame.K_d,
    config.INPUT_UP:     pygame.K_SPACE,
    config.INPUT_DOWN:   pygame.K_s,          # 還沒有功能，之後做蹲下
    config.INPUT_ATTACK: pygame.K_1,
    config.INPUT_SKILL1: pygame.K_2,
    config.INPUT_SKILL2: pygame.K_3,
}

# P2：方向鍵左右、上鍵跳躍、, . / 技能（你沒指定 P2 的技能鍵，這是我先選的，可以改）
KEY_MAP_P2 = {
    config.INPUT_LEFT:   pygame.K_LEFT,
    config.INPUT_RIGHT:  pygame.K_RIGHT,
    config.INPUT_UP:     pygame.K_UP,
    config.INPUT_DOWN:   pygame.K_DOWN,       # 還沒有功能，之後做蹲下
    config.INPUT_ATTACK: pygame.K_COMMA,
    config.INPUT_SKILL1: pygame.K_PERIOD,
    config.INPUT_SKILL2: pygame.K_SLASH,
}

# HUD 技能方塊上顯示的招式名稱（對應按鍵 1、2、3）
SKILL_LABELS = (("1:swing", "2:slash", "3:arrow"), (",", ".", "/"))


def key_display_name(key_code: int) -> str:
    """回傳易讀的按鍵名稱（供設定畫面與 HUD 顯示）。"""
    name = pygame.key.name(key_code)
    if name == "space":
        return "Space"
    if len(name) == 1:
        return name.upper()
    return name.replace("_", " ").title()


def apply_controls(controls: dict[str, int]) -> None:
    """依玩家設定更新 P1 的按鍵對照與 HUD 技能標籤。"""
    global SKILL_LABELS
    mapping = (
        ("left",   config.INPUT_LEFT),
        ("right",  config.INPUT_RIGHT),
        ("jump",   config.INPUT_UP),
        ("attack", config.INPUT_ATTACK),
        ("skill1", config.INPUT_SKILL1),
        ("skill2", config.INPUT_SKILL2),
    )
    for action, flag in mapping:
        if action in controls:
            KEY_MAP_P1[flag] = controls[action]

    p1_labels = (
        f"{key_display_name(KEY_MAP_P1[config.INPUT_ATTACK])}:swing",
        f"{key_display_name(KEY_MAP_P1[config.INPUT_SKILL1])}:slash",
        f"{key_display_name(KEY_MAP_P1[config.INPUT_SKILL2])}:arrow",
    )
    SKILL_LABELS = (p1_labels, SKILL_LABELS[1])


def read_input(key_map=KEY_MAP_P1):
    """回傳這一幀的輸入整數。每一幀每位玩家只呼叫一次。"""
    pressed = pygame.key.get_pressed()   # 「現在按住」的狀態
    result = 0
    for flag, key in key_map.items():
        if pressed[key]:
            result |= flag               # 把這個旗標加進結果
    return result