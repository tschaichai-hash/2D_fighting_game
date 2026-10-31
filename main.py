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
    background = assets.load_background()

    fighter = Fighter(x=200, y=config.GROUND_Y - config.FIGHTER_HEIGHT)
    show_hitbox = True
    show_ground_line = config.SHOW_GROUND_LINE
    last_inputs = 0
    running = True

    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
                running = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_F1:
                show_hitbox = not show_hitbox
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_F2:
                show_ground_line = not show_ground_line

        inputs = keyboard.read_input()
        fighter = step.update_fighter(fighter, inputs)

        if config.DEBUG_INPUT and inputs != last_inputs:
            print(f"{inputs:06b}")
        last_inputs = inputs

        render.draw_background(canvas, background)
        if show_ground_line:
            pygame.draw.line(canvas, config.GROUND_COLOR, (0, config.GROUND_Y), (config.INTERNAL_WIDTH, config.GROUND_Y), 2)
        render.draw_fighter(canvas, animations, fighter)
        if show_hitbox:
            render.draw_hitbox(canvas, fighter)
        window.blit(canvas, (0, 0))
        pygame.display.flip()

        clock.tick(config.FPS)

    pygame.quit()


if __name__ == "__main__":
    main()