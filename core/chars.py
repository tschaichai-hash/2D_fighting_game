"""角色資料的查詢小工具（純函式，不依賴 pygame）。"""
import config


def char_of(fighter):
    return config.CHARACTERS[fighter.character]


def hitbox_size(fighter):
    return char_of(fighter)["hitbox"]


def body_rect(fighter):
    w, h = hitbox_size(fighter)
    return (fighter.x, fighter.y, w, h)


def center_x(fighter):
    return fighter.x + hitbox_size(fighter)[0] // 2


def floor_y(fighter, ground_y):
    """角色站在地面時，判定框左上角的 y。"""
    return ground_y - hitbox_size(fighter)[1]


def anim_length(character, action):
    """一個動作總共幾幀 = 格數 x 每格停幾幀。"""
    info = config.CHARACTERS[character]["animations"][action]
    return info["frames"] * info["hold"]
