"""遊戲邏輯。這個檔案不可以 import pygame。
原則：輸入什麼、輸出什麼，不改全域變數，不讀時間，不用隨機（亂數用 core/rng.py，種子存在狀態裡）。
"""
from dataclasses import replace
import config
from core import ai
from core.chars import char_of, body_rect, center_x, hitbox_size, floor_y, anim_length
from core.collision import rects_overlap
from core.state import Projectile, GameState, AIState, make_fighter

BLOCKABLE = ("idle", "walk", "block")      # 這些狀態下按住「後」才能防禦（出招中、受擊中、空中都不行）


# ---------------------------------------------------------------- 小工具
def get_direction(inputs):
    """右 +1、左 -1、同按或都沒按 0。"""
    right = 1 if inputs & config.INPUT_RIGHT else 0
    left = 1 if inputs & config.INPUT_LEFT else 0
    return right - left


def move_x(fighter, inputs):
    """這一幀的輸入 -> 新的 x（整數）。速度 = 角色速度 x 速度倍率。"""
    c = char_of(fighter)
    speed = c["move_speed"] * fighter.speed_pct // 100
    x = fighter.x + get_direction(inputs) * speed
    return max(0, min(x, config.INTERNAL_WIDTH - c["hitbox"][0]))


def attack_hitbox(fighter):
    """近戰技能「有判定」的那段幀才回傳攻擊框，否則回傳 None。
    攻擊框 = 角色判定框 + 往面向方向多伸出 reach（斬擊長度）；技能可以用 height 指定更高的判定。
    """
    c = char_of(fighter)
    spec = c["skills"].get(fighter.action)
    if spec is None or spec["type"] != "melee":
        return None
    hold = c["animations"][fighter.action]["hold"]
    start, end = spec["active_frames"][0] * hold, spec["active_frames"][1] * hold
    if not (start <= fighter.action_frame < end):
        return None
    w, h = c["hitbox"]
    height = spec.get("height", h)
    y = fighter.y + h - height                       # 底部對齊腳底，往上長高
    reach = spec["reach"]
    if fighter.facing == config.FACING_RIGHT:
        return (fighter.x, y, w + reach, height)
    return (fighter.x - reach, y, w + reach, height)


def projectile_config(fighters, arrow):
    return char_of(fighters[arrow.owner])["skills"][arrow.skill]["projectile"]


