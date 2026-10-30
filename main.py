import pygame
import config

def main():
    pygame.init()
    pygame.display.set_caption("Final Project") # 之後再想要取甚麼名字
    window = pygame.display.set_mode((960, 540))
    canvas = pygame.Surface((config.INTERNAL_WIDTH, config.INTERNAL_HEIGHT))
    clock = pygame.time.Clock()
    fighter_x = 200
    fighter_y = config.GROUND_Y-config.FIGHTER_HEIGHT
    running = True

    while running:
        events = pygame.event.get()
        for event in events:
            if event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
                running = False
        # 這裡會放update logic
        
        # 這裡會放rendering logic
        canvas.fill(config.BACKGROUND_COLOR)
        pygame.draw.line(canvas, config.GROUND_COLOR, (0, config.GROUND_Y), (config.INTERNAL_WIDTH, config.GROUND_Y), 2)
        pygame.draw.rect(canvas, config.FIGHTER_COLOR, (fighter_x, fighter_y, config.FIGHTER_WIDTH, config.FIGHTER_HEIGHT))
        window.blit(canvas, (0, 0))
        
        pygame.display.flip()
        clock.tick(config.FPS)
    
    pygame.quit()


if __name__ == "__main__":
    main()
