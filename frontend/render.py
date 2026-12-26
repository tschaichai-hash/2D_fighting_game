"""繪圖：只「讀」狀態，不改狀態。"""
import math
import pygame
import config
import settings
from core import step
from core.chars import char_of, hitbox_size, size_mult
from frontend import keyboard
from frontend.assets import resource_path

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
        sheet = pygame.image.load(resource_path(path)).convert_alpha()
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


def _draw_loadout_slots(canvas, font, fighter, x, y, shop_icons, inventory, equipped,
                        show_gear_info=False, loadout_keys=("4", "5"), potion_used=False):
    """在技能欄右側繪製戰前攜帶的 2 個道具格（限帶 1 瓶藥水 + 1 件裝備），並於按 5 時顯示裝備效果。"""
    inv = inventory or {}
    eq = equipped or {}
    item_map = {item["id"]: item for item in config.SHOP_ITEMS}
    buff_map = {
        "potion_blue": (fighter.cd_buff_frames, (100, 185, 255)),
        "potion_green": (fighter.energy_buff_frames, (110, 235, 130)),
        "potion_purple": (fighter.dot_buff_frames, (205, 130, 255)),
    }
    box_w, box_h, gap = 54, 52, 8

    # 1. 消耗品藥水格 (Key 4，每場對戰限帶 1 瓶)
    pid = eq.get("potion")
    has_potion = bool(pid) and (not potion_used) and inv.get(pid, 0) > 0
    buff_frames, buff_col = buff_map.get(pid, (0, (255, 110, 110))) if pid else (0, (120, 125, 135))
    active = buff_frames > 0
    p_bg = (48, 56, 72) if has_potion else (34, 36, 44)
    p_border = buff_col if active else ((195, 200, 215) if has_potion else (85, 88, 100))
    pygame.draw.rect(canvas, p_bg, (x, y, box_w, box_h), border_radius=4)
    pygame.draw.rect(canvas, p_border, (x, y, box_w, box_h), 2, border_radius=4)
    canvas.blit(font.render(loadout_keys[0], True, (220, 225, 235)), (x + 4, y + 2))
    if has_potion:
        icon = _get_shop_icon_scaled(shop_icons, pid, 26)
        if icon is not None:
            canvas.blit(icon, icon.get_rect(center=(x + box_w // 2, y + 23)))
        cnt_surf = font.render("x1", True, (255, 230, 120))
        canvas.blit(cnt_surf, (x + box_w - cnt_surf.get_width() - 3, y + box_h - 15))
        if active:
            sec = (buff_frames + config.FPS - 1) // config.FPS
            sec_surf = font.render(f"{sec}s", True, buff_col)
            canvas.blit(sec_surf, (x + box_w - sec_surf.get_width() - 3, y + 2))
    elif pid and potion_used:
        used_s = font.render("USED", True, (130, 135, 148))
        canvas.blit(used_s, used_s.get_rect(center=(x + box_w // 2, y + 29)))
        if active:
            sec = (buff_frames + config.FPS - 1) // config.FPS
            sec_surf = font.render(f"{sec}s", True, buff_col)
            canvas.blit(sec_surf, (x + box_w - sec_surf.get_width() - 3, y + 2))
    else:
        empty_s = font.render("POT", True, (110, 115, 128))
        canvas.blit(empty_s, empty_s.get_rect(center=(x + box_w // 2, y + 29)))

    # 2. 永久裝備格 (Key 5)
    gx = x + box_w + gap
    gid = eq.get("gear")
    gear_spec = item_map.get(gid) if gid else None
    g_bg = (52, 58, 76) if gear_spec else (34, 36, 44)
    g_border = (255, 220, 105) if (gear_spec and show_gear_info) else ((170, 195, 230) if gear_spec else (85, 88, 100))
    pygame.draw.rect(canvas, g_bg, (gx, y, box_w, box_h), border_radius=4)
    pygame.draw.rect(canvas, g_border, (gx, y, box_w, box_h), 2, border_radius=4)
    canvas.blit(font.render(loadout_keys[1], True, (220, 225, 235)), (gx + 4, y + 2))
    if gear_spec:
        icon = _get_shop_icon_scaled(shop_icons, gid, 26)
        if icon is not None:
            canvas.blit(icon, icon.get_rect(center=(gx + box_w // 2, y + 23)))
        info_s = font.render("GEAR", True, (165, 215, 255))
        canvas.blit(info_s, (gx + box_w - info_s.get_width() - 3, y + box_h - 15))
    else:
        empty_g = font.render("GEAR", True, (110, 115, 128))
        canvas.blit(empty_g, empty_g.get_rect(center=(gx + box_w // 2, y + 29)))

    # 3. 按 5 查看裝備效果浮動提示框
    if show_gear_info:
        title = gear_spec["name"] if gear_spec else "No Gear Equipped"
        desc = gear_spec["desc"] if gear_spec else "Equip a permanent gear in Inventory before battle."
        t_surf = font.render(title, True, (255, 225, 120))
        d_surf = font.render(desc, True, (225, 232, 245))
        tip_w = max(210, t_surf.get_width() + 20, d_surf.get_width() + 20)
        tip_rect = pygame.Rect(x, y + box_h + 6, tip_w, 46)
        tip_surf = pygame.Surface(tip_rect.size, pygame.SRCALPHA)
        tip_surf.fill((18, 22, 34, 230))
        canvas.blit(tip_surf, tip_rect.topleft)
        pygame.draw.rect(canvas, (255, 215, 100), tip_rect, 1, border_radius=6)
        canvas.blit(t_surf, (tip_rect.x + 10, tip_rect.y + 6))
        canvas.blit(d_surf, (tip_rect.x + 10, tip_rect.y + 24))


def draw_hud(canvas, font, state, skill_labels, shop_icons=None, inventory=None,
             equipped=None, show_gear_info=False, loadout_keys=("4", "5"), potion_used=False):
    diff_info = config.DIFFICULTIES.get(state.difficulty, {})
    diff_name = diff_info.get("name", str(state.difficulty).upper())

    for i, f in enumerate(state.fighters):
        cfg = char_of(f)
        right = i == 1
        x = config.INTERNAL_WIDTH - 20 - BAR_W if right else 20
        hp_ratio = f.health / max(1, f.max_health)
        if f.enraged:
            bar_color = (255, 85, 85) if (state.frame // config.ENRAGE_FLASH_INTERVAL) % 2 == 0 else HP_ENRAGE_COLOR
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
        if f.enraged:
            _draw_enrage_badge(canvas, font, x, 86, state.frame)

        if i != state.ai_index:
            count = len(cfg["skill_order"])
            boxes_w = count * 68 + max(0, count - 1) * 8
            row_labels = skill_labels[i] if i < len(skill_labels) else tuple(str(n + 1) for n in range(count))
            skill_x = x + BAR_W - boxes_w if right else x
            _draw_skill_boxes(canvas, font, f, skill_x, 88, row_labels)
            _draw_loadout_slots(
                canvas, font, f, skill_x + count * (68 + 8) + 8, 88,
                shop_icons, inventory, equipped,
                show_gear_info=show_gear_info, loadout_keys=loadout_keys,
                potion_used=potion_used,
            )

    _text(
        canvas,
        font,
        f"Move: A/D | Jump: Space | Skills: 1/2/3 | Potion: {loadout_keys[0]} | Gear Info: {loadout_keys[1]} | Block: Hold away",
        (20, 498),
        (200, 200, 210),
    )
    _text(
        canvas,
        font,
        "F3: mute | M / ESC: menu | R: restart",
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


def get_settings_icon_rect():
    """主畫面右上角設定齒輪圖示的點擊範圍。"""
    return pygame.Rect(config.INTERNAL_WIDTH - 58, 10, 46, 46)


def get_inventory_icon_rect():
    """主畫面右上角背包圖示的點擊範圍（位於設定圖示左側）。"""
    return pygame.Rect(config.INTERNAL_WIDTH - 112, 10, 46, 46)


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
# 三個關卡對應 bg_menu.jpg 上的三個圓形平台：(中心 x, 腳底 y, 面向, 圖片水平微調)
STAGE_MAP_SPOTS = (
    (174, 396, "right",  0),   # STAGE 1：左下荒漠石台（Blood Monster）
    (782, 312, "left",  -10),  # STAGE 2：右下水上木台（Demon，刀刃往左伸，往左微調讓雙腳在台心）
    (482, 188, "left",   8),   # STAGE 3：上方大樹石陣（Skeleton Knight，長劍往右伸，往右微調讓雙腳在台心）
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
        cx, foot_y, *_ = STAGE_MAP_SPOTS[i] if i < len(STAGE_MAP_SPOTS) else (180 + i * 300, 300, "left", 0)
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
                    wins, losses, best_times, boss_previews, coins=None,
                    settings_icon=None, inventory_icon=None, mouse_pos=None):
    """闖關模式的大地圖關卡選擇畫面：將三隻 Boss 放置在背景的三個區塊平台上。"""
    _draw_player_bar(canvas, font_small, player_name, wins, losses, coins=coins)
    cx = config.INTERNAL_WIDTH // 2
    ticks = pygame.time.get_ticks()
    mpos = mouse_pos if mouse_pos is not None else pygame.mouse.get_pos()

    # 右上角背包按鈕（位於設定左側）與設定齒輪按鈕
    inv_rect = get_inventory_icon_rect()
    inv_hover = inv_rect.collidepoint(mpos)
    if inventory_icon is not None:
        canvas.blit(inventory_icon, inventory_icon.get_rect(center=inv_rect.center))
        if inv_hover:
            pygame.draw.rect(canvas, (255, 235, 130), inv_rect, 2, border_radius=6)
    else:
        pygame.draw.rect(canvas, (45, 52, 70) if inv_hover else (30, 34, 48), inv_rect, border_radius=8)
        pygame.draw.rect(canvas, (255, 225, 100) if inv_hover else (130, 140, 165), inv_rect, 2, border_radius=8)
        bag_txt = font_small.render("BAG", True, (255, 225, 100))
        canvas.blit(bag_txt, bag_txt.get_rect(center=inv_rect.center))

    set_rect = get_settings_icon_rect()
    set_hover = set_rect.collidepoint(mpos)
    if settings_icon is not None:
        canvas.blit(settings_icon, settings_icon.get_rect(center=set_rect.center))
        if set_hover:
            pygame.draw.rect(canvas, (255, 235, 130), set_rect, 2, border_radius=6)
    else:
        pygame.draw.rect(canvas, (45, 52, 70) if set_hover else (30, 34, 48), set_rect, border_radius=8)
        pygame.draw.rect(canvas, (255, 225, 100) if set_hover else (130, 140, 165), set_rect, 2, border_radius=8)
        gear_txt = font_small.render("SET", True, (255, 225, 100))
        canvas.blit(gear_txt, gear_txt.get_rect(center=set_rect.center))

    for i, (stage, rect) in enumerate(zip(config.STAGES, get_stage_card_rects())):
        boss = stage.get("boss")
        is_selected = (i == selected_index)
        playable = boss is not None
        spot = STAGE_MAP_SPOTS[i] if i < len(STAGE_MAP_SPOTS) else (rect.centerx, rect.bottom - 52, "left", 0)
        spot_x, foot_y, _, sprite_dx = spot

        # 1. 選中光環
        if is_selected:
            pulse = 2 + int(2 * math.sin(ticks / 180))
            ring_rect = pygame.Rect(0, 0, 94 + pulse * 2, 24 + pulse)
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
                img_rect = img.get_rect(midbottom=(spot_x + sprite_dx, foot_y))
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
        plate.midtop = (spot_x, foot_y + 12)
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
    shop_hovered = hut.collidepoint(mpos)
    shop_badge = pygame.Rect(0, 0, 82, 24)
    shop_badge.midbottom = (hut.centerx, hut.bottom - 2)
    badge_surf = pygame.Surface(shop_badge.size, pygame.SRCALPHA)
    badge_surf.fill((60, 44, 18, 235) if shop_hovered else (32, 24, 14, 210))
    canvas.blit(badge_surf, shop_badge.topleft)
    pygame.draw.rect(canvas, (255, 240, 140) if shop_hovered else (255, 215, 90), shop_badge, 2, border_radius=6)
    shop_txt = font_small.render("SHOP", True, (255, 245, 160) if shop_hovered else (255, 225, 100))
    canvas.blit(shop_txt, shop_txt.get_rect(center=shop_badge.center))

    # 底部操作提示條
    hint_rect = pygame.Rect(0, 0, 660, 26)
    hint_rect.midbottom = (cx, config.INTERNAL_HEIGHT - 8)
    hint_bg = pygame.Surface(hint_rect.size, pygame.SRCALPHA)
    hint_bg.fill((16, 18, 28, 175))
    canvas.blit(hint_bg, hint_rect.topleft)
    hint = font_small.render("A/D: Stage  |  Enter/Click: Enter  |  SHOP: Store  |  I: Inventory  |  ESC: Quit",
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


# ---------------------------------------------------------------- 商店場景
_SHOP_PANEL_BOTTOM_RIGHT = (948, 496)
_SHOP_VIEWPORT_RECT = pygame.Rect(455, 170, 471, 198)
_SHOP_DETAIL_RECT = pygame.Rect(458, 394, 468, 78)
_SHOP_GRID_COLS = 3
_SHOP_CARD_W = 140
_SHOP_CARD_H = 84
_SHOP_CARD_GAP_X = 10
_SHOP_CARD_GAP_Y = 8
_SHOP_GRID_PAD_Y = 6
_SHOP_GRID_X0 = 463

_SHOP_BUBBLE_TAIL_TIP = (224, 198)
_SHOP_BUBBLE_RIGHT = 212
_SHOP_BUBBLE_CENTER_Y = 148
_SHOP_BUBBLE_MAX_W = 164
_SHOP_CJK_FONT_CACHE: dict[int, pygame.font.Font] = {}
_SHOP_UI_FONT_CACHE: dict[int, pygame.font.Font] = {}
_SHOP_ICON_CACHE: dict[tuple[str, int], pygame.Surface] = {}


def _get_shop_ui_font(size):
    """取得商店商品格與敘述區用的 ASCII 字型並快取。"""
    if size not in _SHOP_UI_FONT_CACHE:
        _SHOP_UI_FONT_CACHE[size] = pygame.font.Font(None, size)
    return _SHOP_UI_FONT_CACHE[size]


def _get_shop_icon_scaled(shop_icons, item_id, size):
    """將像素商品圖示以最近鄰縮放至指定尺寸並快取。"""
    key = (item_id, size)
    if key in _SHOP_ICON_CACHE:
        return _SHOP_ICON_CACHE[key]
    raw = shop_icons.get(item_id) if shop_icons else None
    if raw is None:
        return None
    scaled = pygame.transform.scale(raw, (size, size))
    _SHOP_ICON_CACHE[key] = scaled
    return scaled


def get_shop_viewport_rect():
    """商店商品清單的可捲動視窗範圍（供滑鼠滾輪與點擊裁剪共用）。"""
    return _SHOP_VIEWPORT_RECT.copy()


def get_shop_max_scroll():
    """計算商品格清單的最大捲動距離（像素）。"""
    count = len(config.SHOP_ITEMS)
    rows = (count + _SHOP_GRID_COLS - 1) // _SHOP_GRID_COLS
    if rows <= 0:
        return 0
    total_h = _SHOP_GRID_PAD_Y * 2 + rows * _SHOP_CARD_H + max(0, rows - 1) * _SHOP_CARD_GAP_Y
    return max(0, total_h - _SHOP_VIEWPORT_RECT.height)


def get_shop_item_rects(scroll_y=0):
    """回傳每個商品卡片在螢幕上的 (index, pygame.Rect)，供繪圖與點擊共用。"""
    rects = []
    for i in range(len(config.SHOP_ITEMS)):
        col = i % _SHOP_GRID_COLS
        row = i // _SHOP_GRID_COLS
        x = _SHOP_GRID_X0 + col * (_SHOP_CARD_W + _SHOP_CARD_GAP_X)
        y = _SHOP_VIEWPORT_RECT.y + _SHOP_GRID_PAD_Y + row * (_SHOP_CARD_H + _SHOP_CARD_GAP_Y) - scroll_y
        rects.append((i, pygame.Rect(x, y, _SHOP_CARD_W, _SHOP_CARD_H)))
    return rects


def _get_shop_bubble_font(text, fallback_font):
    """台詞含非 ASCII（例如中文）時自動改用系統中文字型，避免缺字變方框。"""
    if not any(ord(ch) > 127 for ch in text):
        return fallback_font
    if 16 not in _SHOP_CJK_FONT_CACHE:
        _SHOP_CJK_FONT_CACHE[16] = pygame.font.SysFont("microsoftjhenghei,notosanstc", 16, bold=True)
    return _SHOP_CJK_FONT_CACHE[16]


def _wrap_bubble_text(font, text, max_w):
    """依最大寬度自動換行，同時支援英文空白斷詞與中文逐字換行。"""
    lines: list[str] = []
    for paragraph in text.splitlines() or [""]:
        if not paragraph:
            lines.append("")
            continue
        if font.size(paragraph)[0] <= max_w:
            lines.append(paragraph)
            continue

        # 有空白且全是 ASCII 時以單字斷行，其餘逐字斷行
        is_spaced_ascii = (" " in paragraph) and all(ord(ch) <= 127 for ch in paragraph)
        tokens = paragraph.split(" ") if is_spaced_ascii else list(paragraph)
        sep = " " if is_spaced_ascii else ""

        cur = ""
        for tok in tokens:
            candidate = tok if not cur else (cur + sep + tok)
            if font.size(candidate)[0] <= max_w:
                cur = candidate
            else:
                if cur:
                    lines.append(cur)
                cur = tok
        if cur:
            lines.append(cur)
    return lines or [""]


def get_shop_merchant_rect():
    """商店左側商人的點擊範圍。"""
    return pygame.Rect(190, 168, 192, 190)


def get_shop_bubble_rect(font, text, dy=0):
    """計算商人對話框的外框 Rect（位於商人左側），供繪圖與滑鼠點擊共用。"""
    bubble_font = _get_shop_bubble_font(text, font)
    lines = _wrap_bubble_text(bubble_font, text, _SHOP_BUBBLE_MAX_W)
    pad_x, pad_y, line_gap = 12, 9, 4
    text_w = max((bubble_font.size(line)[0] for line in lines), default=40)
    text_h = len(lines) * bubble_font.get_linesize() + max(0, len(lines) - 1) * line_gap
    rect = pygame.Rect(0, 0, max(88, text_w + pad_x * 2), max(36, text_h + pad_y * 2))
    rect.midright = (_SHOP_BUBBLE_RIGHT, _SHOP_BUBBLE_CENTER_Y + dy)
    # 避免過長或過多行時超出左邊螢幕或蓋到左上角玩家資訊卡
    if rect.left < 12:
        rect.left = 12
    if rect.top < 66:
        rect.top = 66
    return rect


def _draw_merchant_bubble(canvas, font, text, dy=0, pop_offset=0):
    """繪製位於商人左側的奶油白黑邊像素對話框與指向商人兜帽的小尾巴。"""
    bubble_font = _get_shop_bubble_font(text, font)
    lines = _wrap_bubble_text(bubble_font, text, _SHOP_BUBBLE_MAX_W)
    rect = get_shop_bubble_rect(font, text, dy=dy + pop_offset)

    # 尾巴三角（從對話框右側指向商人兜帽左側）
    tail_tip = (_SHOP_BUBBLE_TAIL_TIP[0], _SHOP_BUBBLE_TAIL_TIP[1] + dy + pop_offset)
    tail_top = (rect.right - 2, min(rect.bottom - 14, max(rect.top + 10, rect.centery + 2)))
    tail_bot = (rect.right - 2, min(rect.bottom - 6, tail_top[1] + 12))
    tail_pts = [tail_tip, tail_top, tail_bot]

    fill_color = (246, 240, 224)
    border_color = (48, 36, 28)
    text_color = (38, 28, 22)

    # 微弱陰影
    shadow_surf = pygame.Surface(canvas.get_size(), pygame.SRCALPHA)
    pygame.draw.rect(shadow_surf, (25, 18, 12, 85), rect.move(2, 3), border_radius=10)
    pygame.draw.polygon(shadow_surf, (25, 18, 12, 85), [(x + 2, y + 3) for x, y in tail_pts])
    canvas.blit(shadow_surf, (0, 0))

    # 主體與邊框
    pygame.draw.rect(canvas, fill_color, rect, border_radius=10)
    pygame.draw.rect(canvas, border_color, rect, 2, border_radius=10)

    # 尾巴填充蓋掉接合處邊框，再只畫上下兩條外邊線
    pygame.draw.polygon(canvas, fill_color, tail_pts)
    pygame.draw.line(canvas, border_color, tail_tip, tail_top, 2)
    pygame.draw.line(canvas, border_color, tail_tip, tail_bot, 2)

    # 文字置中排版
    line_h = bubble_font.get_linesize()
    line_gap = 4
    total_h = len(lines) * line_h + max(0, len(lines) - 1) * line_gap
    y = rect.centery - total_h // 2
    for line in lines:
        surf = bubble_font.render(line, True, text_color)
        canvas.blit(surf, surf.get_rect(centerx=rect.centerx, top=y))
        y += line_h + line_gap


def _draw_shop_items(canvas, shop_icons, selected_index, scroll_y):
    """在商店面板中間的可捲動區域繪製 3 欄商品卡片與右側捲動條。"""
    viewport = _SHOP_VIEWPORT_RECT
    font_name = _get_shop_ui_font(19)
    font_price = _get_shop_ui_font(18)
    mouse_pos = pygame.mouse.get_pos()

    prev_clip = canvas.get_clip()
    canvas.set_clip(viewport)
    for i, rect in get_shop_item_rects(scroll_y):
        if rect.bottom < viewport.top or rect.top > viewport.bottom:
            continue
        item = config.SHOP_ITEMS[i]
        is_selected = (i == selected_index)
        is_hovered = viewport.collidepoint(mouse_pos) and rect.collidepoint(mouse_pos)

        bg = (74, 90, 110) if is_selected else ((68, 84, 102) if is_hovered else (56, 70, 86))
        border = (255, 222, 110) if is_selected else ((208, 190, 132) if is_hovered else (36, 45, 56))
        pygame.draw.rect(canvas, bg, rect, border_radius=6)
        pygame.draw.rect(canvas, border, rect, 2 if is_selected else 1, border_radius=6)

        icon = _get_shop_icon_scaled(shop_icons, item["id"], 38)
        if icon is not None:
            canvas.blit(icon, icon.get_rect(midtop=(rect.centerx, rect.top + 6)))

        name_text = item["name"]
        name_font = _get_shop_bubble_font(name_text, font_name)
        name_col = (255, 244, 196) if is_selected else (240, 244, 250)
        name_surf = name_font.render(name_text, True, name_col)
        canvas.blit(name_surf, name_surf.get_rect(center=(rect.centerx, rect.top + 56)))

        price_surf = font_price.render(f"{item['price']} G", True, (255, 224, 108))
        canvas.blit(price_surf, price_surf.get_rect(center=(rect.centerx, rect.top + 73)))
    canvas.set_clip(prev_clip)

    # 右側細長捲動條（有超過一頁時才顯示）
    max_scroll = get_shop_max_scroll()
    if max_scroll > 0:
        track = pygame.Rect(viewport.right - 9, viewport.top + 6, 5, viewport.height - 12)
        pygame.draw.rect(canvas, (36, 44, 56), track, border_radius=3)
        total_h = viewport.height + max_scroll
        thumb_h = max(24, round(track.height * viewport.height / total_h))
        ratio = max(0.0, min(1.0, scroll_y / max_scroll))
        thumb_y = track.top + round((track.height - thumb_h) * ratio)
        pygame.draw.rect(canvas, (226, 192, 108), (track.x, thumb_y, track.w, thumb_h), border_radius=3)


def get_shop_buy_button_rect():
    """商店底部敘述框右側 BUY 按鈕的點擊範圍。"""
    return pygame.Rect(834, 406, 82, 54)


def _draw_shop_detail(canvas, shop_icons, selected_index, coins=0, owned_items=(), inventory=None):
    """在商店面板底部的深色區域顯示目前選中商品的圖示、名稱、敘述與 BUY 按鈕。"""
    box = _SHOP_DETAIL_RECT
    font_title = _get_shop_ui_font(23)
    font_desc = _get_shop_ui_font(18)
    font_btn = _get_shop_ui_font(21)

    if selected_index is None or not (0 <= selected_index < len(config.SHOP_ITEMS)):
        hint = font_desc.render("Click an item to view its description & buy", True, (165, 178, 195))
        canvas.blit(hint, hint.get_rect(center=box.center))
        return

    item = config.SHOP_ITEMS[selected_index]
    is_consumable = bool(item.get("consumable", False))
    owned_set = set(owned_items or ())
    inv = inventory or {}
    is_owned = (not is_consumable) and (item["id"] in owned_set)
    own_count = inv.get(item["id"], 0)
    affordable = coins >= item["price"]

    # 左側商品大圖示框
    icon_frame = pygame.Rect(box.left + 12, box.centery - 28, 56, 56)
    pygame.draw.rect(canvas, (24, 31, 41), icon_frame, border_radius=7)
    pygame.draw.rect(canvas, (118, 134, 152), icon_frame, 2, border_radius=7)
    icon = _get_shop_icon_scaled(shop_icons, item["id"], 44)
    if icon is not None:
        canvas.blit(icon, icon.get_rect(center=icon_frame.center))

    buy_rect = get_shop_buy_button_rect()
    text_x = icon_frame.right + 12
    max_desc_w = buy_rect.left - text_x - 10

    name_text = item["name"]
    name_font = _get_shop_bubble_font(name_text, font_title)
    name_surf = name_font.render(name_text, True, (255, 226, 128))
    canvas.blit(name_surf, (text_x, box.top + 8))

    if is_consumable:
        cnt_surf = font_desc.render(f"Owned: {own_count}", True, (155, 225, 175))
        canvas.blit(cnt_surf, (buy_rect.left - cnt_surf.get_width() - 10, box.top + 11))

    desc_text = item.get("desc", "")
    desc_font = _get_shop_bubble_font(desc_text, font_desc)
    lines = _wrap_bubble_text(desc_font, desc_text, max_desc_w)
    y = box.top + 33
    line_h = desc_font.get_linesize()
    for line in lines[:2]:
        surf = desc_font.render(line, True, (224, 230, 238))
        canvas.blit(surf, (text_x, y))
        y += line_h + 1

    # 右側 BUY / OWNED 按鈕
    hovered = buy_rect.collidepoint(pygame.mouse.get_pos())
    if is_owned:
        btn_bg, btn_border, label1, col1, label2, col2 = (
            (38, 66, 48), (110, 210, 140), "OWNED", (140, 240, 165), "1x", (150, 200, 165)
        )
    elif affordable:
        btn_bg = (118, 92, 34) if hovered else (88, 68, 26)
        btn_border = (255, 238, 150) if hovered else (245, 204, 96)
        label1, col1 = "BUY", (255, 245, 195)
        label2, col2 = f"{item['price']} G", (255, 222, 108)
    else:
        btn_bg, btn_border, label1, col1, label2, col2 = (
            (62, 38, 42), (185, 86, 86), "BUY", (220, 160, 160), f"{item['price']} G", (240, 120, 120)
        )
    pygame.draw.rect(canvas, btn_bg, buy_rect, border_radius=7)
    pygame.draw.rect(canvas, btn_border, buy_rect, 2, border_radius=7)
    s1 = font_btn.render(label1, True, col1)
    s2 = font_desc.render(label2, True, col2)
    canvas.blit(s1, s1.get_rect(center=(buy_rect.centerx, buy_rect.top + 19)))
    canvas.blit(s2, s2.get_rect(center=(buy_rect.centerx, buy_rect.top + 38)))


def draw_shop_menu(canvas, font_small, player_name, coins, shop_merchant, shop_sign,
                   shop_panel=None, shop_icons=None, selected_index=None, scroll_y=0,
                   merchant_quote="", quote_pop_age_ms=9999,
                   owned_items=(), inventory=None, feedback="", feedback_ok=True):
    """繪製商店背景上的神秘商人（左櫃檯，帶呼吸上下浮動）、對話框、招牌與右側商店面板。"""
    ticks = pygame.time.get_ticks()
    merchant_dy = round(1 * math.sin(ticks / 150))

    if shop_merchant is not None:
        frames = shop_merchant["frames"]
        img = frames.get(merchant_dy) or frames.get(0)
        if img is not None:
            canvas.blit(img, shop_merchant["pos"])

    if shop_panel is not None:
        panel_rect = shop_panel.get_rect(bottomright=_SHOP_PANEL_BOTTOM_RIGHT)
        canvas.blit(shop_panel, panel_rect)
        title_text = "ITEMS FOR SALE"
        title_center = (panel_rect.centerx, panel_rect.top + 34)
        shadow = font_small.render(title_text, True, (40, 28, 18))
        canvas.blit(shadow, shadow.get_rect(center=(title_center[0] + 1, title_center[1] + 1)))
        title = font_small.render(title_text, True, (255, 226, 138))
        canvas.blit(title, title.get_rect(center=title_center))
        _draw_shop_items(canvas, shop_icons, selected_index, scroll_y)
        _draw_shop_detail(canvas, shop_icons, selected_index, coins=coins,
                          owned_items=owned_items, inventory=inventory)

    if merchant_quote:
        pop_offset = 0
        if 0 <= quote_pop_age_ms < 160:
            # 切換台詞時輕微上跳彈回，增加點擊回饋感
            pop_offset = -round(5 * math.sin(math.pi * quote_pop_age_ms / 160))
        _draw_merchant_bubble(canvas, font_small, merchant_quote, dy=merchant_dy, pop_offset=pop_offset)

    if shop_sign is not None:
        canvas.blit(shop_sign, shop_sign.get_rect(midtop=(config.INTERNAL_WIDTH // 2, 10)))

    _draw_player_bar(canvas, font_small, player_name, coins=coins)

    hint_rect = pygame.Rect(0, 0, 580, 26)
    hint_rect.midbottom = (config.INTERNAL_WIDTH // 2, config.INTERNAL_HEIGHT - 8)
    hint_bg = pygame.Surface(hint_rect.size, pygame.SRCALPHA)
    hint_bg.fill((16, 18, 28, 175))
    canvas.blit(hint_bg, hint_rect.topleft)
    if feedback:
        hint = font_small.render(feedback, True, (125, 242, 150) if feedback_ok else (255, 118, 118))
    else:
        hint = font_small.render("Click Item: Info  |  BUY / Enter: Purchase  |  Wheel: Scroll  |  ESC: Back", True, (220, 225, 235))
    canvas.blit(hint, hint.get_rect(center=hint_rect.center))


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
        "title": "TUTORIAL (3/4) : ATTACK & SKILL (swing / slash)",
        "prompt": "Press [ 1 ] (swing) or [ 2 ] (slash) to swing your sword",
        "tip": "Tip: Attacks and skills consume blue Energy (EN), which regenerates over time.",
    },
    {
        "title": "TUTORIAL (4/4) : RANGED SKILL & LOADOUT (arrow)",
        "prompt": "Press [ 3 ] (arrow) to shoot a poison arrow (DoT)",
        "tip": "Tip: Equip a potion & gear in Inventory! [4] uses potion, [5] views gear info.",
    },
)


def get_tutorial_next_rect():
    """回傳新手教學面板右上角 Next / Start [N] 按鈕的 Rect，供繪圖與滑鼠點擊共用。"""
    panel_w = 640
    panel_x = (config.INTERNAL_WIDTH - panel_w) // 2
    panel_y = 138
    return pygame.Rect(panel_x + panel_w - 138, panel_y + 12, 124, 28)


def draw_tutorial(canvas, font_option, font_small, step_index, action_done=False, controls=None):
    """在畫面上方中央繪製互動式新手教學引導面板（由玩家按 N 控制下一步／開始）。"""
    if not (0 <= step_index < len(TUTORIAL_STEPS)):
        return
    base = TUTORIAL_STEPS[step_index]
    keys = {
        action: keyboard.key_display_name((controls or {}).get(action, default_k))
        for action, _, default_k in settings.CONTROL_ACTIONS
    }
    dynamic_prompts = (
        f"Press [ {keys['left']} ] or [ {keys['right']} ] to move left and right",
        f"Press [ {keys['jump']} ] to jump into the air",
        f"Press [ {keys['attack']} ] (swing) or [ {keys['skill1']} ] (slash) to swing your sword",
        f"Press [ {keys['skill2']} ] (arrow) to shoot a poison arrow (DoT)",
    )
    dynamic_tips = (
        base["tip"],
        base["tip"],
        base["tip"],
        f"Tip: Equip a potion & gear in Inventory! [{keys['use_potion']}] uses potion, [{keys['gear_info']}] views gear info.",
    )
    info = {
        "title": base["title"],
        "prompt": dynamic_prompts[step_index],
        "tip": dynamic_tips[step_index],
    }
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


# ---------------------------------------------------------------- 設定介面
def get_settings_rects():
    """回傳設定介面所有互動元件的 Rect 字典，供繪圖與滑鼠事件共用。"""
    cx = config.INTERNAL_WIDTH // 2
    panel = pygame.Rect(0, 0, 720, 496)
    panel.center = (cx, config.INTERNAL_HEIGHT // 2 + 12)

    controls = {}
    for idx, (action, _, _) in enumerate(settings.CONTROL_ACTIONS):
        col = idx // 4
        row = idx % 4
        bx = panel.x + (322 if col == 0 else 652)
        by = panel.y + 282 + row * 32
        controls[action] = pygame.Rect(bx - 118, by, 118, 24)

    return {
        "panel": panel,
        "bgm_bar": pygame.Rect(panel.x + 178, panel.y + 78, 260, 18),
        "sfx_bar": pygame.Rect(panel.x + 178, panel.y + 106, 260, 18),
        "mute_box": pygame.Rect(panel.x + 178, panel.y + 133, 22, 22),
        "res_prev": pygame.Rect(panel.x + 178, panel.y + 182, 30, 26),
        "res_next": pygame.Rect(panel.x + 372, panel.y + 182, 30, 26),
        "windowed": pygame.Rect(panel.x + 178, panel.y + 214, 106, 26),
        "fullscreen": pygame.Rect(panel.x + 294, panel.y + 214, 116, 26),
        "hitbox_box": pygame.Rect(panel.x + 566, panel.y + 216, 22, 22),
        "controls": controls,
        "default": pygame.Rect(panel.x + 28, panel.bottom - 40, 112, 28),
        "apply": pygame.Rect(panel.right - 252, panel.bottom - 40, 104, 28),
        "close": pygame.Rect(panel.right - 138, panel.bottom - 40, 112, 28),
    }


def _draw_volume_segments(canvas, rect, volume, muted):
    """繪製 20 格分段式音量條與滑塊。"""
    segments = 20
    seg_w = (rect.w - (segments - 1) * 3) // segments
    filled = round(volume * segments)
    for i in range(segments):
        sx = rect.x + i * (seg_w + 3)
        if i < filled and not muted:
            col = (95, 205, 130) if i < 14 else (245, 195, 75)
        else:
            col = (52, 60, 74)
        pygame.draw.rect(canvas, col, (sx, rect.y + 2, seg_w, rect.h - 4), border_radius=2)
    knob_x = rect.x + int(volume * rect.w)
    knob = pygame.Rect(0, 0, 8, rect.h + 4)
    knob.center = (max(rect.left + 4, min(rect.right - 4, knob_x)), rect.centery)
    pygame.draw.rect(canvas, (245, 195, 75), knob, border_radius=2)
    pygame.draw.rect(canvas, (45, 35, 15), knob, 1, border_radius=2)


def _draw_section_header(canvas, font_small, x, y, width, title):
    surf = font_small.render(title, True, (165, 205, 245))
    canvas.blit(surf, (x, y))
    lx = x + surf.get_width() + 10
    pygame.draw.line(canvas, (70, 86, 112), (lx, y + 8), (x + width, y + 8), 1)


def draw_settings_menu(canvas, font_title, font_option, font_small, draft, rebinding_action=None, notice="", notice_ok=True):
    """繪製 RPG 風格設定面板：音量、解析度、螢幕模式、自訂按鍵。"""
    _dim_overlay(canvas, 165)
    rects = get_settings_rects()
    panel = rects["panel"]
    cx = config.INTERNAL_WIDTH // 2

    # 主面板與金色邊框
    pygame.draw.rect(canvas, (30, 40, 56), panel, border_radius=10)
    pygame.draw.rect(canvas, (215, 165, 65), panel, 3, border_radius=10)
    pygame.draw.rect(canvas, (70, 86, 112), panel.inflate(-10, -10), 1, border_radius=8)

    # 頂端 SETTINGS 標題牌
    banner = pygame.Rect(0, 0, 220, 38)
    banner.center = (cx, panel.top)
    pygame.draw.rect(canvas, (28, 38, 56), banner, border_radius=8)
    pygame.draw.rect(canvas, (215, 165, 65), banner, 2, border_radius=8)
    t_surf = font_option.render("SETTINGS", True, (255, 220, 105))
    canvas.blit(t_surf, t_surf.get_rect(center=banner.center))

    # 1. AUDIO
    _draw_section_header(canvas, font_small, panel.x + 28, panel.y + 54, panel.w - 56, "AUDIO")
    for label, bar_key, vol in (("MUSIC (BGM)", "bgm_bar", draft["bgm_volume"]),
                                ("SOUND (SFX)", "sfx_bar", draft["sfx_volume"])):
        bar = rects[bar_key]
        lbl = font_small.render(label, True, (220, 228, 240))
        canvas.blit(lbl, (panel.x + 42, bar.y + 2))
        _draw_volume_segments(canvas, bar, vol, draft["muted"])
        pct = font_small.render(f"{round(vol * 100)}%", True, (220, 228, 240))
        canvas.blit(pct, (bar.right + 14, bar.y + 2))

    mute_box = rects["mute_box"]
    canvas.blit(font_small.render("MUTE ALL", True, (220, 228, 240)), (panel.x + 42, mute_box.y + 4))
    pygame.draw.rect(canvas, (45, 58, 78), mute_box, border_radius=4)
    pygame.draw.rect(canvas, (215, 165, 65) if draft["muted"] else (120, 135, 160), mute_box, 2, border_radius=4)
    if draft["muted"]:
        pygame.draw.line(canvas, (115, 240, 145), (mute_box.x + 4, mute_box.centery), (mute_box.centerx - 1, mute_box.bottom - 5), 3)
        pygame.draw.line(canvas, (115, 240, 145), (mute_box.centerx - 1, mute_box.bottom - 5), (mute_box.right - 4, mute_box.y + 5), 3)

    # 2. DISPLAY
    _draw_section_header(canvas, font_small, panel.x + 28, panel.y + 162, panel.w - 56, "DISPLAY")
    res_prev, res_next = rects["res_prev"], rects["res_next"]
    canvas.blit(font_small.render("RESOLUTION", True, (220, 228, 240)), (panel.x + 42, res_prev.y + 6))
    for r, sym in ((res_prev, "<"), (res_next, ">")):
        pygame.draw.rect(canvas, (46, 58, 78), r, border_radius=5)
        pygame.draw.rect(canvas, (120, 135, 160), r, 1, border_radius=5)
        s = font_small.render(sym, True, (235, 240, 250))
        canvas.blit(s, s.get_rect(center=r.center))

    res_box = pygame.Rect(res_prev.right + 6, res_prev.y, res_next.left - res_prev.right - 12, res_prev.h)
    pygame.draw.rect(canvas, (20, 28, 40), res_box, border_radius=5)
    pygame.draw.rect(canvas, (100, 118, 148), res_box, 1, border_radius=5)
    rw, rh = config.RESOLUTIONS[draft["resolution_index"]]
    res_surf = font_small.render(f"{rw} x {rh}", True, (240, 245, 255))
    canvas.blit(res_surf, res_surf.get_rect(center=res_box.center))

    canvas.blit(font_small.render("SCREEN MODE", True, (220, 228, 240)), (panel.x + 42, rects["windowed"].y + 6))
    for key, label, active in (("windowed", "WINDOWED", not draft["fullscreen"]),
                               ("fullscreen", "FULLSCREEN", draft["fullscreen"])):
        r = rects[key]
        pygame.draw.rect(canvas, (52, 74, 108) if active else (34, 44, 60), r, border_radius=5)
        pygame.draw.rect(canvas, (255, 215, 95) if active else (95, 110, 135), r, 2 if active else 1, border_radius=5)
        txt = font_small.render(label, True, (255, 235, 150) if active else (175, 185, 200))
        canvas.blit(txt, txt.get_rect(center=r.center))

    hb_box = rects["hitbox_box"]
    canvas.blit(font_small.render("SHOW HITBOX", True, (220, 228, 240)), (panel.x + 454, hb_box.y + 4))
    pygame.draw.rect(canvas, (45, 58, 78), hb_box, border_radius=4)
    pygame.draw.rect(canvas, (215, 165, 65) if draft.get("show_hitbox") else (120, 135, 160), hb_box, 2, border_radius=4)
    if draft.get("show_hitbox"):
        pygame.draw.line(canvas, (115, 240, 145), (hb_box.x + 4, hb_box.centery), (hb_box.centerx - 1, hb_box.bottom - 5), 3)
        pygame.draw.line(canvas, (115, 240, 145), (hb_box.centerx - 1, hb_box.bottom - 5), (hb_box.right - 4, hb_box.y + 5), 3)

    # 3. CONTROLS (2 columns x 4 rows)
    _draw_section_header(canvas, font_small, panel.x + 28, panel.y + 252, panel.w - 56, "CONTROLS (CLICK TO REBIND)")
    for idx, (action, label, _) in enumerate(settings.CONTROL_ACTIONS):
        col = idx // 4
        btn = rects["controls"][action]
        lbl_x = panel.x + (42 if col == 0 else 372)
        canvas.blit(font_small.render(label, True, (210, 220, 235)), (lbl_x, btn.y + 5))

        is_listening = (rebinding_action == action)
        pygame.draw.rect(canvas, (85, 65, 25) if is_listening else (22, 30, 44), btn, border_radius=5)
        pygame.draw.rect(canvas, (255, 220, 90) if is_listening else (105, 122, 150), btn, 2 if is_listening else 1, border_radius=5)
        key_text = "Press Key..." if is_listening else keyboard.key_display_name(draft["controls"][action])
        key_surf = font_small.render(key_text, True, (255, 235, 140) if is_listening else (235, 240, 250))
        canvas.blit(key_surf, key_surf.get_rect(center=btn.center))

    if notice:
        n_col = (115, 240, 145) if notice_ok else (255, 105, 105)
        n_surf = font_small.render(notice, True, n_col)
        canvas.blit(n_surf, n_surf.get_rect(center=(cx, panel.bottom - 56)))

    # 底部按鈕
    for key, label, bg, bd, fg in (
        ("default", "DEFAULT",     (52, 62, 78),   (120, 135, 160), (225, 232, 245)),
        ("apply",   "APPLY",       (195, 145, 45), (255, 225, 110), (255, 250, 230)),
        ("close",   "CLOSE / ESC", (46, 76, 112),  (130, 175, 225), (235, 245, 255)),
    ):
        r = rects[key]
        pygame.draw.rect(canvas, bg, r, border_radius=6)
        pygame.draw.rect(canvas, bd, r, 2, border_radius=6)
        s = font_small.render(label, True, fg)
        canvas.blit(s, s.get_rect(center=r.center))



# ---------------------------------------------------------------- 背包介面（戰前攜帶 2 格：1 藥水 + 1 裝備）
def _inventory_sorted_items(inventory, owned_items):
    inv = inventory or {}
    owned = set(owned_items or ())
    potions = [
        item for item in config.SHOP_ITEMS
        if item.get("consumable") and inv.get(item["id"], 0) > 0
    ]
    gears = [
        item for item in config.SHOP_ITEMS
        if not item.get("consumable") and item["id"] in owned
    ]
    return potions, gears


def get_inventory_rects(inventory, owned_items):
    """回傳背包介面所有互動元件的 Rect 字典，供繪圖與滑鼠事件共用。"""
    cx = config.INTERNAL_WIDTH // 2
    panel = pygame.Rect(0, 0, 760, 464)
    panel.center = (cx, config.INTERNAL_HEIGHT // 2 + 16)

    slot_w, slot_h, slot_gap = 338, 66, 20
    slots_x0 = panel.x + (panel.w - (slot_w * 2 + slot_gap)) // 2
    slot_y = panel.y + 62
    slot_potion = pygame.Rect(slots_x0, slot_y, slot_w, slot_h)
    slot_gear = pygame.Rect(slots_x0 + slot_w + slot_gap, slot_y, slot_w, slot_h)

    potions, gears = _inventory_sorted_items(inventory, owned_items)
    list_y0 = panel.y + 164
    row_h, row_gap = 36, 6

    potion_rects = [
        (item["id"], pygame.Rect(slot_potion.x, list_y0 + i * (row_h + row_gap), slot_w, row_h))
        for i, item in enumerate(potions[:5])
    ]
    gear_rects = [
        (item["id"], pygame.Rect(slot_gear.x, list_y0 + i * (row_h + row_gap), slot_w, row_h))
        for i, item in enumerate(gears[:6])
    ]

    return {
        "panel": panel,
        "slot_potion": slot_potion,
        "slot_gear": slot_gear,
        "potions": potion_rects,
        "gears": gear_rects,
        "close": pygame.Rect(panel.right - 134, panel.bottom - 38, 110, 26),
    }


def draw_inventory_menu(canvas, font_option, font_small, player_name, coins,
                        shop_icons, inventory, owned_items, equipped,
                        mouse_pos=None, feedback=""):
    """繪製背包與戰前攜帶道具選擇面板（1 瓶藥水 + 1 件永久裝備）。"""
    _dim_overlay(canvas, 165)
    _draw_player_bar(canvas, font_small, player_name, coins=coins)
    mpos = mouse_pos if mouse_pos is not None else pygame.mouse.get_pos()
    rects = get_inventory_rects(inventory, owned_items)
    panel = rects["panel"]
    cx = config.INTERNAL_WIDTH // 2

    # 主面板與金色邊框
    pygame.draw.rect(canvas, (30, 40, 56), panel, border_radius=10)
    pygame.draw.rect(canvas, (215, 165, 65), panel, 3, border_radius=10)
    pygame.draw.rect(canvas, (70, 86, 112), panel.inflate(-10, -10), 1, border_radius=8)

    # 標題牌
    banner = pygame.Rect(0, 0, 260, 38)
    banner.center = (cx, panel.top)
    pygame.draw.rect(canvas, (28, 38, 56), banner, border_radius=8)
    pygame.draw.rect(canvas, (215, 165, 65), banner, 2, border_radius=8)
    t_surf = font_option.render("INVENTORY", True, (255, 220, 105))
    canvas.blit(t_surf, t_surf.get_rect(center=banner.center))

    sub_s = font_small.render("Select up to 2 items to bring into battle: 1 Potion (Key 4) + 1 Gear (Key 5)",
                              True, (195, 208, 228))
    canvas.blit(sub_s, sub_s.get_rect(center=(cx, panel.y + 38)))

    item_map = {item["id"]: item for item in config.SHOP_ITEMS}
    inv = inventory or {}
    eq = equipped or {}
    hovered_item = None

    # 頂端 2 個戰前裝備槽
    for slot_key, slot_rect, title_lbl, empty_lbl in (
        ("potion", rects["slot_potion"], "SLOT 1 : POTION [Key 4]", "Empty - Pick a potion below"),
        ("gear",   rects["slot_gear"],   "SLOT 2 : GEAR [Key 5]",   "Empty - Pick a gear below"),
    ):
        item_id = eq.get(slot_key)
        spec = item_map.get(item_id) if item_id else None
        is_hover = slot_rect.collidepoint(mpos)
        if spec and is_hover:
            hovered_item = spec
        bg = (48, 64, 88) if spec else (26, 33, 46)
        bd = (255, 225, 110) if (is_hover and spec) else ((120, 215, 155) if spec else (78, 92, 118))
        pygame.draw.rect(canvas, bg, slot_rect, border_radius=8)
        pygame.draw.rect(canvas, bd, slot_rect, 2, border_radius=8)

        canvas.blit(font_small.render(title_lbl, True, (255, 222, 120)), (slot_rect.x + 12, slot_rect.y + 6))
        if spec:
            icon = _get_shop_icon_scaled(shop_icons, item_id, 34)
            if icon is not None:
                canvas.blit(icon, (slot_rect.x + 14, slot_rect.y + 24))
            tx = slot_rect.x + 56
            extra = f" (x1 | Bag: {inv.get(item_id, 0)})" if slot_key == "potion" else " (Permanent)"
            canvas.blit(font_small.render(spec["name"] + extra, True, (240, 245, 255)), (tx, slot_rect.y + 26))
            canvas.blit(font_small.render("Click to unequip", True, (165, 200, 180)), (tx, slot_rect.y + 44))
        else:
            canvas.blit(font_small.render(empty_lbl, True, (130, 140, 160)), (slot_rect.x + 14, slot_rect.y + 34))

    # 下方左右兩欄：藥水 vs 永久裝備
    _draw_section_header(canvas, font_small, rects["slot_potion"].x, panel.y + 142, rects["slot_potion"].w, "POTIONS (CONSUMABLE)")
    _draw_section_header(canvas, font_small, rects["slot_gear"].x, panel.y + 142, rects["slot_gear"].w, "EQUIPMENT (PERMANENT)")

    if not rects["potions"]:
        canvas.blit(font_small.render("No potions in bag. Buy some in SHOP!", True, (135, 145, 165)),
                    (rects["slot_potion"].x + 8, panel.y + 174))
    for item_id, rect in rects["potions"]:
        spec = item_map[item_id]
        is_eq = (eq.get("potion") == item_id)
        is_hover = rect.collidepoint(mpos)
        if is_hover:
            hovered_item = spec
        bg = (52, 74, 96) if is_eq else ((44, 58, 78) if is_hover else (34, 44, 60))
        bd = (120, 230, 150) if is_eq else ((255, 220, 110) if is_hover else (80, 95, 120))
        pygame.draw.rect(canvas, bg, rect, border_radius=6)
        pygame.draw.rect(canvas, bd, rect, 2 if (is_eq or is_hover) else 1, border_radius=6)
        icon = _get_shop_icon_scaled(shop_icons, item_id, 24)
        if icon is not None:
            canvas.blit(icon, icon.get_rect(midleft=(rect.x + 8, rect.centery)))
        canvas.blit(font_small.render(f"{spec['name']}  x{inv.get(item_id, 0)}", True, (240, 245, 255)),
                    (rect.x + 40, rect.y + 11))
        if is_eq:
            tag = font_small.render("EQUIPPED", True, (125, 242, 155))
            canvas.blit(tag, (rect.right - tag.get_width() - 10, rect.y + 11))

    if not rects["gears"]:
        canvas.blit(font_small.render("No gear owned yet. Buy some in SHOP!", True, (135, 145, 165)),
                    (rects["slot_gear"].x + 8, panel.y + 174))
    for item_id, rect in rects["gears"]:
        spec = item_map[item_id]
        is_eq = (eq.get("gear") == item_id)
        is_hover = rect.collidepoint(mpos)
        if is_hover:
            hovered_item = spec
        bg = (52, 74, 96) if is_eq else ((44, 58, 78) if is_hover else (34, 44, 60))
        bd = (120, 230, 150) if is_eq else ((255, 220, 110) if is_hover else (80, 95, 120))
        pygame.draw.rect(canvas, bg, rect, border_radius=6)
        pygame.draw.rect(canvas, bd, rect, 2 if (is_eq or is_hover) else 1, border_radius=6)
        icon = _get_shop_icon_scaled(shop_icons, item_id, 24)
        if icon is not None:
            canvas.blit(icon, icon.get_rect(midleft=(rect.x + 8, rect.centery)))
        canvas.blit(font_small.render(spec["name"], True, (240, 245, 255)), (rect.x + 40, rect.y + 11))
        if is_eq:
            tag = font_small.render("EQUIPPED", True, (125, 242, 155))
            canvas.blit(tag, (rect.right - tag.get_width() - 10, rect.y + 11))

    # 底部敘述／提示與關閉按鈕
    desc_box = pygame.Rect(panel.x + 24, panel.bottom - 44, panel.w - 170, 32)
    pygame.draw.rect(canvas, (20, 26, 38), desc_box, border_radius=6)
    pygame.draw.rect(canvas, (70, 86, 112), desc_box, 1, border_radius=6)
    if hovered_item:
        msg = f"{hovered_item['name']}: {hovered_item['desc']}"
        col = (255, 230, 140)
    elif feedback:
        msg = feedback
        col = (125, 242, 155)
    else:
        msg = "Click an item to equip/unequip. Hover to view details."
        col = (180, 190, 210)
    canvas.blit(font_small.render(msg, True, col), (desc_box.x + 10, desc_box.y + 9))

    close_r = rects["close"]
    pygame.draw.rect(canvas, (46, 76, 112), close_r, border_radius=6)
    pygame.draw.rect(canvas, (130, 175, 225), close_r, 2, border_radius=6)
    cs = font_small.render("CLOSE / ESC", True, (235, 245, 255))
    canvas.blit(cs, cs.get_rect(center=close_r.center))
