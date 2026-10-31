import os
import pygame
import config
from core import step
from core.state import Fighter
from frontend import assets, keyboard, render


def main():
    pygame.init()
    pygame.display.set_caption("Final Project")  # 之後再想要取甚麼名字
    window = pygame.display.set_mode((config.INTERNAL_WIDTH, config.INTERNAL_HEIGHT))
    canvas = pygame.Surface((config.INTERNAL_WIDTH, config.INTERNAL_HEIGHT))
    clock = pygame.time.Clock()

    animations = assets.load_all_animations()

    # ==================== 1. 載入並縮放背景圖片 ====================
    bg_path = os.path.join("assets", "backgrounds", "bg_stage1.png")
    try:
        bg_image = pygame.image.load(bg_path).convert()
        bg_image = pygame.transform.scale(bg_image, (config.INTERNAL_WIDTH, config.INTERNAL_HEIGHT))
    except (pygame.error, FileNotFoundError) as e:
        print(f"找不到背景圖片，請確認路徑: {bg_path}")
        bg_image = None
    # ==============================================================

    fighter = Fighter(x=200, y=config.GROUND_Y - config.FIGHTER_HEIGHT)
    show_hitbox = True
    last_inputs = 0
    running = True

    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
                running = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_F1:
                show_hitbox = not show_hitbox

        inputs = keyboard.read_input()
        fighter = step.update_fighter(fighter, inputs)

        if config.DEBUG_INPUT and inputs != last_inputs:
            print(f"{inputs:06b}")
        last_inputs = inputs

        # ==================== 2. 繪製背景至 canvas ====================
        # 如果背景圖載入成功，就畫背景；否則保留原本的單色填滿
        if bg_image:
            canvas.blit(bg_image, (0, 0))
        else:
            canvas.fill(config.BACKGROUND_COLOR)

        # 注意：如果背景圖已有畫好的地面，下面這行地板線可以視情況保留或註解掉
        pygame.draw.line(canvas, config.GROUND_COLOR, (0, config.GROUND_Y), (config.INTERNAL_WIDTH, config.GROUND_Y), 2)
        # ==============================================================

        render.draw_fighter(canvas, animations, fighter)
        if show_hitbox:
            render.draw_hitbox(canvas, fighter)
        window.blit(canvas, (0, 0))
        pygame.display.flip()

        clock.tick(config.FPS)

    pygame.quit()


if __name__ == "__main__":
    main()