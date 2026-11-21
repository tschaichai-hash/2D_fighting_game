import pygame
import config
from core import step
from frontend import assets, keyboard, render


def main():
    pygame.init()
    pygame.display.set_caption("Final Project - Boss Mode")
    window = pygame.display.set_mode((config.INTERNAL_WIDTH, config.INTERNAL_HEIGHT))
    canvas = pygame.Surface((config.INTERNAL_WIDTH, config.INTERNAL_HEIGHT))
    clock = pygame.time.Clock()

    # 素材：必須在 set_mode 之後、迴圈之前載入，而且只載入一次
    animations = (
        assets.load_all_animations("soldier"),  # 玩家（P1）
        assets.load_all_animations("boss"),     # Boss（AI）
    )
    shield_frames = assets.load_shield()
    background = assets.load_background()
    font = pygame.font.Font(None, 22)
    font_big = pygame.font.Font(None, 90)

    difficulty = config.DEFAULT_DIFFICULTY
    state = step.new_game(difficulty=difficulty)

    show_hitbox = True                           # 按 F1 開關
    show_ground_line = config.SHOW_GROUND_LINE   # 按 F2 開關
    last_input = 0                               # 只在除錯輸出用
    running = True

    diff_keys = {
        pygame.K_F3: 0,
        pygame.K_F4: 1,
        pygame.K_F5: 2,
        pygame.K_F6: 3,
    }

    while running:
        # 1. 事件（一次性的事：關視窗、ESC、F1、F2、F3~F6 切難度、R 重開）
        for event in pygame.event.get():
            if event.type == pygame.QUIT or (
                event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE
            ):
                running = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_F1:
                show_hitbox = not show_hitbox
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_F2:
                show_ground_line = not show_ground_line
            elif event.type == pygame.KEYDOWN and event.key in diff_keys:
                idx = diff_keys[event.key]
                if idx < len(config.DIFFICULTY_ORDER):
                    difficulty = config.DIFFICULTY_ORDER[idx]
                    state = step.new_game(difficulty=difficulty)
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_r:
                state = step.new_game(difficulty=difficulty)

        # 2. 讀玩家輸入 + 交由 step_vs_ai 推進一幀
        player_input = keyboard.read_input(keyboard.KEY_MAP_P1)
        state = step.step_vs_ai(state, player_input)

        if config.DEBUG_INPUT and player_input != last_input:
            print(f"P1 {player_input:09b}")
        last_input = player_input

        # 3. 繪圖（只讀狀態，不改狀態）
        render.draw_background(canvas, background)
        if show_ground_line:
            pygame.draw.line(
                canvas,
                config.GROUND_COLOR,
                (0, config.GROUND_Y),
                (config.INTERNAL_WIDTH, config.GROUND_Y),
                2,
            )
        for i, fighter in enumerate(state.fighters):
            render.draw_fighter(canvas, animations[i], fighter)
        for i, fighter in enumerate(state.fighters):
            render.draw_fighter(canvas, animations[i], fighter)
            render.draw_shield(canvas, shield_frames, fighter)
        for proj in state.projectiles:
            render.draw_projectile(canvas, state.fighters, proj)
        if show_hitbox:
            for fighter in state.fighters:
                render.draw_hitbox(canvas, fighter)
                render.draw_attack_hitbox(canvas, fighter)
            for proj in state.projectiles:
                render.draw_projectile_hitbox(canvas, state.fighters, proj)
        render.draw_hud(canvas, font, state, keyboard.SKILL_LABELS)
        render.draw_ko(canvas, font_big, font, state)

        window.blit(canvas, (0, 0))
        pygame.display.flip()

        # 4. 控制速度
        clock.tick(config.FPS)

    pygame.quit()


if __name__ == "__main__":
    main()