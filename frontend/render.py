import pygame
import config

def draw_background(canvas, background):
    canvas.blit(background, (0, 0))


def draw_fighter(canvas, animations, fighter):
    anim = animations.get(fighter.action) or animations["idle"]

    facing_left = fighter.facing == config.FACING_LEFT
    frames = anim["left"] if facing_left else anim["right"]

    index = (fighter.action_frame // anim["hold"]) % len(frames)
    image = frames[index]

    anchor_x = config.SPRITE_ANCHOR_X
    if facing_left:
        anchor_x = config.SPRITE_FRAME_SIZE - 1 - anchor_x

    scale = config.SPRITE_SCALE
    center_x = fighter.x + config.FIGHTER_WIDTH // 2
    foot_y = fighter.y + config.FIGHTER_HEIGHT

    draw_x = center_x - anchor_x * scale
    draw_y = foot_y - config.SPRITE_ANCHOR_Y * scale
    canvas.blit(image, (draw_x, draw_y))


def draw_hitbox(canvas, fighter):
    """除錯用：只畫框線，不填色。"""
    rect = (fighter.x, fighter.y, config.FIGHTER_WIDTH, config.FIGHTER_HEIGHT)
    pygame.draw.rect(canvas, config.HITBOX_COLOR, rect, 1)