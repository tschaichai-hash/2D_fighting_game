from dataclasses import dataclass
import config


@dataclass(frozen=True)
class Fighter:
    x: int                              # 判定框左上角 x
    y: int                              # 判定框左上角 y
    facing: int = config.FACING_RIGHT   # 面向：1 右、-1 左
    action: str = "idle"                # 目前動作名稱（對應 config.ANIMATIONS 的名字）
    action_frame: int = 0               # 這個動作已經進行幾幀