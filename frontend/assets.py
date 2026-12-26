"""素材載入。所有東西「只載入一次」，在遊戲迴圈開始前呼叫。
注意：convert_alpha() / convert() 必須在 pygame.display.set_mode() 之後才能用。
"""
import os
import pygame
import config
import sys

# 專案根目錄（frontend/ 的上一層），這樣不管你在哪個資料夾執行都找得到素材
BASE_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def resource_path(*parts):
    return os.path.join(BASE_DIR, *parts)

def _get_char_config(char_key="soldier"):
    """取得指定角色的設定字典。"""
    if char_key not in config.CHARACTERS:
        raise KeyError(f"config.CHARACTERS 中找不到角色設定：{char_key!r}")
    return config.CHARACTERS[char_key]


def _make_placeholder(char_key="soldier", scale_mult=1):
    """找不到素材時用的色塊。腳底和中心對齊錨點，所以位置跟真素材一致。"""
    cfg = _get_char_config(char_key)
    frame_size = cfg["frame_size"]
    scale = cfg["scale"] * scale_mult
    anchor_x, anchor_y = cfg["anchor"]
    hitbox_w, hitbox_h = cfg["hitbox"]

    size = frame_size * scale
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    body = pygame.Rect(0, 0, hitbox_w * scale_mult, hitbox_h * scale_mult)
    body.midbottom = (anchor_x * scale, anchor_y * scale)
    pygame.draw.rect(surf, config.FIGHTER_COLOR, body)
    return [surf], [pygame.transform.flip(surf, True, False)]


def _tint_frames(frames, color):
    """為每一格影像建立發光閃爍版本（只在不透明像素上疊加指定色光，保持背景透明）。"""
    tinted = []
    for surf in frames:
        glow_surf = surf.copy()
        glow_surf.fill(color, special_flags=pygame.BLEND_RGB_ADD)
        tinted.append(glow_surf)
    return tinted


def load_animation(path, char_key="soldier", expected_frames=None, tint=None, scale_mult=1):
    """讀一張橫向的 sprite sheet，回傳 (朝右的格子串列, 朝左的格子串列)。
    tint：(R, G, B)，用「相乘」染色（例如讓 P2 偏藍）。
    scale_mult：額外放大倍率（例如 Boss 狂暴時為 2 倍）。
    """
    cfg = _get_char_config(char_key)
    frame_size = cfg["frame_size"]
    scaled_size = frame_size * cfg["scale"] * scale_mult

    try:
        sheet = pygame.image.load(path).convert_alpha()
    except (pygame.error, FileNotFoundError):
        print(f"[素材] 找不到或讀不到：{path}，改用色塊代替")
        return _make_placeholder(char_key, scale_mult=scale_mult)

    count = sheet.get_width() // frame_size
    if count == 0 or sheet.get_height() < frame_size:
        print(f"[素材] 尺寸不符（至少要 {frame_size}x{frame_size}）：{path}，改用色塊代替")
        return _make_placeholder(char_key, scale_mult=scale_mult)
    if expected_frames is not None and count != expected_frames:
        print(f"[素材] {os.path.basename(path)} 實際有 {count} 格，但 config 寫的是 {expected_frames} 格，請確認")

    right, left = [], []
    for i in range(count):
        frame = sheet.subsurface(pygame.Rect(i * frame_size, 0, frame_size, frame_size))
        big = pygame.transform.scale(frame, (scaled_size, scaled_size))   # 最近鄰放大
        if tint:
            big.fill(tint, special_flags=pygame.BLEND_RGB_MULT)           # 只改顏色，不動透明度
        right.append(big)
        left.append(pygame.transform.flip(big, True, False))              # 預先翻好，不要每幀翻
    return right, left