def projectile_rect(arrow, cfg):
    return (arrow.x, arrow.y - cfg["height"] // 2, cfg["length"], cfg["height"])


# ---------------------------------------------------------------- 單一角色
def apply_gravity(fighter, ground_y):
    """垂直物理（全整數）：離地就加重力並移動，碰到地板就停住。所有狀態都會受重力影響。"""
    floor = floor_y(fighter, ground_y)
    if fighter.y >= floor and fighter.vy >= 0:
        return replace(fighter, y=floor, vy=0)
    vy = fighter.vy + config.GRAVITY
    y = fighter.y + vy
    if y >= floor:
        return replace(fighter, y=floor, vy=0)
    return replace(fighter, y=y, vy=vy)


def update_fighter(fighter, inputs, ground_y=config.GROUND_Y, opponent_cx=None):
    """一幀的更新：輸入 + 舊狀態 -> 新狀態。先處理動作邏輯，最後套用重力。
    opponent_cx：對手的中心 x，站在地上時用來自動面向對手。
    """
    return apply_gravity(_update_logic(fighter, inputs, ground_y, opponent_cx), ground_y)


def _update_logic(fighter, inputs, ground_y, opponent_cx):
    f = fighter
    c = char_of(f)
    if f.action == "death":
        return replace(f, action_frame=f.action_frame + 1)

    # --- 計時類：冷卻、衝能回復、持續傷害 ---
    cooldowns = tuple(max(0, v - 1) for v in f.cooldowns)

    energy, energy_timer = f.energy, f.energy_timer
    if c["uses_energy"]:
        if energy < c["max_energy"]:
            energy_timer += 1
            if energy_timer >= config.ENERGY_REGEN_INTERVAL:
                energy = min(c["max_energy"], energy + config.ENERGY_REGEN_AMOUNT)
                energy_timer = 0
        else:
            energy_timer = 0

    health, dot = f.health, f.dot_frames_left
    if dot > 0:
        dot -= 1
        if dot % config.FPS == 0:                    # 每滿 1 秒跳一次
            health -= f.dot_per_tick
    if health <= 0:
        return replace(f, health=0, energy=energy, energy_timer=energy_timer, cooldowns=cooldowns,
                       dot_frames_left=0, action="death", action_frame=0, attack_hit=False)

    f = replace(f, health=health, energy=energy, energy_timer=energy_timer,
                cooldowns=cooldowns, dot_frames_left=dot)

    # --- 動作 ---
    action, frame, attack_hit = f.action, f.action_frame, f.attack_hit
    facing, x, vy = f.facing, f.x, f.vy

    if action in c["skills"]:                        # 施放中：不能移動，播完回待機
        frame += 1
        if frame >= anim_length(f.character, action):
            action, frame, attack_hit = "idle", 0, False
    elif action == "hurt":                           # 受擊僵直
        frame += 1
        if frame >= anim_length(f.character, "hurt"):
            action, frame = "idle", 0
    elif action == "block":                          # 防禦成立：停在原地不能動，時間到才解除
        frame += 1
        if frame >= config.BLOCKSTUN_FRAMES:
            action, frame = "idle", 0
    else:                                            # 自由狀態：待機 / 走路 / 跳躍
        direction = get_direction(inputs)
        on_ground = f.y >= floor_y(f, ground_y)

        if on_ground and opponent_cx is not None:    # 站在地上時一律面向對手（空中維持原本的面向）
            mine = center_x(f)
            if opponent_cx > mine:
                facing = config.FACING_RIGHT
            elif opponent_cx < mine:
                facing = config.FACING_LEFT

        if on_ground:                                # 技能只能在地面施放；同時按技能和跳躍時，技能優先
            for index, name in enumerate(c["skill_order"]):
                spec = c["skills"][name]
                affordable = (not c["uses_energy"]) or f.energy >= spec["cost"]
                if (inputs & spec["input"]) and f.cooldowns[index] == 0 and affordable:
                    new_cooldowns = list(f.cooldowns)
                    new_cooldowns[index] = round(spec["cooldown"] * config.FPS) * f.cooldown_pct // 100
                    spent = spec["cost"] if c["uses_energy"] else 0
                    return replace(f, facing=facing, action=name, action_frame=0, attack_hit=False,
                                   energy=f.energy - spent, cooldowns=tuple(new_cooldowns))
            if c["can_jump"] and (inputs & config.INPUT_UP):
                vy = config.JUMP_SPEED               # 起跳：給一個向上的初速，之後交給重力

        airborne = vy != 0 or not on_ground
        if airborne:
            new_action = "jump"
        elif direction != 0:
            new_action = "walk"
        else:
            new_action = "idle"
        frame = frame + 1 if new_action == action else 0
        action = new_action
        x = move_x(f, inputs)                        # 空中也可以左右移動

    return replace(f, x=x, vy=vy, facing=facing, action=action, action_frame=frame, attack_hit=attack_hit)


# ---------------------------------------------------------------- 命中結算
def is_blocking(target, target_inputs, ground_y):
    """這一幀被打到的瞬間，有沒有按住「遠離對手」的方向？（站在地面、沒在出招才算）"""
    if not char_of(target)["can_block"] or target.action not in BLOCKABLE:
        return False
    if target.y < floor_y(target, ground_y):
        return False
    direction = get_direction(target_inputs)
    return direction != 0 and direction == -target.facing


def scaled(attacker, damage):
    return max(1, damage * attacker.damage_pct // 100)


def apply_hit(target, damage, blocked):
    """直接傷害。防禦成立：不扣血，進入防禦硬直。沒擋到：扣血，沒死就受擊僵直（有 super_armor 的出招中不會被打斷）。"""
    if blocked:
        chip = damage * config.BLOCK_CHIP_PCT // 100          # 擦傷（預設 0）
        health = max(0, target.health - chip)
        if health == 0:
            return replace(target, health=0, action="death", action_frame=0,
                           attack_hit=False, dot_frames_left=0)
        return replace(target, health=health, action="block", action_frame=0, attack_hit=False)
    health = max(0, target.health - damage)
    if health == 0:
        return replace(target, health=0, action="death", action_frame=0,
                       attack_hit=False, dot_frames_left=0)
    if char_of(target)["super_armor"] and target.action in char_of(target)["skills"]:
        return replace(target, health=health)
    return replace(target, health=health, action="hurt", action_frame=0, attack_hit=False)


def apply_dot(target, spec, attacker):
    """持續傷害：持續秒數 = 總傷害 // 每秒傷害。再次命中會重新計時（不疊加）。"""
    seconds = spec["damage"] // spec["dot_per_second"]
    return replace(target, dot_frames_left=seconds * config.FPS,
                   dot_per_tick=scaled(attacker, spec["dot_per_second"]))


def make_projectile(fighter, owner, skill):
    cfg = char_of(fighter)["skills"][skill]["projectile"]
    w, h = hitbox_size(fighter)
    foot_y = fighter.y + h
    y = foot_y - cfg["y_above_foot"]
    cx = center_x(fighter)
    if fighter.facing == config.FACING_RIGHT:
        x = cx + cfg["spawn_offset"]
    else:
        x = cx - cfg["spawn_offset"] - cfg["length"]
    return Projectile(x=x, y=y, direction=fighter.facing, owner=owner, skill=skill)


# ---------------------------------------------------------------- 整個遊戲
def new_game(difficulty=config.DEFAULT_DIFFICULTY, ground_y=config.GROUND_Y):
    d = config.DIFFICULTIES[difficulty]
    sw, sh = config.CHARACTERS["soldier"]["hitbox"]
    bw, bh = config.CHARACTERS["boss"]["hitbox"]
    p1 = make_fighter("soldier", 200, ground_y - sh, config.FACING_RIGHT)
    boss = make_fighter("boss", config.INTERNAL_WIDTH - bw - 80, ground_y - bh, config.FACING_LEFT,
                        max_health=d["boss_health"], damage_pct=d["damage_pct"],
                        speed_pct=d["speed_pct"], cooldown_pct=d["cooldown_pct"])
    return GameState(fighters=(p1, boss), ground_y=ground_y, difficulty=difficulty, ai_index=1,
                     ai=AIState(timer=d["start_delay"], plan="idle"), rng=config.RNG_SEED)


def step_vs_ai(state, player_inputs):
    """玩家輸入 -> Boss 由 AI 決定 -> 推進一幀。回放只需要記錄玩家輸入。"""
    ai_inputs, new_ai, new_rng = ai.decide(state)
    state = replace(state, ai=new_ai, rng=new_rng)
    inputs = [0] * len(state.fighters)
    inputs[1 - state.ai_index] = player_inputs
    inputs[state.ai_index] = ai_inputs
    return step_game(state, tuple(inputs))


def step_game(state, inputs):
    """step(state, inputs) -> state。inputs 是每位角色一個整數（bitmask）的 tuple。"""
    ground_y = state.ground_y
    old = state.fighters

    # 1. 每個角色各自更新（站在地上時自動面向對手）
    fighters = []
    for i, (f, inp) in enumerate(zip(old, inputs)):
        opponent_cx = center_x(old[1 - i]) if len(old) == 2 else None
        fighters.append(update_fighter(f, inp, ground_y, opponent_cx))
    projectiles = list(state.projectiles)

    # 2. 放出飛行道具：動畫進行到「放出那一格」的第一幀時產生
    for index, f in enumerate(fighters):
        c = char_of(f)
        spec = c["skills"].get(f.action)
        if spec and spec["type"] == "ranged":
            release = spec["release_frame"] * c["animations"][f.action]["hold"]
            if f.action_frame == release:
                projectiles.append(make_projectile(f, index, f.action))

    # 3. 近戰命中：先全部用「這一幀開頭的快照」判定，再一起套用，這樣雙方同時出招才公平
    snapshot = tuple(fighters)
    hits = []                                        # (攻擊者, 目標, 傷害, 是否被擋)
    for i, attacker in enumerate(snapshot):
        box = attack_hitbox(attacker)
        if box is None or attacker.attack_hit:
            continue
        for j, target in enumerate(snapshot):
            if j == i or target.action == "death":
                continue
            if rects_overlap(box, body_rect(target)):
                damage = scaled(attacker, char_of(attacker)["skills"][attacker.action]["damage"])
                hits.append((i, j, damage, is_blocking(target, inputs[j], ground_y)))
                break
    for i, j, damage, blocked in hits:
        fighters[i] = replace(fighters[i], attack_hit=True)
        fighters[j] = apply_hit(fighters[j], damage, blocked)

    # 4. 飛行道具：移動、掃掠式碰撞（把「上一幀位置到這一幀位置」整段都檢查，再快也不會穿過）
    alive = []
    for arrow in projectiles:
        cfg = projectile_config(fighters, arrow)
        spec = char_of(fighters[arrow.owner])["skills"][arrow.skill]
        attacker = fighters[arrow.owner]
        new_x = arrow.x + arrow.direction * cfg["speed"]
        sweep = (min(arrow.x, new_x), arrow.y - cfg["height"] // 2,
                 cfg["length"] + abs(new_x - arrow.x), cfg["height"])
        hit = False
        for j, target in enumerate(fighters):
            if j == arrow.owner or target.action == "death":
                continue
            if rects_overlap(sweep, body_rect(target)):
                blocked = is_blocking(target, inputs[j], ground_y)
                if blocked:
                    fighters[j] = apply_hit(target, scaled(attacker, spec["damage"]), True)
                elif "dot_per_second" in spec:
                    fighters[j] = apply_dot(target, spec, attacker)
                else:
                    fighters[j] = apply_hit(target, scaled(attacker, spec["damage"]), False)
                hit = True
                break
        off_screen = new_x + cfg["length"] < 0 or new_x > config.INTERNAL_WIDTH
        if not hit and not off_screen:
            alive.append(replace(arrow, x=new_x))

    return replace(state, fighters=tuple(fighters), projectiles=tuple(alive), frame=state.frame + 1)