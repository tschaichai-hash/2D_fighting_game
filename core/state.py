"""遊戲狀態（純資料）。這個檔案不可以 import pygame。
frozen=True：建立後不能被修改，要「改」就用 dataclasses.replace 產生新的一份。
"""
from dataclasses import dataclass
import config


@dataclass(frozen=True)
class Fighter:
    x: int                                   # 判定框左上角 x
    y: int                                   # 判定框左上角 y
    character: str                           # config.CHARACTERS 的名字
    max_health: int
    health: int
    facing: int = config.FACING_RIGHT        # 面向：1 右、-1 左（站在地上時會自動面向對手）
    action: str = "idle"                     # idle / walk / jump / block / attack1 / skill1 / skill2 / hurt / death
    action_frame: int = 0                    # 這個動作已經進行幾幀
    vy: int = 0                              # 垂直速度（負數 = 往上）
    energy: int = 0
    energy_timer: int = 0                    # 衝能回復用的計時（幀）
    cooldowns: tuple = ()                    # 各技能剩餘冷卻幀數，順序同 skill_order
    attack_hit: bool = False                 # 這一次攻擊是否已經命中（或被擋）過
    dot_frames_left: int = 0                 # 持續傷害（DoT）剩餘幀數
    dot_per_tick: int = 0                    # DoT 每秒跳多少
    damage_pct: int = 100                    # 我方造成傷害的倍率（Boss 難度用）
    speed_pct: int = 100                     # 移動速度倍率
    jump_pct: int = 100                      # 起跳速度倍率
    cooldown_pct: int = 100                  # 冷卻倍率
    melee_bonus: int = 0                     # 近戰固定加傷（匕首、戰斧、紅寶石戒指）
    ranged_bonus: int = 0                    # 遠程直擊固定加傷（十字弩、紅寶石戒指，不含 DoT）
    dot_bonus: int = 0                       # DoT 每秒固定加傷（紅寶石戒指）
    cd_buff_frames: int = 0                  # 藍藥水剩餘幀數（技能 CD 減半，不含普攻）
    energy_buff_frames: int = 0              # 綠藥水剩餘幀數（能量回復速度翻倍）
    dot_buff_frames: int = 0                 # 紫藥水剩餘幀數（DoT 傷害 *3）
    enraged: bool = False                    # 是否處於狂暴狀態（身形變大 2 倍、傷害 1.5 倍、紅光閃爍）


def make_fighter(character, x, y, facing, max_health=None, **overrides):
    c = config.CHARACTERS[character]
    hp = c["max_health"] if max_health is None else max_health
    return Fighter(x=x, y=y, character=character, max_health=hp, health=hp, facing=facing,
                   energy=c["max_energy"] if c["uses_energy"] else 0,
                   cooldowns=(0,) * len(c["skill_order"]), **overrides)


@dataclass(frozen=True)
class Projectile:
    x: int                                   # 左邊 x
    y: int                                   # 垂直中心線
    direction: int                           # 飛行方向：1 右、-1 左
    owner: int                               # 發射者在 fighters 裡的索引
    skill: str                               # 哪一個技能放出來的


@dataclass(frozen=True)
class AIState:
    timer: int = 0                           # 還要幾幀才重新決定
    plan: str = "idle"                       # idle / approach / retreat / 技能名稱


@dataclass(frozen=True)
class GameState:
    fighters: tuple
    projectiles: tuple = ()
    frame: int = 0
    ground_y: int = config.GROUND_Y          # 地板高度放在狀態裡，邏輯層才不用去查「現在是哪一關」
    difficulty: str = config.DEFAULT_DIFFICULTY
    ai_index: int = 1                        # 哪一個角色由 AI 控制
    ai: AIState = AIState()
    rng: int = config.RNG_SEED