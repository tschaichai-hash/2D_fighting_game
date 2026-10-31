import os
import pygame
import config

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _make_placeholder():
    size = config.SPRITE_FRAME_SIZE * config.SPRITE_SCALE
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    body = pygame.Rect(0, 0, config.FIGHTER_WIDTH, config.FIGHTER_HEIGHT)
    body.midbottom = (config.SPRITE_ANCHOR_X * config.SPRITE_SCALE,
                      config.SPRITE_ANCHOR_Y * config.SPRITE_SCALE)
    pygame.draw.rect(surf, config.FIGHTER_COLOR, body)
    return [surf], [pygame.transform.flip(surf, True, False)]


def load_animation(path):
    frame_size = config.SPRITE_FRAME_SIZE
    scaled_size = frame_size * config.SPRITE_SCALE
    try:
        sheet = pygame.image.load(path).convert_alpha()
    except (pygame.error, FileNotFoundError):
        print(f"[素材] 找不到或讀不到：{path}，改用色塊代替")
        return _make_placeholder()

    count = sheet.get_width() // frame_size
    if count == 0 or sheet.get_height() < frame_size:
        print(f"[素材] 尺寸不符（至少要 {frame_size}x{frame_size}）：{path}，改用色塊代替")
        return _make_placeholder()

    right, left = [], []
    for i in range(count):
        frame = sheet.subsurface(pygame.Rect(i * frame_size, 0, frame_size, frame_size))
        big = pygame.transform.scale(frame, (scaled_size, scaled_size))
        right.append(big)
        left.append(pygame.transform.flip(big, True, False))
    return right, left


def load_all_animations():
    """回傳 { 動作名稱: {"right": [...], "left": [...], "hold": 每格幀數} }"""
    animations = {}
    for name, info in config.ANIMATIONS_FILE.items():
        path = os.path.join(BASE_DIR, config.CHARACTER_DIR, info["file"])
        right, left = load_animation(path)
        animations[name] = {"right": right, "left": left, "hold": info["hold"]}
    return animations

def load_background(filename=config.BACKGROUND_FILE):
    size = (config.INTERNAL_WIDTH, config.INTERNAL_HEIGHT)
    path = os.path.join(BASE_DIR, config.BACKGROUND_DIR, filename)
    try:
        image = pygame.image.load(path).convert()
    except (pygame.error, FileNotFoundError):
        print(f"[素材] 找不到或讀不到背景：{path}，改用純色背景")
        fallback = pygame.Surface(size)
        fallback.fill(config.BACKGROUND_COLOR)
        return fallback
 
    if image.get_size() != size:
        w, h = image.get_size()
        if w * config.INTERNAL_HEIGHT != h * config.INTERNAL_WIDTH:
            print(f"[素材] 背景 {w}x{h} 不是 16:9，縮放後會變形，建議請組員重新裁切")
        image = pygame.transform.scale(image, size)
    return image