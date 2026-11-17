"""遊戲邏輯。這個檔案不可以 import pygame。
原則：輸入什麼、輸出什麼，不改全域變數，不讀時間，不用隨機。
"""
from dataclasses import replace
import config
from core.collision import rects_overlap
from core.state import Fighter, Projectile, GameState


# ---------------------------------------------------------------- 小工具
def anim_length(name):
    """一個動作總共幾幀 = 格數 x 每格停幾幀。"""
    info = config.ANIMATIONS[name]
    return info["frames"] * info["hold"]


def body_rect(fighter):
    return (fighter.x, fighter.y, config.FIGHTER_WIDTH, config.FIGHTER_HEIGHT)


def get_direction(inputs):
    """右 +1、左 -1、同按或都沒按 0。"""
    right = 1 if inputs & config.INPUT_RIGHT else 0
    left = 1 if inputs & config.INPUT_LEFT else 0
    return right - left


def move_x(x, inputs):
    """根據這一幀的輸入，回傳新的 x 座標（整數）。"""
    x = x + get_direction(inputs) * config.MOVE_SPEED
    return max(0, min(x, config.INTERNAL_WIDTH - config.FIGHTER_WIDTH))


def attack_hitbox(fighter):
    """近戰技能「有判定」的那段幀才回傳攻擊框，否則回傳 None。
    攻擊框 = 角色判定框 + 往面向方向多伸出 reach（斬擊長度）。
    """
    spec = config.SKILLS.get(fighter.action)
    if spec is None or spec["type"] != "melee":
        return None
    hold = config.ANIMATIONS[fighter.action]["hold"]
    start, end = spec["active_frames"][0] * hold, spec["active_frames"][1] * hold
    if not (start <= fighter.action_frame < end):
        return None
    reach = spec["reach"]
    if fighter.facing == config.FACING_RIGHT:
        return (fighter.x, fighter.y, config.FIGHTER_WIDTH + reach, config.FIGHTER_HEIGHT)
    return (fighter.x - reach, fighter.y, config.FIGHTER_WIDTH + reach, config.FIGHTER_HEIGHT)


