"""繪圖：只「讀」狀態，不改狀態。"""
import pygame
import config
from core import step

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

    # 第幾格：(動作幀數 // 每格停幾幀)；會循環的動作 % 總格數，不循環的（攻擊、死亡）停在最後一格
    index = fighter.action_frame // anim["hold"]
    index = index % len(frames) if anim["loop"] else min(index, len(frames) - 1)
    image = frames[index]

    # 錨點：翻轉後，圖裡的中心 x 會鏡像
    anchor_x = config.SPRITE_ANCHOR_X
    if facing_left:
        anchor_x = config.SPRITE_FRAME_SIZE - 1 - anchor_x

    scale = config.SPRITE_SCALE
    center_x = fighter.x + config.FIGHTER_WIDTH // 2        # 判定框的水平中心
    foot_y = fighter.y + config.FIGHTER_HEIGHT              # 判定框的底（腳底）

    # blit 要的是「左上角」：把圖上的錨點對到 (center_x, foot_y)
    draw_x = center_x - anchor_x * scale
    draw_y = foot_y - config.SPRITE_ANCHOR_Y * scale
    canvas.blit(image, (draw_x, draw_y))


def draw_projectile(canvas, arrow):
    """箭：一根細長的箭桿 + 三角形箭頭（素材裡沒有單獨的箭，所以自己畫）。"""
    x, y, w = arrow.x, arrow.y, config.ARROW_LENGTH
    pygame.draw.rect(canvas, config.ARROW_COLOR, (x, y - 2, w, 4))
    if arrow.direction == config.FACING_RIGHT:
        head = [(x + w + 8, y), (x + w - 8, y - 7), (x + w - 8, y + 7)]
    else:
        head = [(x - 8, y), (x + 8, y - 7), (x + 8, y + 7)]
    pygame.draw.polygon(canvas, config.ARROW_COLOR, head)


# ---------------------------------------------------------------- 除錯框（F1）
def draw_hitbox(canvas, fighter):
    if fighter.action == "death":      # 倒地後不會再被打到，不畫框
        return
    pygame.draw.rect(canvas, config.HITBOX_COLOR, step.body_rect(fighter), 1)


def draw_attack_hitbox(canvas, fighter):
    box = step.attack_hitbox(fighter)
    if box is not None:
        pygame.draw.rect(canvas, config.ATTACK_BOX_COLOR, box, 2)


def draw_arrow_hitbox(canvas, arrow):
    pygame.draw.rect(canvas, config.ATTACK_BOX_COLOR, step.arrow_rect(arrow), 1)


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


def _draw_skill_boxes(canvas, font, fighter, x, y):
    size = 52
    for k, name in enumerate(config.SKILL_ORDER):
        spec = config.SKILLS[name]
        bx = x + k * (size + 8)
        total = round(spec["cooldown"] * config.FPS)
        cd = fighter.cooldowns[k]
        enough = fighter.energy >= spec["cost"]
        ready = cd == 0 and enough

        pygame.draw.rect(canvas, (50, 95, 55) if ready else (45, 45, 52), (bx, y, size, size))
        if cd > 0:   # 冷卻遮罩：由上往下慢慢縮短
            pygame.draw.rect(canvas, (15, 15, 20), (bx, y, size, int(size * cd / total)))
        border = (120, 230, 130) if ready else ((255, 170, 60) if cd == 0 else (110, 110, 120))
        pygame.draw.rect(canvas, border, (bx, y, size, size), 2)

        _text(canvas, font, str(k + 1), (bx + 6, y + 4))
        _text(canvas, font, str(spec["cost"]), (bx + 6, y + size - 18), (150, 190, 255))
        if cd > 0:
            seconds = (cd + config.FPS - 1) // config.FPS        # 進位成整數秒
            _text(canvas, font, str(seconds), (bx + size - 18, y + 4), (255, 220, 120))


def draw_hud(canvas, font, state):
    for i, f in enumerate(state.fighters):
        right = i == 1
        x = config.INTERNAL_WIDTH - 20 - BAR_W if right else 20
        hp_ratio = f.health / config.MAX_HEALTH
        _bar(canvas, x, 20, BAR_W, 22, hp_ratio, HP_LOW_COLOR if hp_ratio < 0.3 else HP_COLOR, right)
        _bar(canvas, x, 46, BAR_W, 12, f.energy / config.MAX_ENERGY, ENERGY_COLOR, right)
        _text(canvas, font, f"P{i + 1}   HP {f.health}   EN {f.energy}", (x, 64))
        if f.dot_frames_left > 0:
            _text(canvas, font, "DOT", (x + BAR_W - 34 if right else x + 200, 64), DOT_COLOR)
        if i == 0:
            _draw_skill_boxes(canvas, font, f, x, 88)

    _text(canvas, font, "Arrows: move | 1/2/3: skills | F1: hitbox | F2: ground line | R: restart",
          (20, 516), (200, 200, 210))


def draw_ko(canvas, font_big, font, state):
    if any(f.action == "death" for f in state.fighters):
        ko = font_big.render("KO", True, (255, 230, 90))
        canvas.blit(ko, ko.get_rect(center=(config.INTERNAL_WIDTH // 2, 230)))
        hint = font.render("press R to restart", True, (240, 240, 240))
        canvas.blit(hint, hint.get_rect(center=(config.INTERNAL_WIDTH // 2, 275)))