def load_all_animations(char_key="soldier", tint=None, include_enrage=None):
    """回傳 { 動作名稱: {"right": [...], "left": [...], ...} }。
    include_enrage=None 時，僅為非玩家的 Boss 角色預載狂暴 2 倍與閃爍動畫，節省記憶體。
    """
    cfg = _get_char_config(char_key)
    char_dir = cfg["dir"]
    animations_cfg = cfg["animations"]
    if include_enrage is None:
        include_enrage = (char_key != "soldier")

    animations = {}
    for name, info in animations_cfg.items():
        path = os.path.join(BASE_DIR, char_dir, info["file"])
        right, left = load_animation(
            path,
            char_key=char_key,
            expected_frames=info.get("frames"),
            tint=tint,
            scale_mult=1,
        )
        entry = {
            "right": right,
            "left": left,
            "hold": info["hold"],
            "loop": info.get("loop", True),
        }
        if include_enrage:
            enrage_right, enrage_left = load_animation(
                path,
                char_key=char_key,
                expected_frames=info.get("frames"),
                tint=tint,
                scale_mult=config.ENRAGE_SCALE_MULT,
            )
            entry["enrage_right"] = enrage_right
            entry["enrage_left"] = enrage_left
            entry["enrage_flash_right"] = _tint_frames(enrage_right, config.ENRAGE_TINT_COLOR)
            entry["enrage_flash_left"] = _tint_frames(enrage_left, config.ENRAGE_TINT_COLOR)
        animations[name] = entry
    return animations


def load_background(filename=config.BACKGROUND_FILE):
    """讀背景圖，回傳一張剛好是內部解析度大小的 Surface。只在迴圈前呼叫一次。"""
    size = (config.INTERNAL_WIDTH, config.INTERNAL_HEIGHT)
    path = os.path.join(BASE_DIR, config.BACKGROUND_DIR, filename)
    try:
        image = pygame.image.load(path).convert()   # 背景不需要透明，用 convert 比較快
    except (pygame.error, FileNotFoundError):
        print(f"[素材] 找不到或讀不到背景：{path}，改用純色背景")
        fallback = pygame.Surface(size)
        fallback.fill(config.BACKGROUND_COLOR)
        return fallback

    if image.get_size() != size:
        w, h = image.get_size()
        if w * config.INTERNAL_HEIGHT != h * config.INTERNAL_WIDTH:
            print(f"[素材] 背景 {w}x{h} 不是 16:9，縮放後會變形，建議請組員重新裁切")
        image = pygame.transform.scale(image, size)   # 只在載入時縮放一次
    return image

def load_shield():
    """載入盾牌特效橫向 3 格，回傳 (朝右格串列, 朝左格串列) 或 None。"""
    fw, fh = config.SHIELD_FRAME
    scale = config.SHIELD_SCALE
    path = os.path.join(BASE_DIR, config.SHIELD_FILE)
    try:
        sheet = pygame.image.load(path).convert_alpha()
    except (pygame.error, FileNotFoundError):
        print(f"[素材] 找不到或讀不到盾牌：{path}")
        return None

    count = sheet.get_width() // fw
    if count == 0 or sheet.get_height() < fh:
        print(f"[素材] 盾牌尺寸不符（至少 {fw}x{fh}）：{path}")
        return None

    right, left = [], []
    for i in range(min(count, 3)):
        frame = sheet.subsurface(pygame.Rect(i * fw, 0, fw, fh))
        big = pygame.transform.scale(frame, (fw * scale, fh * scale))
        right.append(big)
        left.append(pygame.transform.flip(big, True, False))
    return right, left