def arrow_rect(arrow):
    return (arrow.x, arrow.y - config.ARROW_HEIGHT // 2, config.ARROW_LENGTH, config.ARROW_HEIGHT)


# ---------------------------------------------------------------- 單一角色
def update_fighter(fighter, inputs):
    """一幀的更新：輸入 + 舊狀態 -> 新狀態。只處理「自己」的事（移動、施放、計時）。"""
    f = fighter
    if f.action == "death":
        return replace(f, action_frame=f.action_frame + 1)

    # --- 計時類：冷卻、衝能回復、持續傷害 ---
    cooldowns = tuple(max(0, c - 1) for c in f.cooldowns)

    energy, energy_timer = f.energy, f.energy_timer
    if energy < config.MAX_ENERGY:
        energy_timer += 1
        if energy_timer >= config.ENERGY_REGEN_INTERVAL:
            energy = min(config.MAX_ENERGY, energy + config.ENERGY_REGEN_AMOUNT)
            energy_timer = 0
    else:
        energy_timer = 0

    health, dot = f.health, f.dot_frames_left
    if dot > 0:
        dot -= 1
        if dot % config.FPS == 0:        # 每滿 1 秒跳一次
            health -= config.SKILLS["attack3"]["dot_per_second"]
    if health <= 0:
        return replace(f, health=0, energy=energy, energy_timer=energy_timer, cooldowns=cooldowns,
                       dot_frames_left=0, action="death", action_frame=0, attack_hit=False)

    f = replace(f, health=health, energy=energy, energy_timer=energy_timer,
                cooldowns=cooldowns, dot_frames_left=dot)

    # --- 動作 ---
    action, frame, attack_hit = f.action, f.action_frame, f.attack_hit
    facing, x = f.facing, f.x

    if action in config.SKILLS:                      # 施放中：不能移動，播完回待機
        frame += 1
        if frame >= anim_length(action):
            action, frame, attack_hit = "idle", 0, False
    elif action == "hurt":                           # 受擊僵直：播完回待機
        frame += 1
        if frame >= anim_length("hurt"):
            action, frame = "idle", 0
    else:                                            # 自由狀態：待機 / 走路 / 可以施放技能
        direction = get_direction(inputs)
        if direction != 0:
            facing = direction

        for index, name in enumerate(config.SKILL_ORDER):
            spec = config.SKILLS[name]
            if (inputs & spec["input"]) and f.cooldowns[index] == 0 and f.energy >= spec["cost"]:
                new_cooldowns = list(f.cooldowns)
                new_cooldowns[index] = round(spec["cooldown"] * config.FPS)
                return replace(f, facing=facing, action=name, action_frame=0, attack_hit=False,
                               energy=f.energy - spec["cost"], cooldowns=tuple(new_cooldowns))

        new_action = "walk" if direction != 0 else "idle"
        frame = frame + 1 if new_action == action else 0
        action = new_action
        x = move_x(f.x, inputs)

    return replace(f, x=x, facing=facing, action=action, action_frame=frame, attack_hit=attack_hit)


# ---------------------------------------------------------------- 命中結算
def apply_hit(target, damage):
    """直接傷害：扣血，沒死就進入受擊僵直，死了就進入死亡。"""
    health = max(0, target.health - damage)
    if health == 0:
        return replace(target, health=0, action="death", action_frame=0,
                       attack_hit=False, dot_frames_left=0)
    return replace(target, health=health, action="hurt", action_frame=0, attack_hit=False)


def apply_dot(target, spec):
    """持續傷害：持續秒數 = 總傷害 // 每秒傷害。再次命中會重新計時（不疊加）。"""
    seconds = spec["damage"] // spec["dot_per_second"]
    return replace(target, dot_frames_left=seconds * config.FPS)


def make_arrow(fighter, owner, spec):
    """在角色面前產生一支箭。高度由素材裡箭的像素列換算出來。"""
    center_x = fighter.x + config.FIGHTER_WIDTH // 2
    foot_y = fighter.y + config.FIGHTER_HEIGHT
    y = foot_y - (config.SPRITE_ANCHOR_Y - config.ARROW_SPRITE_Y) * config.SPRITE_SCALE
    if fighter.facing == config.FACING_RIGHT:
        x = center_x + config.ARROW_SPAWN_OFFSET
    else:
        x = center_x - config.ARROW_SPAWN_OFFSET - config.ARROW_LENGTH
    return Projectile(x=x, y=y, direction=fighter.facing, owner=owner)


# ---------------------------------------------------------------- 整個遊戲
def new_game(ground_y=config.GROUND_Y):
    y = ground_y - config.FIGHTER_HEIGHT
    p1 = Fighter(x=200, y=y, facing=config.FACING_RIGHT)
    p2 = Fighter(x=700, y=y, facing=config.FACING_LEFT)
    return GameState(fighters=(p1, p2))


def step_game(state, inputs):
    """step(state, inputs) -> state。inputs 是每位角色一個整數（bitmask）的 tuple。"""
    # 1. 每個角色各自更新
    fighters = [update_fighter(f, i) for f, i in zip(state.fighters, inputs)]
    projectiles = list(state.projectiles)

    # 2. 放箭：動畫進行到「放箭那一格」的第一幀時產生
    for index, f in enumerate(fighters):
        spec = config.SKILLS.get(f.action)
        if spec and spec["type"] == "ranged":
            release = spec["release_frame"] * config.ANIMATIONS[f.action]["hold"]
            if f.action_frame == release:
                projectiles.append(make_arrow(f, index, spec))

    # 3. 近戰命中：先全部用「這一幀開頭的快照」判定，再一起套用，這樣雙方同時出招才公平
    snapshot = tuple(fighters)
    hits = []                                        # (攻擊者索引, 目標索引, 傷害)
    for i, attacker in enumerate(snapshot):
        box = attack_hitbox(attacker)
        if box is None or attacker.attack_hit:
            continue
        for j, target in enumerate(snapshot):
            if j == i or target.action == "death":
                continue
            if rects_overlap(box, body_rect(target)):
                hits.append((i, j, config.SKILLS[attacker.action]["damage"]))
                break
    for i, j, damage in hits:
        fighters[i] = replace(fighters[i], attack_hit=True)
        fighters[j] = apply_hit(fighters[j], damage)

    # 4. 弓箭：移動、掃掠式碰撞（把「上一幀位置到這一幀位置」整段都檢查，箭再快也不會穿過）
    spec3 = config.SKILLS["attack3"]
    alive = []
    for arrow in projectiles:
        new_x = arrow.x + arrow.direction * config.ARROW_SPEED
        moved = replace(arrow, x=new_x)
        sweep = (min(arrow.x, new_x), arrow.y - config.ARROW_HEIGHT // 2,
                 config.ARROW_LENGTH + abs(new_x - arrow.x), config.ARROW_HEIGHT)
        hit = False
        for j, target in enumerate(fighters):
            if j == arrow.owner or target.action == "death":
                continue
            if rects_overlap(sweep, body_rect(target)):
                fighters[j] = apply_dot(fighters[j], spec3)
                hit = True
                break
        off_screen = new_x + config.ARROW_LENGTH < 0 or new_x > config.INTERNAL_WIDTH
        if not hit and not off_screen:
            alive.append(moved)

    return GameState(fighters=tuple(fighters), projectiles=tuple(alive), frame=state.frame + 1)