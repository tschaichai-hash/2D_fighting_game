"""遊戲狀態（純資料）。這個檔案不可以 import pygame。
frozen=True：建立後不能被修改，要「改」就用 dataclasses.replace 產生新的一份。
"""
from dataclasses import dataclass
import config


@dataclass(frozen=True)
class Fighter:
    x: int                                   # 判定框左上角 x
    y: int                                   # 判定框左上角 y
    facing: int = config.FACING_RIGHT        # 面向：1 右、-1 左
    action: str = "idle"                     # idle / walk / attack1~3 / hurt / death
    action_frame: int = 0                    # 這個動作已經進行幾幀
    health: int = config.MAX_HEALTH
    energy: int = config.MAX_ENERGY
    energy_timer: int = 0                    # 衝能回復用的計時（幀）
    cooldowns: tuple = (0, 0, 0)             # 三個技能剩餘冷卻幀數，順序同 config.SKILL_ORDER
    attack_hit: bool = False                 # 這一次攻擊是否已經命中過（避免同一招重複判定）
    dot_frames_left: int = 0                 # 持續傷害（DoT）剩餘幀數


@dataclass(frozen=True)
class Projectile:
    x: int                                   # 箭的左邊 x
    y: int                                   # 箭的高度（垂直中心線）
    direction: int                           # 飛行方向：1 右、-1 左
    owner: int                               # 發射者在 fighters 裡的索引
    skill: str = "attack3"


@dataclass(frozen=True)
class GameState:
    fighters: tuple
    projectiles: tuple = ()
    frame: int = 0