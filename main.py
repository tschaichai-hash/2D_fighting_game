import pygame
import config
from core import step
from frontend import assets, keyboard, render


def main():
    pygame.init()
    pygame.display.set_caption("Final Project")  # 之後再想要取甚麼名字
    window = pygame.display.set_mode((config.INTERNAL_WIDTH, config.INTERNAL_HEIGHT))
    canvas = pygame.Surface((config.INTERNAL_WIDTH, config.INTERNAL_HEIGHT))
    clock = pygame.time.Clock()

    # 素材：必須在 set_mode 之後、迴圈之前載入，而且只載入一次
    animations = (assets.load_all_animations(),                       # P1
                  assets.load_all_animations(tint=config.P2_TINT))    # P2（染色版）
    background = assets.load_background()
    font = pygame.font.Font(None, 22)
    font_big = pygame.font.Font(None, 90)

    # 遊戲狀態：整個遊戲只有 state 這一個東西會變
    state = step.new_game()
    show_hitbox = True                           # 按 F1 開關
    show_ground_line = config.SHOW_GROUND_LINE   # 按 F2 開關
    last_inputs = 0                              # 只在除錯輸出用
    running = True

    while running:
        # 1. 事件（一次性的事：關視窗、ESC、F1、F2、R）
        for event in pygame.event.get():
            if event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
                running = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_F1:
                show_hitbox = not show_hitbox
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_F2:
                show_ground_line = not show_ground_line
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_r:
                state = step.new_game()

        # 2. 讀輸入 + 更新邏輯（邏輯只拿到整數，不碰 pygame）。P2 暫時是木樁：輸入固定是 0
        p1_inputs = keyboard.read_input()
        state = step.step_game(state, (p1_inputs, 0))

        if config.DEBUG_INPUT and p1_inputs != last_inputs:
            print(f"{p1_inputs:09b}")
        last_inputs = p1_inputs

        # 3. 繪圖（只讀狀態，不改狀態）。順序：背景 -> 地板線 -> 角色 -> 箭 -> 判定框 -> HUD
        render.draw_background(canvas, background)
        if show_ground_line:
            pygame.draw.line(canvas, config.GROUND_COLOR, (0, config.GROUND_Y), (config.INTERNAL_WIDTH, config.GROUND_Y), 2)
        for i, fighter in enumerate(state.fighters):
            render.draw_fighter(canvas, animations[i], fighter)
        for arrow in state.projectiles:
            render.draw_projectile(canvas, arrow)
        if show_hitbox:
            for fighter in state.fighters:
                render.draw_hitbox(canvas, fighter)
                render.draw_attack_hitbox(canvas, fighter)
            for arrow in state.projectiles:
                render.draw_arrow_hitbox(canvas, arrow)
        render.draw_hud(canvas, font, state)
        render.draw_ko(canvas, font_big, font, state)
        window.blit(canvas, (0, 0))
        pygame.display.flip()

        # 4. 控制速度
        clock.tick(config.FPS)

    pygame.quit()


if __name__ == "__main__":
    main()