def load_shop_merchant():
    """載入商店商人圖並預先產生呼吸上下浮動影格（含固定櫃檯與綠色藥水遮罩），失敗回傳 None。"""
    path = os.path.join(BASE_DIR, config.SHOP_MERCHANT_FILE)
    try:
        raw = pygame.image.load(path).convert_alpha()
    except (pygame.error, FileNotFoundError):
        print(f"[素材] 找不到或讀不到商人圖片：{path}")
        return None

    bbox = raw.get_bounding_rect(min_alpha=128)
    if bbox.w <= 0 or bbox.h <= 0:
        return None
    cropped = raw.subsurface(bbox)
    scale = 248 / cropped.get_height()
    scaled = pygame.transform.smoothscale(
        cropped, (round(cropped.get_width() * scale), round(cropped.get_height() * scale))
    )

    # 預先製作固定在螢幕座標上的櫃檯後緣與綠色藥水瓶頸／瓶塞遮罩
    mask = pygame.Surface((config.INTERNAL_WIDTH, config.INTERNAL_HEIGHT), pygame.SRCALPHA)
    counter_poly = [(0, 392), (108, 372), (440, 312), (960, 218), (960, 540), (0, 540)]
    green_cork_poly = [
        (220, 336), (232, 336), (232, 343), (235, 343), (235, 349), (232, 349),
        (232, 358), (219, 358), (219, 349), (217, 349), (217, 343), (220, 343),
    ]
    pygame.draw.polygon(mask, (255, 255, 255, 255), counter_poly)
    pygame.draw.polygon(mask, (255, 255, 255, 255), green_cork_poly)

    # 只裁切商人可見區塊來節省記憶體；呼吸時商人上下移動，但櫃檯與藥水遮罩保持固定
    crop_rect = pygame.Rect(185, 160, 215, 220)
    frames = {}
    for dy in range(-3, 4):
        layer = pygame.Surface((config.INTERNAL_WIDTH, config.INTERNAL_HEIGHT), pygame.SRCALPHA)
        layer.blit(scaled, scaled.get_rect(midtop=(286, 170 + dy)))
        layer.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_SUB)
        frames[dy] = layer.subsurface(crop_rect).copy()

    return {"pos": crop_rect.topleft, "frames": frames}


def load_shop_sign():
    """載入商店招牌圖並等比縮放至適合上方置中的大小，失敗回傳 None。"""
    path = os.path.join(BASE_DIR, config.SHOP_SIGN_FILE)
    try:
        raw = pygame.image.load(path).convert_alpha()
    except (pygame.error, FileNotFoundError):
        print(f"[素材] 找不到或讀不到商店招牌：{path}")
        return None

    bbox = raw.get_bounding_rect(min_alpha=128)
    if bbox.w <= 0 or bbox.h <= 0:
        return None
    cropped = raw.subsurface(bbox)
    target_w = 304
    target_h = round(target_w * cropped.get_height() / cropped.get_width())
    return pygame.transform.smoothscale(cropped, (target_w, target_h))


def load_shop_panel():
    """載入商店右側 UI 面板圖並等比縮放至適合畫面右側的大小，失敗回傳 None。"""
    path = os.path.join(BASE_DIR, config.SHOP_PANEL_FILE)
    try:
        raw = pygame.image.load(path).convert_alpha()
    except (pygame.error, FileNotFoundError):
        print(f"[素材] 找不到或讀不到商店面板：{path}")
        return None

    bbox = raw.get_bounding_rect(min_alpha=128)
    if bbox.w <= 0 or bbox.h <= 0:
        return None
    cropped = raw.subsurface(bbox)
    target_h = 382
    target_w = round(target_h * cropped.get_width() / cropped.get_height())
    return pygame.transform.smoothscale(cropped, (target_w, target_h))


def load_shop_item_icons():
    """載入所有商店商品圖示（以最近鄰縮放保持像素銳利），回傳 {item_id: Surface}。"""
    icons = {}
    for item in config.SHOP_ITEMS:
        icon_path = item.get("icon")
        if not icon_path:
            continue
        path = os.path.join(BASE_DIR, icon_path)
        try:
            raw = pygame.image.load(path).convert_alpha()
        except (pygame.error, FileNotFoundError):
            print(f"[素材] 找不到或讀不到商品圖示：{path}")
            continue
        icons[item["id"]] = raw
    return icons


def _load_ui_icon(rel_path, size=(44, 44)):
    """載入 UI 圖示並縮放至指定大小，失敗回傳 None。"""
    path = os.path.join(BASE_DIR, rel_path)
    try:
        raw = pygame.image.load(path).convert_alpha()
    except (pygame.error, FileNotFoundError):
        return None
    return pygame.transform.smoothscale(raw, size)


def load_settings_icon(size=(44, 44)):
    """載入主畫面右上角設定齒輪圖示，失敗回傳 None。"""
    return _load_ui_icon(config.SETTINGS_ICON_FILE, size)


def load_inventory_icon(size=(44, 44)):
    """載入主畫面右上角背包圖示，失敗回傳 None。"""
    return _load_ui_icon(config.INVENTORY_ICON_FILE, size)