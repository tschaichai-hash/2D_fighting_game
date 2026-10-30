import pygame
import config

KEY_MAP_P1 = {
    config.INPUT_LEFT:  pygame.K_a,
    config.INPUT_RIGHT: pygame.K_d,
    config.INPUT_UP:    pygame.K_SPACE,
    config.INPUT_DOWN:  pygame.K_DOWN,
    config.INPUT_PUNCH: pygame.K_j,
    config.INPUT_KICK:  pygame.K_k,
}


def read_input(key_map=KEY_MAP_P1):
    pressed = pygame.key.get_pressed()
    result = 0
    for flag, key in key_map.items():
        if pressed[key]:
            result |= flag
    return result
