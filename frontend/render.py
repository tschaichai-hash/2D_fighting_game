"""繪圖：只「讀」狀態，不改狀態。"""
import math
import pygame
import config
from core import step
from core.chars import char_of, hitbox_size, size_mult

BAR_W = 360
HP_COLOR = (70, 200, 90)
HP_LOW_COLOR = (220, 70, 60)
HP_ENRAGE_COLOR = (235, 45, 55)
ENERGY_COLOR = (70, 140, 255)
DOT_COLOR = (255, 150, 40)


def draw_background(canvas, background):
    """最先畫。背景已經是內部解析度大小，直接貼在左上角就鋪滿。"""
    canvas.blit(background, (0, 0))


def draw_fighter(canvas, animations, fighter, frame_count=0):
    # 動作名稱找不到時退回待機，避免程式崩潰
    anim = animations.get(fighter.action) or animations["idle"]

    facing_left = fighter.facing == config.FACING_LEFT
    if fighter.enraged:
        flash_on = (frame_count // config.ENRAGE_FLASH_INTERVAL) % 2 == 0 and fighter.action != "death"
        if flash_on:
            key = "enrage_flash_left" if facing_left else "enrage_flash_right"
        else:
            key = "enrage_left" if facing_left else "enrage_right"
        frames = anim.get(key) or (anim["left"] if facing_left else anim["right"])
    elif fighter.invincible_frames > 0:
        flash_on = (frame_count // config.INVINCIBLE_FLASH_INTERVAL) % 2 == 0 and fighter.action != "death"
        if flash_on:
            key = "inv_flash_left" if facing_left else "inv_flash_right"
            frames = anim.get(key) or (anim["left"] if facing_left else anim["right"])
        else:
            frames = anim["left"] if facing_left else anim["right"]
    else:
        frames = anim["left"] if facing_left else anim["right"]

    # 第幾格：(動作幀數 // 每格停幾幀)；會循環的動作 % 總格數，不循環的停在最後一格
    index = fighter.action_frame // anim["hold"]
    index = index % len(frames) if anim["loop"] else min(index, len(frames) - 1)
    image = frames[index]

    cfg = char_of(fighter)
    frame_size = cfg["frame_size"]
    scale = cfg["scale"] * size_mult(fighter)
    anchor_x, anchor_y = cfg["anchor"]
    if facing_left:
        anchor_x = frame_size - 1 - anchor_x

    hb_w, hb_h = hitbox_size(fighter)
    center_x = fighter.x + hb_w // 2
    foot_y = fighter.y + hb_h

    # blit 要的是「左上角」：把圖上的錨點對到 (center_x, foot_y)
    draw_x = center_x - anchor_x * scale
    draw_y = foot_y - anchor_y * scale
    canvas.blit(image, (draw_x, draw_y))


_PROJECTILE_CACHE: dict[tuple[str, int, int], list[pygame.Surface]] = {}


def _get_projectile_frames(cfg):
    path = cfg.get("sprite")
    if not path:
        return None
    w, h = cfg["length"], cfg["height"]
    key = (path, w, h)
    if key in _PROJECTILE_CACHE:
        return _PROJECTILE_CACHE[key]
    try:
        sheet = pygame.image.load(path).convert_alpha()
    except (pygame.error, FileNotFoundError):
        return None
    fw, fh = cfg.get("frame_size", (sheet.get_height(), sheet.get_height()))
    count = min(cfg.get("frames", sheet.get_width() // fw), sheet.get_width() // fw)
    scale = max(w / max(1, fw), h / max(1, fh)) * 2.2
    dw, dh = max(1, int(fw * scale)), max(1, int(fh * scale))
    frames = []
    for i in range(max(1, count)):
        sub = sheet.subsurface(pygame.Rect(i * fw, 0, fw, fh))
        frames.append(pygame.transform.scale(sub, (dw, dh)))
    _PROJECTILE_CACHE[key] = frames
    return frames


def draw_projectile(canvas, fighters, proj, frame_count=0):
    """依技能設定繪製飛行道具（支援 sprite、arrow 與 wave）。"""
    cfg = step.projectile_config(fighters, proj)
    x, y = proj.x, proj.y
    w, h = cfg["length"], cfg["height"]
    color = cfg.get("color", (235, 225, 190))
    style = cfg.get("style", "arrow")

    frames = _get_projectile_frames(cfg)
    if frames:
        img = frames[(frame_count // 4) % len(frames)]
        if proj.direction == config.FACING_LEFT:
            img = pygame.transform.flip(img, True, False)
        canvas.blit(img, img.get_rect(center=(x + w // 2, y)))
        return

    if style == "wave":
        rect = pygame.Rect(x, y - h // 2, w, h)
        pygame.draw.ellipse(canvas, color, rect)
        pygame.draw.ellipse(canvas, cfg.get("edge_color", (255, 180, 195)), rect, 2)
        return

    # 預設為 arrow
    pygame.draw.rect(canvas, color, (x, y - 2, w, 4))
    if proj.direction == config.FACING_RIGHT:
        head = [(x + w + 8, y), (x + w - 8, y - 7), (x + w - 8, y + 7)]
    else:
        head = [(x - 8, y), (x + 8, y - 7), (x + 8, y + 7)]
    pygame.draw.polygon(canvas, color, head)


def draw_potion(canvas, potion):
    """繪製恢復藥水瓶（瓶身、藥水液體、瓶塞與十字標誌）。"""
    x, y = potion.x, potion.y
    w, h = config.POTION_SIZE

    # 瓶塞與瓶頸
    neck_w = max(8, w // 2)
    neck_x = x + (w - neck_w) // 2
    pygame.draw.rect(canvas, (180, 130, 80), (neck_x + 2, y, neck_w - 4, 4))
    pygame.draw.rect(canvas, (210, 235, 245), (neck_x, y + 4, neck_w, 5))

    # 瓶身底色與綠色恢復藥水
    body_rect = pygame.Rect(x, y + 8, w, h - 8)
    pygame.draw.rect(canvas, (30, 65, 45), body_rect, border_radius=6)
    liquid_rect = pygame.Rect(x + 2, y + 12, w - 4, h - 14)
    pygame.draw.rect(canvas, config.POTION_COLOR, liquid_rect, border_radius=5)
    pygame.draw.rect(canvas, (220, 250, 230), body_rect, 2, border_radius=6)

    # 白色醫療十字
    cx = x + w // 2
    cy = y + 8 + (h - 8) // 2
    pygame.draw.rect(canvas, (255, 255, 255), (cx - 5, cy - 2, 10, 4))
    pygame.draw.rect(canvas, (255, 255, 255), (cx - 2, cy - 5, 4, 10))


def _star_polygon_points(cx, cy, outer_r, inner_r):
    """回傳五角星的 10 個頂點座標。"""
    pts = []
    for i in range(10):
        angle = -math.pi / 2 + i * (math.pi / 5)
        r = outer_r if i % 2 == 0 else inner_r
        pts.append((round(cx + math.cos(angle) * r), round(cy + math.sin(angle) * r)))
    return pts


def draw_star(canvas, star, frame_count=0):
    """繪製無敵星星道具（大小與藥水相同 26x32，含金色五角星、外框與閃爍高光）。"""
    x, y = star.x, star.y
    w, h = config.STAR_SIZE
    cx = x + w // 2
    cy = y + h // 2

    pulse = (frame_count // config.INVINCIBLE_FLASH_INTERVAL) % 2 == 0
    outer_r = min(w, h) // 2
    inner_r = max(4, outer_r * 45 // 100)

    pts = _star_polygon_points(cx, cy, outer_r, inner_r)
    fill_color = (255, 245, 130) if pulse else config.STAR_COLOR
    border_color = (255, 255, 255) if pulse else (210, 145, 20)
    pygame.draw.polygon(canvas, fill_color, pts)
    pygame.draw.polygon(canvas, border_color, pts, 2)

    # 星星雙眼小點綴（經典無敵星星風格）
    pygame.draw.rect(canvas, (40, 30, 10), (cx - 4, cy - 3, 2, 5))
    pygame.draw.rect(canvas, (40, 30, 10), (cx + 2, cy - 3, 2, 5))


# ---------------------------------------------------------------- 除錯框（F1）
def draw_hitbox(canvas, fighter):
    if fighter.action == "death":  # 倒地後不會再被打到，不畫框
        return
    pygame.draw.rect(canvas, config.HITBOX_COLOR, step.body_rect(fighter), 1)


def draw_attack_hitbox(canvas, fighter):
    box = step.attack_hitbox(fighter)
    if box is not None:
        pygame.draw.rect(canvas, config.ATTACK_BOX_COLOR, box, 2)


def draw_projectile_hitbox(canvas, fighters, proj):
    cfg = step.projectile_config(fighters, proj)
    pygame.draw.rect(canvas, config.ATTACK_BOX_COLOR, step.projectile_rect(proj, cfg), 1)


def draw_potion_hitbox(canvas, potion):
    pygame.draw.rect(canvas, config.POTION_COLOR, step.potion_rect(potion), 1)


def draw_star_hitbox(canvas, star):
    pygame.draw.rect(canvas, config.STAR_COLOR, step.star_rect(star), 1)


# ---------------------------------------------------------------- HUD
def _bar(canvas, x, y, w, h, ratio, color, from_right=False):
    ratio = max(0.0, min(1.0, ratio))
    pygame.draw.rect(canvas, (35, 35, 40), (x, y, w, h))
    fill_w = int(w * ratio)
    fx = x + (w - fill_w) if from_right else x
    pygame.draw.rect(canvas, color, (fx, y, fill_w, h))
    pygame.draw.rect(canvas, (230, 230, 230), (x, y, w, h), 1)


def _text(canvas, font, text, pos, color=(240, 240, 240)):
    canvas.blit(font.render(text, True, color), pos)


def _draw_skill_boxes(canvas, font, fighter, x, y, labels):
    cfg = char_of(fighter)
    skill_order = cfg["skill_order"]
    skills = cfg["skills"]
    uses_energy = cfg["uses_energy"]

    box_w, box_h = 68, 52
    for k, name in enumerate(skill_order):
        spec = skills[name]
        bx = x + k * (box_w + 8)
        total = max(1, round(spec["cooldown"] * config.FPS))
        cd = fighter.cooldowns[k]
        enough = (not uses_energy) or (fighter.energy >= spec["cost"])
        ready = cd == 0 and enough

        pygame.draw.rect(canvas, (50, 95, 55) if ready else (45, 45, 52), (bx, y, box_w, box_h))
        if cd > 0:  # 冷卻遮罩：由上往下慢慢縮短
            pygame.draw.rect(canvas, (15, 15, 20), (bx, y, box_w, int(box_h * cd / total)))
        border = (120, 230, 130) if ready else ((255, 170, 60) if cd == 0 else (110, 110, 120))
        pygame.draw.rect(canvas, border, (bx, y, box_w, box_h), 2)

        label = labels[k] if k < len(labels) else str(k + 1)
        _text(canvas, font, label, (bx + 6, y + 5))
        if uses_energy:
            _text(canvas, font, str(spec["cost"]), (bx + 6, y + box_h - 18), (150, 190, 255))
        if cd > 0:
            seconds = (cd + config.FPS - 1) // config.FPS  # 進位成整數秒
            _text(canvas, font, str(seconds), (bx + box_w - 16, y + box_h - 18), (255, 220, 120))


def _draw_enrage_marker(canvas, x, y, w, h, ratio, from_right, enraged, frame_count):
    """在 Boss 血條上繪製狂暴觸發門檻刻度線與菱形警示符號，狂暴後外框同步紅光閃爍。"""
    mx = x + int(w * (1.0 - ratio)) if from_right else x + int(w * ratio)
    flash = enraged and ((frame_count // config.ENRAGE_FLASH_INTERVAL) % 2 == 0)
    marker_color = (255, 70, 70) if flash else (255, 210, 60)

    # 狂暴時血條外框加粗閃爍紅框
    if enraged:
        border_color = (255, 80, 80) if flash else (200, 40, 40)
        pygame.draw.rect(canvas, border_color, (x - 2, y - 2, w + 4, h + 4), 2)

    # 門檻垂直刻度線
    pygame.draw.line(canvas, marker_color, (mx, y - 3), (mx, y + h + 3), 2)
    # 上方菱形符號 (◆)
    cy = y - 7
    diamond = [(mx, cy - 5), (mx + 5, cy), (mx, cy + 5), (mx - 5, cy)]
    pygame.draw.polygon(canvas, marker_color, diamond)
    pygame.draw.polygon(canvas, (30, 15, 15), diamond, 1)


def _draw_enrage_badge(canvas, font, x, y, frame_count):
    """在狂暴 Boss 血條下方繪製閃爍的 [!! ENRAGED !!] 圖示與標籤。"""
    flash = (frame_count // config.ENRAGE_FLASH_INTERVAL) % 2 == 0
    bg_color = (185, 25, 35) if flash else (95, 15, 22)
    border_color = (255, 220, 90) if flash else (235, 80, 80)
    text_color = (255, 245, 180) if flash else (255, 180, 180)

    label = "!! ENRAGED (2x SIZE / 1.5x DMG) !!"
    surf = font.render(label, True, text_color)
    pad_x, pad_y = 10, 3
    badge_rect = pygame.Rect(x, y, surf.get_width() + pad_x * 2 + 14, surf.get_height() + pad_y * 2)
    pygame.draw.rect(canvas, bg_color, badge_rect, border_radius=5)
    pygame.draw.rect(canvas, border_color, badge_rect, 2, border_radius=5)

    # 左側狂暴菱形符號
    cx = badge_rect.x + 11
    cy = badge_rect.centery
    diamond = [(cx, cy - 5), (cx + 5, cy), (cx, cy + 5), (cx - 5, cy)]
    pygame.draw.polygon(canvas, border_color, diamond)
    canvas.blit(surf, (badge_rect.x + 20, badge_rect.y + pad_y))


def draw_hud(canvas, font, state, skill_labels):
    diff_info = config.DIFFICULTIES.get(state.difficulty, {})
    diff_name = diff_info.get("name", str(state.difficulty).upper())

    for i, f in enumerate(state.fighters):
        cfg = char_of(f)
        right = i == 1
        x = config.INTERNAL_WIDTH - 20 - BAR_W if right else 20
        hp_ratio = f.health / max(1, f.max_health)
        if f.enraged:
            bar_color = (255, 85, 85) if (state.frame // config.ENRAGE_FLASH_INTERVAL) % 2 == 0 else HP_ENRAGE_COLOR
        elif f.invincible_frames > 0:
            bar_color = (255, 235, 95) if (state.frame // config.INVINCIBLE_FLASH_INTERVAL) % 2 == 0 else (235, 185, 40)
        else:
            bar_color = HP_LOW_COLOR if hp_ratio < 0.3 else HP_COLOR
        _bar(canvas, x, 20, BAR_W, 22, hp_ratio, bar_color, right)

        if i == state.ai_index:
            threshold = step.enrage_threshold(diff_info, f.max_health)
            if threshold > 0:
                _draw_enrage_marker(
                    canvas, x, 20, BAR_W, 22,
                    threshold / max(1, f.max_health),
                    right, f.enraged, state.frame,
                )

        if cfg["uses_energy"] and cfg["max_energy"] > 0:
            en_ratio = f.energy / cfg["max_energy"]
            _bar(canvas, x, 46, BAR_W, 12, en_ratio, ENERGY_COLOR, right)
            status_text = f"P{i + 1} ({f.character})  HP {f.health}/{f.max_health}  EN {f.energy}"
        else:
            enrage_tag = "  <ENRAGED!>" if f.enraged else ""
            status_text = f"BOSS ({cfg.get('display_name', f.character)})  HP {f.health}/{f.max_health}  [{diff_name}]{enrage_tag}"

        _text(canvas, font, status_text, (x, 64))
        if f.dot_frames_left > 0:
            _text(canvas, font, "DOT", (x + BAR_W - 34 if right else x + 260, 64), DOT_COLOR)
        if f.potion_cooldown > 0:
            cd_sec = (f.potion_cooldown + config.FPS - 1) // config.FPS
            _text(canvas, font, f"POTION CD: {cd_sec}s", (x + 250, 64), (130, 225, 160))
        if f.enraged:
            _draw_enrage_badge(canvas, font, x, 86, state.frame)

        if i != state.ai_index:
            count = len(cfg["skill_order"])
            boxes_w = count * 52 + max(0, count - 1) * 8
            row_labels = skill_labels[i] if i < len(skill_labels) else tuple(str(n + 1) for n in range(count))
            _draw_skill_boxes(canvas, font, f, x + BAR_W - boxes_w if right else x, 88, row_labels)

    _text(
        canvas,
        font,
        "Move: A/D | Jump: Space | Skills: 1/2/3 | Block: Hold away while hit",
        (20, 498),
        (200, 200, 210),
    )
    _text(
        canvas,
        font,
        "F1: hitbox | F2: ground line | F3: mute | M / ESC: menu | R: restart",
        (20, 516),
        (200, 200, 210),
    )


def draw_ko(canvas, font_big, font, state, match_summary=None):
    if any(f.action == "death" for f in state.fighters):
        player_idx = 1 - state.ai_index
        boss_idx = state.ai_index
        p1_dead = state.fighters[player_idx].action == "death"
        boss_dead = state.fighters[boss_idx].action == "death"
        if boss_dead and not p1_dead:
            title_text, title_color = "VICTORY!", (115, 240, 145)
        elif p1_dead and not boss_dead:
            title_text, title_color = "DEFEAT", (245, 95, 95)
        else:
            title_text, title_color = "KO", (255, 230, 90)

        ko = font_big.render(title_text, True, title_color)
        canvas.blit(ko, ko.get_rect(center=(config.INTERNAL_WIDTH // 2, 215)))

        if match_summary:
            summary_surf = font.render(match_summary, True, (255, 230, 120))
            canvas.blit(summary_surf, summary_surf.get_rect(center=(config.INTERNAL_WIDTH // 2, 260)))

        hint = font.render("press R to restart  |  press M or ESC for difficulty menu", True, (240, 240, 240))
        canvas.blit(hint, hint.get_rect(center=(config.INTERNAL_WIDTH // 2, 290 if match_summary else 270)))


def draw_countdown(canvas, font_countdown, countdown_frames):
    """開戰前在畫面中央顯示白色的 3、2、1 倒數。"""
    if countdown_frames <= 0:
        return
    number = (countdown_frames + config.FPS - 1) // config.FPS
    text = str(number)
    center = (config.INTERNAL_WIDTH // 2, config.INTERNAL_HEIGHT // 2 - 20)
    # 深色微陰影讓白色數字在淺色背景上也清晰醒目
    shadow = font_countdown.render(text, True, (20, 20, 30))
    canvas.blit(shadow, shadow.get_rect(center=(center[0] + 6, center[1] + 6)))
    surf = font_countdown.render(text, True, (255, 255, 255))
    canvas.blit(surf, surf.get_rect(center=center))


# ---------------------------------------------------------------- 難度選單
DIFF_COLORS = {
    "easy":    (90, 200, 120),
    "normal":  (90, 165, 255),
    "hard":    (245, 165, 65),
    "extreme": (235, 75, 75),
}


def get_menu_option_rects():
    """回傳每個難度選項按鈕的 (difficulty_key, pygame.Rect) 串列，供繪圖與滑鼠點擊共用。"""
    btn_w, btn_h = 380, 54
    gap = 14
    count = len(config.DIFFICULTY_ORDER)
    total_h = count * btn_h + max(0, count - 1) * gap
    start_y = (config.INTERNAL_HEIGHT - total_h) // 2 + 75      # 往下挪一點，上方留位置給關卡名稱與 Boss 名稱
    x = (config.INTERNAL_WIDTH - btn_w) // 2

    rects = []
    for i, key in enumerate(config.DIFFICULTY_ORDER):
        y = start_y + i * (btn_h + gap)
        rects.append((key, pygame.Rect(x, y, btn_w, btn_h)))
    return rects


def get_player_bar_rect():
    """左上角玩家資訊卡的點擊範圍（點擊可切換／新增玩家）。"""
    return pygame.Rect(12, 10, 246, 48)


def get_shop_hut_rect():
    """大地圖下方 SHOP 小屋與標籤的點擊範圍。"""
    return pygame.Rect(495, 355, 115, 122)


def get_shop_item_rects():
    """商店介面 6 個商品格（2 排 x 3 欄）的 pygame.Rect 串列。"""
    slot_w, slot_h, gap_x, gap_y = 216, 124, 18, 14
    total_w = 3 * slot_w + 2 * gap_x
    x0 = (config.INTERNAL_WIDTH - total_w) // 2
    y0 = 164
    rects = []
    for i in range(6):
        col = i % 3
        row = i // 3
        rects.append(pygame.Rect(x0 + col * (slot_w + gap_x), y0 + row * (slot_h + gap_y), slot_w, slot_h))
    return rects


def get_player_option_rects(players):
    """回傳玩家選擇清單中每個玩家按鈕的 (player_name, pygame.Rect)。"""
    cx = config.INTERNAL_WIDTH // 2
    btn_w, btn_h, gap = 360, 36, 8
    x = cx - btn_w // 2
    start_y = 228
    return [(name, pygame.Rect(x, start_y + i * (btn_h + gap), btn_w, btn_h))
            for i, name in enumerate(players[:5])]


def _dim_overlay(canvas, alpha=205):
    overlay = pygame.Surface((config.INTERNAL_WIDTH, config.INTERNAL_HEIGHT), pygame.SRCALPHA)
    overlay.fill((10, 12, 18, alpha))
    canvas.blit(overlay, (0, 0))


def _draw_player_bar(canvas, font_small, player_name, wins=None, losses=None, coins=None):
    """左上角精簡玩家資訊卡（點擊或按 P 切換／新增玩家）。"""
    bar_rect = get_player_bar_rect()
    bar_surf = pygame.Surface(bar_rect.size, pygame.SRCALPHA)
    bar_surf.fill((20, 24, 36, 205))
    canvas.blit(bar_surf, bar_rect.topleft)
    pygame.draw.rect(canvas, (95, 115, 155), bar_rect, 1, border_radius=8)

    p_label = player_name if player_name else "(None)"
    p_surf = font_small.render(p_label, True, (130, 225, 255))
    canvas.blit(p_surf, (bar_rect.x + 10, bar_rect.y + 6))

    switch_surf = font_small.render("[P: Switch]", True, (180, 185, 205))
    canvas.blit(switch_surf, (bar_rect.right - switch_surf.get_width() - 10, bar_rect.y + 6))

    if wins is not None:
        wl_surf = font_small.render(f"W:{wins}  L:{losses}", True, (205, 210, 225))
        canvas.blit(wl_surf, (bar_rect.x + 10, bar_rect.y + 26))

    if coins is not None:
        coin_surf = font_small.render(f"{coins} G", True, (255, 225, 90))
        canvas.blit(coin_surf, (bar_rect.right - coin_surf.get_width() - 10, bar_rect.y + 26))


def _boss_display_name(boss_name):
    return config.CHARACTERS.get(boss_name, {}).get("display_name", boss_name or "???")


# ---------------------------------------------------------------- 關卡選擇（大地圖）
# 三個關卡對應 bg_menu.jpg 上的三個圓形平台：(中心 x, 腳底 y, 面向)
STAGE_MAP_SPOTS = (
    (154, 398, "right"),   # STAGE 1：左下荒漠石台（Blood Monster）
    (786, 324, "left"),    # STAGE 2：右下水上木台（Demon）
    (480, 202, "left"),    # STAGE 3：上方大樹石陣（Skeleton Knight）
)


def make_boss_preview(animations, max_size, facing="left"):
    """從 Boss 待機動畫裁掉透明邊並等比縮放，回傳動畫格串列供大地圖播放。失敗回傳 None。"""
    try:
        frames = animations["idle"][facing]
    except (KeyError, IndexError, TypeError):
        return None
    if not frames:
        return None

    bboxes = [f.get_bounding_rect() for f in frames]
    non_empty = [b for b in bboxes if b.w > 0 and b.h > 0]
    if not non_empty:
        return None
    union = non_empty[0].unionall(non_empty[1:])
    scale = min(max_size[0] / union.w, max_size[1] / union.h)
    size = (max(1, int(union.w * scale)), max(1, int(union.h * scale)))
    return [pygame.transform.scale(f.subsurface(union), size) for f in frames]


def get_stage_card_rects():
    """回傳大地圖上每個 Boss 區域（角色＋銘牌）的點擊範圍，供滑鼠懸停與點擊共用。"""
    rects = []
    for i in range(len(config.STAGES)):
        cx, foot_y, _ = STAGE_MAP_SPOTS[i] if i < len(STAGE_MAP_SPOTS) else (180 + i * 300, 300, "left")
        rects.append(pygame.Rect(cx - 100, foot_y - 100, 200, 154))
    return rects


def _draw_lock(canvas, center, color):
    cx, cy = center
    body = pygame.Rect(0, 0, 44, 34)
    body.midtop = (cx, cy - 4)
    pygame.draw.arc(canvas, color, pygame.Rect(cx - 15, cy - 30, 30, 36), 0, 3.1416, 5)
    pygame.draw.line(canvas, color, (cx - 14, cy - 12), (cx - 14, cy - 2), 5)
    pygame.draw.line(canvas, color, (cx + 13, cy - 12), (cx + 13, cy - 2), 5)
    pygame.draw.rect(canvas, color, body, border_radius=5)
    pygame.draw.circle(canvas, (24, 26, 36), (cx, cy + 11), 5)


def draw_stage_menu(canvas, font_title, font_option, font_small, selected_index, player_name,
                    wins, losses, best_times, boss_previews, coins=None):
    """闖關模式的大地圖關卡選擇畫面：將三隻 Boss 放置在背景的三個區塊平台上。"""
    _draw_player_bar(canvas, font_small, player_name, wins, losses, coins=coins)
    cx = config.INTERNAL_WIDTH // 2
    ticks = pygame.time.get_ticks()

    for i, (stage, rect) in enumerate(zip(config.STAGES, get_stage_card_rects())):
        boss = stage.get("boss")
        is_selected = (i == selected_index)
        playable = boss is not None
        spot_x, foot_y, _ = STAGE_MAP_SPOTS[i] if i < len(STAGE_MAP_SPOTS) else (rect.centerx, rect.bottom - 52, "left")

        # 1. 腳底陰影與選中光環
        shadow_surf = pygame.Surface((96, 26), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow_surf, (0, 0, 0, 115), (4, 4, 88, 18))
        canvas.blit(shadow_surf, shadow_surf.get_rect(center=(spot_x, foot_y)))
        if is_selected:
            pulse = 2 + int(2 * math.sin(ticks / 180))
            ring_rect = pygame.Rect(0, 0, 104 + pulse * 2, 28 + pulse)
            ring_rect.center = (spot_x, foot_y)
            pygame.draw.ellipse(canvas, (255, 225, 100), ring_rect, 3)

        # 2. Boss 待機動畫（或未開放鎖頭）
        top_y = foot_y - 72
        if not playable:
            _draw_lock(canvas, (spot_x, foot_y - 34), (170, 175, 190))
        else:
            preview = boss_previews.get(boss) if boss_previews else None
            if isinstance(preview, list) and preview:
                img = preview[(ticks // 140) % len(preview)]
            else:
                img = preview
            if img is not None:
                img_rect = img.get_rect(midbottom=(spot_x, foot_y))
                canvas.blit(img, img_rect)
                top_y = img_rect.top

        # 3. 選中時頭頂浮動小箭頭
        if is_selected:
            bob = int(4 * math.sin(ticks / 160))
            ay = top_y - 8 + bob
            pts = [(spot_x, ay), (spot_x - 8, ay - 10), (spot_x + 8, ay - 10)]
            pygame.draw.polygon(canvas, (255, 225, 100), pts)
            pygame.draw.polygon(canvas, (40, 30, 10), pts, 2)

        # 4. 平台下方精簡銘牌（關卡＋Boss 名稱＋4 格通關進度）
        plate = pygame.Rect(0, 0, 200, 46)
        plate.midtop = (spot_x, foot_y + 8)
        plate_surf = pygame.Surface(plate.size, pygame.SRCALPHA)
        plate_surf.fill((20, 24, 36, 220 if is_selected else 185))
        canvas.blit(plate_surf, plate.topleft)
        border = (255, 225, 100) if is_selected else (90, 95, 115)
        pygame.draw.rect(canvas, border, plate, 2 if is_selected else 1, border_radius=8)

        stage_label = stage.get("name", f"STAGE {i + 1}")
        if playable:
            title_txt = f"{stage_label}: {_boss_display_name(boss)}"
            title_col = (255, 225, 100) if is_selected else (235, 238, 245)
        else:
            title_txt = f"{stage_label}: COMING SOON"
            title_col = (150, 155, 170)
        name_surf = font_small.render(title_txt, True, title_col)
        canvas.blit(name_surf, name_surf.get_rect(center=(plate.centerx, plate.y + 14)))

        if playable:
            cleared = [(boss, d) in best_times for d in config.DIFFICULTY_ORDER]
            dot_w, dot_h, gap = 24, 7, 5
            total = len(cleared) * dot_w + (len(cleared) - 1) * gap
            dx = plate.centerx - total // 2 - 14
            for k, (diff, done) in enumerate(zip(config.DIFFICULTY_ORDER, cleared)):
                color = DIFF_COLORS.get(diff, (200, 200, 200)) if done else (60, 64, 80)
                pygame.draw.rect(canvas, color, (dx + k * (dot_w + gap), plate.y + 30, dot_w, dot_h), border_radius=2)
            n = sum(cleared)
            cnt_col = (115, 240, 145) if n == len(cleared) else (200, 205, 220)
            cnt_surf = font_small.render(f"{n}/{len(cleared)}", True, cnt_col)
            canvas.blit(cnt_surf, (dx + total + 6, plate.y + 26))

    # 地圖下方 SHOP 小屋的可點擊標籤（滑鼠懸停會高亮）
    hut = get_shop_hut_rect()
    shop_hovered = hut.collidepoint(pygame.mouse.get_pos())
    shop_badge = pygame.Rect(0, 0, 82, 24)
    shop_badge.midbottom = (hut.centerx, hut.bottom - 2)
    badge_surf = pygame.Surface(shop_badge.size, pygame.SRCALPHA)
    badge_surf.fill((60, 44, 18, 235) if shop_hovered else (32, 24, 14, 210))
    canvas.blit(badge_surf, shop_badge.topleft)
    pygame.draw.rect(canvas, (255, 240, 140) if shop_hovered else (255, 215, 90), shop_badge, 2, border_radius=6)
    shop_txt = font_small.render("SHOP", True, (255, 245, 160) if shop_hovered else (255, 225, 100))
    canvas.blit(shop_txt, shop_txt.get_rect(center=shop_badge.center))

    # 底部操作提示條
    hint_rect = pygame.Rect(0, 0, 620, 26)
    hint_rect.midbottom = (cx, config.INTERNAL_HEIGHT - 8)
    hint_bg = pygame.Surface(hint_rect.size, pygame.SRCALPHA)
    hint_bg.fill((16, 18, 28, 175))
    canvas.blit(hint_bg, hint_rect.topleft)
    hint = font_small.render("A/D: Stage  |  Enter/Click: Enter  |  Click SHOP: Store  |  ESC: Quit",
                             True, (220, 225, 235))
    canvas.blit(hint, hint.get_rect(center=hint_rect.center))


# ---------------------------------------------------------------- 難度選擇（某一關內）
def draw_difficulty_menu(canvas, font_title, font_option, font_small, selected_index, stage_index,
                         unlocked_count, best_times, player_name=None, wins=None, losses=None, coins=None):
    """某一關的難度選單。前 unlocked_count 個難度可以玩，其餘顯示 LOCKED。"""
    _dim_overlay(canvas, 135)
    _draw_player_bar(canvas, font_small, player_name, wins, losses, coins=coins)
    cx = config.INTERNAL_WIDTH // 2
    stage = config.STAGES[stage_index]
    boss = stage.get("boss")

    panel_rect = pygame.Rect(0, 0, 480, 450)
    panel_rect.center = (cx, config.INTERNAL_HEIGHT // 2 + 25)
    pygame.draw.rect(canvas, (24, 26, 36), panel_rect, border_radius=12)
    pygame.draw.rect(canvas, (90, 95, 115), panel_rect, 2, border_radius=12)

    title_surf = font_title.render(stage.get("name", f"STAGE {stage_index + 1}"), True, (255, 225, 100))
    canvas.blit(title_surf, title_surf.get_rect(center=(cx, panel_rect.top + 34)))
    boss_surf = font_option.render(f"BOSS:  {_boss_display_name(boss).upper()}", True, (255, 150, 150))
    canvas.blit(boss_surf, boss_surf.get_rect(center=(cx, panel_rect.top + 68)))
    sub_surf = font_small.render("Clear a difficulty to unlock the next one", True, (180, 185, 200))
    canvas.blit(sub_surf, sub_surf.get_rect(center=(cx, panel_rect.top + 94)))

    order = config.DIFFICULTY_ORDER
    for i, (key, rect) in enumerate(get_menu_option_rects()):
        info = config.DIFFICULTIES.get(key, {})
        name = info.get("name", key.upper())
        accent = DIFF_COLORS.get(key, (200, 200, 200))
        is_selected = (i == selected_index)
        locked = i >= unlocked_count
        best = best_times.get((boss, key))

        if locked:
            bg_color = (36, 36, 42) if is_selected else (28, 29, 34)
            border_color = (120, 120, 130) if is_selected else (60, 62, 72)
        else:
            bg_color = (48, 54, 74) if is_selected else (34, 37, 48)
            border_color = accent if is_selected else (75, 80, 96)
        pygame.draw.rect(canvas, bg_color, rect, border_radius=8)
        pygame.draw.rect(canvas, border_color, rect, 3 if is_selected else 1, border_radius=8)

        prefix = "> " if is_selected else "  "
        if locked:
            name_color = (110, 110, 120)
        else:
            name_color = accent if is_selected else (220, 220, 230)
        name_surf = font_option.render(f"{prefix}{name}", True, name_color)
        canvas.blit(name_surf, (rect.x + 16, rect.y + 10))

        if locked:
            tag_text, tag_color = "LOCKED", (150, 150, 160)
            detail = f"Clear {config.DIFFICULTIES[order[i - 1]]['name']} to unlock"
            detail_color = (110, 110, 120)
        else:
            if best is not None:
                tag_text, tag_color = f"CLEARED  {best:.1f}s", (115, 240, 145)
            else:
                tag_text, tag_color = "NEW", (255, 225, 100)
            detail = (f"Boss HP: {info.get('boss_health', 300)}   |   DMG: {info.get('damage_pct', 100)}%"
                      f"   |   SPD: {info.get('speed_pct', 100)}%")
            detail_color = (215, 220, 235) if is_selected else (145, 150, 165)

        tag_surf = font_small.render(tag_text, True, tag_color)
        canvas.blit(tag_surf, (rect.right - tag_surf.get_width() - 16, rect.y + 10))
        detail_surf = font_small.render(detail, True, detail_color)
        canvas.blit(detail_surf, (rect.x + 32, rect.y + 33))

    for line, dy in (("W/S or Up/Down: Difficulty   |   P: Player", 30),
                     ("Enter/Space or Click: Start   |   ESC: Back to stages", 12)):
        hint_surf = font_small.render(line, True, (170, 175, 190))
        canvas.blit(hint_surf, hint_surf.get_rect(center=(cx, panel_rect.bottom - dy)))


# ---------------------------------------------------------------- 商店介面（6 個商品格）
def _draw_shop_icon(canvas, icon_type, cx, cy, color):
    """繪製商店商品的簡潔像素風圖示。"""
    if icon_type == "sword":
        pygame.draw.line(canvas, color, (cx - 12, cy + 12), (cx + 12, cy - 12), 4)
        pygame.draw.line(canvas, (180, 135, 80), (cx - 10, cy + 4), (cx - 2, cy + 12), 3)
    elif icon_type == "shield":
        pts = [(cx, cy - 14), (cx + 12, cy - 8), (cx + 10, cy + 6), (cx, cy + 14), (cx - 10, cy + 6), (cx - 12, cy - 8)]
        pygame.draw.polygon(canvas, color, pts)
        pygame.draw.polygon(canvas, (255, 255, 255), pts, 2)
    elif icon_type == "potion":
        pygame.draw.rect(canvas, (210, 235, 245), (cx - 5, cy - 13, 10, 5))
        pygame.draw.circle(canvas, color, (cx, cy + 3), 11)
        pygame.draw.circle(canvas, (230, 255, 240), (cx, cy + 3), 11, 2)
    elif icon_type == "boots":
        pygame.draw.rect(canvas, color, (cx - 8, cy - 12, 10, 18), border_radius=2)
        pygame.draw.rect(canvas, color, (cx - 8, cy + 2, 18, 9), border_radius=2)
    elif icon_type == "gem":
        pts = [(cx, cy - 14), (cx + 11, cy), (cx, cy + 14), (cx - 11, cy)]
        pygame.draw.polygon(canvas, color, pts)
        pygame.draw.polygon(canvas, (230, 250, 255), pts, 2)
    elif icon_type == "crown":
        pts = [(cx - 13, cy + 8), (cx - 13, cy - 6), (cx - 6, cy + 1), (cx, cy - 10),
               (cx + 6, cy + 1), (cx + 13, cy - 6), (cx + 13, cy + 8)]
        pygame.draw.polygon(canvas, color, pts)
        pygame.draw.rect(canvas, (200, 150, 40), (cx - 13, cy + 7, 26, 4))


def draw_shop_menu(canvas, font_title, font_option, font_small, selected_index,
                   player_name, coins, owned_items, feedback="", feedback_ok=True):
    """繪製預設 6 個商品格的商店介面，使用金幣購買。"""
    _dim_overlay(canvas, 145)
    _draw_player_bar(canvas, font_small, player_name, coins=coins)
    cx = config.INTERNAL_WIDTH // 2

    panel_rect = pygame.Rect(0, 0, 740, 438)
    panel_rect.center = (cx, config.INTERNAL_HEIGHT // 2 + 24)
    pygame.draw.rect(canvas, (24, 26, 36), panel_rect, border_radius=12)
    pygame.draw.rect(canvas, (255, 215, 90), panel_rect, 2, border_radius=12)

    title_surf = font_title.render("ITEM SHOP", True, (255, 225, 100))
    canvas.blit(title_surf, (panel_rect.x + 28, panel_rect.top + 18))

    coin_badge = pygame.Rect(panel_rect.right - 190, panel_rect.top + 20, 162, 34)
    pygame.draw.rect(canvas, (40, 34, 20), coin_badge, border_radius=8)
    pygame.draw.rect(canvas, (255, 215, 90), coin_badge, 1, border_radius=8)
    coin_surf = font_option.render(f"{coins} G", True, (255, 225, 90))
    canvas.blit(coin_surf, coin_surf.get_rect(center=coin_badge.center))

    sub_surf = font_small.render("Defeat Bosses faster to earn more coins (<=50s: 300G | 50-200s: 200G | >200s: 100G)",
                                 True, (185, 190, 205))
    canvas.blit(sub_surf, (panel_rect.x + 28, panel_rect.top + 62))

    owned_set = set(owned_items or ())
    rects = get_shop_item_rects()
    for i, rect in enumerate(rects):
        item = config.SHOP_ITEMS[i] if i < len(config.SHOP_ITEMS) else None
        is_selected = (i == selected_index)

        if item is None:
            bg = (38, 42, 56) if is_selected else (28, 30, 38)
            border = (255, 225, 100) if is_selected else (65, 70, 85)
            pygame.draw.rect(canvas, bg, rect, border_radius=10)
            pygame.draw.rect(canvas, border, rect, 3 if is_selected else 1, border_radius=10)
            slot_surf = font_small.render(f"SLOT {i + 1}", True, (150, 155, 175) if is_selected else (105, 110, 125))
            canvas.blit(slot_surf, slot_surf.get_rect(center=(rect.centerx, rect.centery - 10)))
            empty_surf = font_small.render("EMPTY", True, (125, 130, 145))
            canvas.blit(empty_surf, empty_surf.get_rect(center=(rect.centerx, rect.centery + 12)))
            continue

        is_owned = item["id"] in owned_set
        affordable = coins >= item["price"]
        bg = (46, 54, 76) if is_selected else (32, 36, 48)
        border = (255, 225, 100) if is_selected else ((95, 210, 130) if is_owned else (75, 80, 98))
        pygame.draw.rect(canvas, bg, rect, border_radius=10)
        pygame.draw.rect(canvas, border, rect, 3 if is_selected else 1, border_radius=10)

        _draw_shop_icon(canvas, item.get("icon", "gem"), rect.centerx, rect.y + 28, item.get("color", (220, 220, 235)))

        name_surf = font_option.render(item["name"], True, (240, 244, 255))
        canvas.blit(name_surf, name_surf.get_rect(center=(rect.centerx, rect.y + 60)))

        desc_surf = font_small.render(item["desc"], True, (175, 182, 200))
        canvas.blit(desc_surf, desc_surf.get_rect(center=(rect.centerx, rect.y + 82)))

        if is_owned:
            tag_text, tag_col = "OWNED", (115, 240, 145)
        elif affordable:
            tag_text, tag_col = f"{item['price']} G", (255, 225, 90)
        else:
            tag_text, tag_col = f"{item['price']} G", (235, 100, 100)
        tag_surf = font_small.render(tag_text, True, tag_col)
        canvas.blit(tag_surf, tag_surf.get_rect(center=(rect.centerx, rect.y + 106)))

    if feedback:
        fb_col = (115, 240, 145) if feedback_ok else (255, 110, 110)
        fb_surf = font_small.render(feedback, True, fb_col)
        canvas.blit(fb_surf, fb_surf.get_rect(center=(cx, panel_rect.bottom - 38)))

    hint_surf = font_small.render("WASD / Arrows: Select   |   Enter / Space / Click: Buy   |   ESC: Back",
                                  True, (170, 175, 190))
    canvas.blit(hint_surf, hint_surf.get_rect(center=(cx, panel_rect.bottom - 16)))


def draw_player_menu(canvas, font_title, font_option, font_small, players, current_player,
                     input_text, error_msg="", can_cancel=True):
    """繪製玩家存檔選擇／建立面板。"""
    _dim_overlay(canvas, 145)

    cx = config.INTERNAL_WIDTH // 2
    panel_rect = pygame.Rect(0, 0, 480, 420)
    panel_rect.center = (cx, config.INTERNAL_HEIGHT // 2)
    pygame.draw.rect(canvas, (24, 26, 36), panel_rect, border_radius=12)
    pygame.draw.rect(canvas, (90, 95, 115), panel_rect, 2, border_radius=12)

    title_surf = font_title.render("PLAYER PROFILE", True, (130, 225, 255))
    canvas.blit(title_surf, title_surf.get_rect(center=(cx, panel_rect.top + 40)))

    sub_surf = font_small.render("Type a new name and press Enter, or click an existing player", True, (180, 185, 200))
    canvas.blit(sub_surf, sub_surf.get_rect(center=(cx, panel_rect.top + 72)))

    # 名稱輸入框
    input_rect = pygame.Rect(cx - 180, panel_rect.top + 96, 360, 38)
    pygame.draw.rect(canvas, (16, 18, 26), input_rect, border_radius=6)
    pygame.draw.rect(canvas, (130, 225, 255), input_rect, 2, border_radius=6)
    cursor = "_" if (pygame.time.get_ticks() // 450) % 2 == 0 else ""
    display_text = input_text + cursor if input_text else f"Enter name (max 12){cursor}"
    text_color = (240, 245, 255) if input_text else (110, 120, 140)
    input_surf = font_option.render(display_text, True, text_color)
    canvas.blit(input_surf, (input_rect.x + 12, input_rect.y + 8))

    if error_msg:
        err_surf = font_small.render(error_msg, True, (255, 110, 110))
        canvas.blit(err_surf, err_surf.get_rect(center=(cx, input_rect.bottom + 16)))

    # 既有玩家清單（最多顯示最近 5 位）
    list_label = font_small.render("SAVED PLAYERS" if players else "No saved players yet", True, (170, 175, 195))
    canvas.blit(list_label, list_label.get_rect(center=(cx, 210)))

    for name, rect in get_player_option_rects(players):
        is_current = (name == current_player)
        bg = (45, 58, 82) if is_current else (34, 37, 48)
        border = (130, 225, 255) if is_current else (75, 80, 96)
        pygame.draw.rect(canvas, bg, rect, border_radius=6)
        pygame.draw.rect(canvas, border, rect, 2 if is_current else 1, border_radius=6)
        name_surf = font_option.render(name, True, (240, 245, 255))
        canvas.blit(name_surf, (rect.x + 14, rect.y + 7))
        if is_current:
            tag = font_small.render("ACTIVE", True, (130, 225, 255))
            canvas.blit(tag, (rect.right - tag.get_width() - 12, rect.y + 10))

    hint_text = "Enter: Create  |  Click: Select  |  ESC: Back" if can_cancel else "Enter: Create player to begin"
    hint_surf = font_small.render(hint_text, True, (170, 175, 190))
    canvas.blit(hint_surf, hint_surf.get_rect(center=(cx, panel_rect.bottom - 18)))


# ---------------------------------------------------------------- 互動式新手教學
TUTORIAL_STEPS = (
    {
        "title": "TUTORIAL (1/4) : MOVEMENT & BLOCK",
        "prompt": "Press [ A ] or [ D ] to move left and right",
        "tip": "Tip: Hold the direction AWAY from Boss while hit to trigger Shield Block!",
    },
    {
        "title": "TUTORIAL (2/4) : JUMP",
        "prompt": "Press [ SPACE ] to jump into the air",
        "tip": "Tip: Jump over Boss's ground shockwave to dodge it!",
    },
    {
        "title": "TUTORIAL (3/4) : MELEE SKILLS (cut / slash)",
        "prompt": "Press [ 1 ] (cut) or [ 2 ] (slash) to swing your sword",
        "tip": "Tip: Skills consume blue Energy (EN), which regenerates over time.",
    },
    {
        "title": "TUTORIAL (4/4) : RANGED SKILL & POTIONS (arrow)",
        "prompt": "Press [ 3 ] (arrow) to shoot a poison arrow (DoT)",
        "tip": "Tip: Green Potions drop periodically (by difficulty) to heal your HP!",
    },
)


def get_tutorial_next_rect():
    """回傳新手教學面板右上角 Next / Start [N] 按鈕的 Rect，供繪圖與滑鼠點擊共用。"""
    panel_w = 640
    panel_x = (config.INTERNAL_WIDTH - panel_w) // 2
    panel_y = 138
    return pygame.Rect(panel_x + panel_w - 138, panel_y + 12, 124, 28)


def draw_tutorial(canvas, font_option, font_small, step_index, action_done=False):
    """在畫面上方中央繪製互動式新手教學引導面板（由玩家按 N 控制下一步／開始）。"""
    if not (0 <= step_index < len(TUTORIAL_STEPS)):
        return
    info = TUTORIAL_STEPS[step_index]
    is_last = (step_index == len(TUTORIAL_STEPS) - 1)
    cx = config.INTERNAL_WIDTH // 2
    panel_rect = pygame.Rect(0, 0, 640, 148)
    panel_rect.midtop = (cx, 138)

    # 半透明深色底板與外框
    panel_surf = pygame.Surface(panel_rect.size, pygame.SRCALPHA)
    panel_surf.fill((18, 22, 34, 220))
    canvas.blit(panel_surf, panel_rect.topleft)
    border_color = (110, 245, 145) if action_done else (255, 215, 90)
    pygame.draw.rect(canvas, border_color, panel_rect, 2, border_radius=10)

    # 標題與動作達成狀態
    title_surf = font_small.render(info["title"], True, (255, 215, 90))
    canvas.blit(title_surf, (panel_rect.x + 20, panel_rect.y + 16))

    # 右上角 Next [N] / Start [N] 按鈕
    next_rect = get_tutorial_next_rect()
    btn_label = "Start [N]" if is_last else "Next [N]"
    if is_last or action_done:
        btn_bg = (45, 105, 65)
        btn_border = (110, 245, 145)
        btn_text_color = (240, 255, 245)
    else:
        btn_bg = (45, 50, 68)
        btn_border = (130, 140, 165)
        btn_text_color = (220, 225, 235)
    pygame.draw.rect(canvas, btn_bg, next_rect, border_radius=6)
    pygame.draw.rect(canvas, btn_border, next_rect, 2, border_radius=6)
    next_surf = font_small.render(btn_label, True, btn_text_color)
    canvas.blit(next_surf, next_surf.get_rect(center=next_rect.center))

    # 主要動作指令
    prompt_surf = font_option.render(info["prompt"], True, (110, 245, 145))
    canvas.blit(prompt_surf, prompt_surf.get_rect(center=(cx, panel_rect.y + 62)))

    # 實戰小撇步
    tip_surf = font_small.render(info["tip"], True, (195, 205, 220))
    canvas.blit(tip_surf, tip_surf.get_rect(center=(cx, panel_rect.y + 92)))

    # 下一步／開始操作提示
    if is_last:
        nav_text = "Done! Press [ N ] to START battle" if action_done else "Practice freely, then press [ N ] to START battle"
    else:
        nav_text = "Done! Press [ N ] for next step  (or [ Enter ] to skip all)" if action_done else "Practice freely, then press [ N ] for next step  (or [ Enter ] to skip all)"
    nav_color = (255, 230, 120) if action_done else (155, 165, 185)
    nav_surf = font_small.render(nav_text, True, nav_color)
    canvas.blit(nav_surf, nav_surf.get_rect(center=(cx, panel_rect.y + 116)))

    # 步驟進度點（4 格）
    dot_w, dot_h, gap = 36, 5, 10
    total_w = len(TUTORIAL_STEPS) * dot_w + (len(TUTORIAL_STEPS) - 1) * gap
    start_x = cx - total_w // 2
    for i in range(len(TUTORIAL_STEPS)):
        color = (110, 245, 145) if i <= step_index else (70, 75, 95)
        pygame.draw.rect(canvas, color, (start_x + i * (dot_w + gap), panel_rect.bottom - 12, dot_w, dot_h), border_radius=2)

def draw_shield(canvas, shield_frames, fighter):
    """防禦硬直期間在角色前方繪製盾牌特效。"""
    if not shield_frames or fighter.action != "block":
        return

    right_frames, left_frames = shield_frames
    frames = left_frames if fighter.facing == config.FACING_LEFT else right_frames
    if not frames:
        return

    total_stun = max(1, config.BLOCKSTUN_FRAMES)
    progress = min(fighter.action_frame / total_stun, 0.999)
    idx = min(len(frames) - 1, int(progress * len(frames)))
    img = frames[idx]

    hb_w, hb_h = hitbox_size(fighter)
    center_x = fighter.x + hb_w // 2
    center_y = fighter.y + hb_h // 2

    # 盾牌放在角色面向側前方一點的位置
    offset_x = (hb_w // 2 + img.get_width() // 2 - 6) * fighter.facing
    rect = img.get_rect(center=(center_x + offset_x, center_y))
    canvas.blit(img, rect)