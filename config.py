INTERNAL_WIDTH = 960
INTERNAL_HEIGHT = 540
FPS = 60
GROUND_Y = 440

BACKGROUND_COLOR = (0, 0, 0)
GROUND_COLOR = (255, 255, 255)
FIGHTER_COLOR = (255, 0, 0)
HITBOX_COLOR = (255, 60, 60)

FIGHTER_WIDTH = 50
FIGHTER_HEIGHT = 105
MOVE_SPEED = 6
FACING_RIGHT = 1
FACING_LEFT = -1

INPUT_LEFT  = 1 << 0
INPUT_RIGHT = 1 << 1
INPUT_UP    = 1 << 2
INPUT_DOWN  = 1 << 3
INPUT_PUNCH = 1 << 4
INPUT_KICK  = 1 << 5

SPRITE_SCALE = 5
SPRITE_FRAME_SIZE = 100
SPRITE_ANCHOR_X = 49
SPRITE_ANCHOR_Y = 60

CHARACTER_DIR = "asset/character"

ANIMATIONS_FILE = {
    "idle":    {"file": "Soldier_Idle.png",    "hold": 8},
    "walk":    {"file": "Soldier_Walk.png",    "hold": 5},
    "attack1": {"file": "Soldier_Attack01.png", "hold": 4},
    "attack2": {"file": "Soldier_Attack02.png", "hold": 4},
    "attack3": {"file": "Soldier_Attack03.png", "hold": 4},
    "hurt":    {"file": "Soldier_Hurt.png",    "hold": 6},
    "death":   {"file": "Soldier_Death.png",   "hold": 8},
}

BACKGROUND_DIR = "asset/background"

BACKGROUND_FILE = "bg_stage1.png"

SHOW_GROUND_LINE = True  
DEBUG_INPUT = False