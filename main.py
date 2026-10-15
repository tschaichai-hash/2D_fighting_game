import pygame
import config

def main():
    pygame.init()
    window = pygame.display.set_mode((config.INTERNAL_WIDTH, config.INTERNAL_HEIGHT), pygame.RESIZABLE)
    pygame.display.set_caption("Final Project") # 之後再想要取甚麼名字
    clock = pygame.time.Clock()
    running = True
    canvas = pygame.Surface((config.INTERNAL_WIDTH, config.INTERNAL_HEIGHT))
    while running:
        events = pygame.event.get()
        for event in events:
            if event.type == pygame.QUIT:
                running = False
        # 這裡會放update logic
        # 這裡會放rendering logic
        clock.tick(config.FPS)
    pygame.quit()


if __name__ == "__main__":
    main()
