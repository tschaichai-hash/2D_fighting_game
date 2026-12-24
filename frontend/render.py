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


def draw_projectile(canvas, fighters, proj):
    """依技能設定繪製飛行道具（支援 arrow 與 wave）。"""
    cfg = step.projectile_config(fighters, proj)
    x, y = proj.x, proj.y
    w, h = cfg["length"], cfg["height"]
    color = cfg.get("color", (235, 225, 190))
    style = cfg.get("style", "arrow")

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
        "F1: hitbox | F2: ground line | M / ESC: difficulty menu | R: restart",
        (20, 516),
        (200, 200, 210),
    )


def draw_ko(canvas, font_big, font, state):
    if any(f.action == "death" for f in state.fighters):
        ko = font_big.render("KO", True, (255, 230, 90))
        canvas.blit(ko, ko.get_rect(center=(config.INTERNAL_WIDTH // 2, 230)))
        hint = font.render("press R to restart  |  press M or ESC for difficulty menu", True, (240, 240, 240))
        canvas.blit(hint, hint.get_rect(center=(config.INTERNAL_WIDTH // 2, 275)))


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
    start_y = (config.INTERNAL_HEIGHT - total_h) // 2 + 55      # 往下挪一點，上方留位置給 Boss 選擇列
    x = (config.INTERNAL_WIDTH - btn_w) // 2

    rects = []
    for i, key in enumerate(config.DIFFICULTY_ORDER):
        y = start_y + i * (btn_h + gap)
        rects.append((key, pygame.Rect(x, y, btn_w, btn_h)))
    return rects


def get_boss_arrow_rects():
    """Boss 選擇列左右兩個箭頭的點擊範圍。"""
    cx = config.INTERNAL_WIDTH // 2
    y = 168 - 16
    return pygame.Rect(cx - 190, y, 44, 32), pygame.Rect(cx + 146, y, 44, 32)


def boss_arrow_hit(pos):
    """滑鼠點在 Boss 選擇列的哪個箭頭：-1 左、+1 右、0 都不是。"""
    left, right = get_boss_arrow_rects()
    if left.collidepoint(pos):
        return -1
    if right.collidepoint(pos):
        return 1
    return 0


def draw_difficulty_menu(canvas, font_title, font_option, font_small, selected_index, current_difficulty,
                         boss_name=None):
    """繪製半透明遮罩與難度選擇選單。boss_name：目前選的 Boss（顯示在難度按鈕上方）。"""
    overlay = pygame.Surface((config.INTERNAL_WIDTH, config.INTERNAL_HEIGHT), pygame.SRCALPHA)
    overlay.fill((10, 12, 18, 205))
    canvas.blit(overlay, (0, 0))

    cx = config.INTERNAL_WIDTH // 2

    # 選單外框面板
    panel_rect = pygame.Rect(0, 0, 480, 450)
    panel_rect.center = (cx, config.INTERNAL_HEIGHT // 2 + 5)
    pygame.draw.rect(canvas, (24, 26, 36), panel_rect, border_radius=12)
    pygame.draw.rect(canvas, (90, 95, 115), panel_rect, 2, border_radius=12)

    # 標題與副標題
    title_surf = font_title.render("SELECT DIFFICULTY", True, (255, 225, 100))
    canvas.blit(title_surf, title_surf.get_rect(center=(cx, panel_rect.top + 48)))

    sub_surf = font_small.render("Choose Boss difficulty to start battle", True, (180, 185, 200))
    canvas.blit(sub_surf, sub_surf.get_rect(center=(cx, panel_rect.top + 82)))

    # Boss 選擇列：< BOSS: DEMON >
    if boss_name is not None:
        boss_cfg = config.CHARACTERS.get(boss_name, {})
        label = f"BOSS:  {boss_cfg.get('display_name', boss_name).upper()}"
        label_surf = font_option.render(label, True, (255, 150, 150))
        canvas.blit(label_surf, label_surf.get_rect(center=(cx, panel_rect.top + 118)))
        for arrow_rect, symbol in zip(get_boss_arrow_rects(), ("<", ">")):
            pygame.draw.rect(canvas, (44, 48, 64), arrow_rect, border_radius=6)
            pygame.draw.rect(canvas, (110, 115, 140), arrow_rect, 1, border_radius=6)
            sym = font_option.render(symbol, True, (230, 230, 240))
            canvas.blit(sym, sym.get_rect(center=arrow_rect.center))

    # 難度按鈕
    for i, (key, rect) in enumerate(get_menu_option_rects()):
        info = config.DIFFICULTIES.get(key, {})
        name = info.get("name", key.upper())
        accent = DIFF_COLORS.get(key, (200, 200, 200))
        is_selected = (i == selected_index)

        bg_color = (48, 54, 74) if is_selected else (34, 37, 48)
        border_color = accent if is_selected else (75, 80, 96)
        border_w = 3 if is_selected else 1

        pygame.draw.rect(canvas, bg_color, rect, border_radius=8)
        pygame.draw.rect(canvas, border_color, rect, border_w, border_radius=8)

        # 左側難度名稱（選中時加上箭頭指示）
        prefix = "> " if is_selected else "  "
        name_color = accent if is_selected else (220, 220, 230)
        name_surf = font_option.render(f"{prefix}{name}", True, name_color)
        canvas.blit(name_surf, (rect.x + 16, rect.y + 10))

        # 若為目前進行中的難度，標註 CURRENT
        if key == current_difficulty:
            tag_surf = font_small.render("ACTIVE", True, (150, 210, 160))
            canvas.blit(tag_surf, (rect.right - tag_surf.get_width() - 16, rect.y + 10))

        # 下方簡要數值預覽
        hp = info.get("boss_health", 300)
        dmg = info.get("damage_pct", 100)
        spd = info.get("speed_pct", 100)
        stats_text = f"Boss HP: {hp}   |   DMG: {dmg}%   |   SPD: {spd}%"
        stats_color = (215, 220, 235) if is_selected else (145, 150, 165)
        stats_surf = font_small.render(stats_text, True, stats_color)
        canvas.blit(stats_surf, (rect.x + 32, rect.y + 33))

    # 底部操作提示
    for line, dy in (("W/S or Up/Down: Difficulty   |   A/D or Left/Right: Boss", 30),
                     ("Enter/Space or Click: Start   |   ESC: Quit", 12)):
        hint_surf = font_small.render(line, True, (170, 175, 190))
        canvas.blit(hint_surf, hint_surf.get_rect(center=(cx, panel_rect.bottom - dy)))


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