"""鍵盤層：把「現在按住哪些鍵」轉成一個整數（bitmask）。
這一層可以 import pygame；遊戲邏輯（core/）不行。
"""
import pygame
import config

# 旗標 -> 鍵盤按鍵。要改按鍵、做 2P、做設定畫面，都只動這張表。
KEY_MAP_P1 = {
    config.INPUT_LEFT:   pygame.K_LEFT,
    config.INPUT_RIGHT:  pygame.K_RIGHT,
    config.INPUT_UP:     pygame.K_UP,
    config.INPUT_DOWN:   pygame.K_DOWN,
    config.INPUT_PUNCH:  pygame.K_j,
    config.INPUT_KICK:   pygame.K_k,
    config.INPUT_SKILL1: pygame.K_1,
    config.INPUT_SKILL2: pygame.K_2,
    config.INPUT_SKILL3: pygame.K_3,
}


def read_input(key_map=KEY_MAP_P1):
    """回傳這一幀的輸入整數。每一幀只呼叫一次。"""
    pressed = pygame.key.get_pressed()   # 「現在按住」的狀態
    result = 0
    for flag, key in key_map.items():
        if pressed[key]:
            result |= flag               # 把這個旗標加進結果
    return result