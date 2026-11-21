"""繪圖：只「讀」狀態，不改狀態。"""
import pygame
import config
from core import step
from core.chars import char_of, hitbox_size

BAR_W = 360
HP_COLOR = (70, 200, 90)
HP_LOW_COLOR = (220, 70, 60)
ENERGY_COLOR = (70, 140, 255)
DOT_COLOR = (255, 150, 40)


def draw_background(canvas, background):
    """最先畫。背景已經是內部解析度大小，直接貼在左上角就鋪滿。"""
    canvas.blit(background, (0, 0))


def draw_fighter(canvas, animations, fighter):
    # 動作名稱找不到時退回待機，避免程式崩潰
    anim = animations.get(fighter.action) or animations["idle"]

    facing_left = fighter.facing == config.FACING_LEFT
    frames = anim["left"] if facing_left else anim["right"]

    # 第幾格：(動作幀數 // 每格停幾幀)；會循環的動作 % 總格數，不循環的停在最後一格
    index = fighter.action_frame // anim["hold"]
    index = index % len(frames) if anim["loop"] else min(index, len(frames) - 1)
    image = frames[index]

    cfg = char_of(fighter)
    frame_size = cfg["frame_size"]
    scale = cfg["scale"]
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
        pygame.draw.ellipse(canvas, (255, 180, 195), rect, 2)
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

    size = 52
    for k, name in enumerate(skill_order):
        spec = skills[name]
        bx = x + k * (size + 8)
        total = max(1, round(spec["cooldown"] * config.FPS))
        cd = fighter.cooldowns[k]
        enough = (not uses_energy) or (fighter.energy >= spec["cost"])
        ready = cd == 0 and enough

        pygame.draw.rect(canvas, (50, 95, 55) if ready else (45, 45, 52), (bx, y, size, size))
        if cd > 0:  # 冷卻遮罩：由上往下慢慢縮短
            pygame.draw.rect(canvas, (15, 15, 20), (bx, y, size, int(size * cd / total)))
        border = (120, 230, 130) if ready else ((255, 170, 60) if cd == 0 else (110, 110, 120))
        pygame.draw.rect(canvas, border, (bx, y, size, size), 2)

        label = labels[k] if k < len(labels) else str(k + 1)
        _text(canvas, font, label, (bx + 6, y + 4))
        if uses_energy:
            _text(canvas, font, str(spec["cost"]), (bx + 6, y + size - 18), (150, 190, 255))
        if cd > 0:
            seconds = (cd + config.FPS - 1) // config.FPS  # 進位成整數秒
            _text(canvas, font, str(seconds), (bx + size - 18, y + 4), (255, 220, 120))


def draw_hud(canvas, font, state, skill_labels):
    diff_info = config.DIFFICULTIES.get(state.difficulty, {})
    diff_name = diff_info.get("name", str(state.difficulty).upper())

    for i, f in enumerate(state.fighters):
        cfg = char_of(f)
        right = i == 1
        x = config.INTERNAL_WIDTH - 20 - BAR_W if right else 20
        hp_ratio = f.health / max(1, f.max_health)
        _bar(canvas, x, 20, BAR_W, 22, hp_ratio, HP_LOW_COLOR if hp_ratio < 0.3 else HP_COLOR, right)

        if cfg["uses_energy"] and cfg["max_energy"] > 0:
            en_ratio = f.energy / cfg["max_energy"]
            _bar(canvas, x, 46, BAR_W, 12, en_ratio, ENERGY_COLOR, right)
            status_text = f"P{i + 1} ({f.character})  HP {f.health}/{f.max_health}  EN {f.energy}"
        else:
            status_text = f"BOSS ({f.character})  HP {f.health}/{f.max_health}  [{diff_name}]"

        _text(canvas, font, status_text, (x, 64))
        if f.dot_frames_left > 0:
            _text(canvas, font, "DOT", (x + BAR_W - 34 if right else x + 260, 64), DOT_COLOR)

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
        "F1: hitbox | F2: ground line | F3~F6: difficulty | R: restart | ESC: quit",
        (20, 516),
        (200, 200, 210),
    )


def draw_ko(canvas, font_big, font, state):
    if any(f.action == "death" for f in state.fighters):
        ko = font_big.render("KO", True, (255, 230, 90))
        canvas.blit(ko, ko.get_rect(center=(config.INTERNAL_WIDTH // 2, 230)))
        hint = font.render("press R to restart", True, (240, 240, 240))
        canvas.blit(hint, hint.get_rect(center=(config.INTERNAL_WIDTH // 2, 275)))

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