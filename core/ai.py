"""Boss 的 AI。純邏輯，不依賴 pygame。

AI 的輸出跟玩家鍵盤一樣，是一個整數（bitmask）：按了哪些鍵。
所以 Boss 和玩家走完全相同的規則，之後回放、網路對戰都不用特別處理 AI。

行為由 config.DIFFICULTIES 的參數決定，不同難度只是不同的數字。
"""
from dataclasses import replace
import config
from core.chars import char_of, center_x, hitbox_size, size_mult
from core.rng import rand_below
from core.state import AIState

FREE = ("idle", "walk")


def _melee_range(boss, target, spec):
    """近戰範圍（兩人中心的水平距離）：Boss 半寬 + 斬擊長度 + 對手半寬。超過這個距離揮了也打不到。"""
    reach = spec["reach"] * size_mult(boss)
    return (hitbox_size(boss)[0] // 2 + reach
            + hitbox_size(target)[0] // 2)


def _ready(boss, name):
    return boss.cooldowns[char_of(boss)["skill_order"].index(name)] == 0


def _pick(weights, rng):
    """依權重隨機挑一個。weights 是 [(名稱, 權重), ...]，回傳 (名稱, 新種子)。"""
    weights = [(name, w) for name, w in weights if w > 0]
    total = sum(w for _, w in weights)
    if total == 0:
        return "idle", rng
    roll, rng = rand_below(rng, total)
    for name, w in weights:
        if roll < w:
            return name, rng
        roll -= w
    return "idle", rng


def _choose_plan(boss, target, dist, p, rng):
    c = char_of(boss)
    melee, ranged = c["ai"]["melee"], c["ai"]["ranged"]
    in_melee = dist <= _melee_range(boss, target, c["skills"][melee])

    if in_melee:
        weights = [(melee, p["attack_weight"] if _ready(boss, melee) else 0),
                   (ranged, p["ranged_weight"] // 2 if _ready(boss, ranged) else 0),
                   ("retreat", p["retreat_weight"]),
                   ("idle", p["idle_weight"])]
    else:
        weights = [("approach", p["approach_weight"]),
                   (ranged, p["ranged_weight"] if _ready(boss, ranged) and dist >= p["ranged_min_dist"] else 0),
                   ("idle", p["idle_weight"])]
    return _pick(weights, rng)


def decide(state):
    """每一幀呼叫一次。回傳 (Boss 這一幀的輸入整數, 新的 AIState, 新的亂數種子)。"""
    boss = state.fighters[state.ai_index]
    target = state.fighters[1 - state.ai_index]
    c = char_of(boss)
    p = config.DIFFICULTIES[state.difficulty]
    ai, rng = state.ai, state.rng
    timer = max(0, ai.timer - 1)

    # 出招中、受擊中、死亡：不下任何指令；對手倒了也不再行動
    if boss.action not in FREE or target.action == "death":
        return 0, AIState(timer=timer, plan="idle"), rng

    dist = abs(center_x(target) - center_x(boss))
    toward = config.INPUT_RIGHT if center_x(target) > center_x(boss) else config.INPUT_LEFT
    away = config.INPUT_LEFT if toward == config.INPUT_RIGHT else config.INPUT_RIGHT

    plan = ai.plan
    if timer == 0:
        plan, rng = _choose_plan(boss, target, dist, p, rng)
        timer = p["think_interval"]

    inputs = 0
    if plan == "approach":
        stop = _melee_range(boss, target, c["skills"][c["ai"]["melee"]]) - 40
        if dist > stop:                      # 走到近戰範圍內就停下來，不會一直貼上去
            inputs = toward
    elif plan == "retreat":
        inputs = away
    elif plan in c["skills"]:
        inputs = c["skills"][plan]["input"]  # 按下技能鍵（下一幀 Boss 進入出招狀態，計畫就結束）
    return inputs, AIState(timer=timer, plan=plan), rng