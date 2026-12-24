"""遊戲邏輯。這個檔案不可以 import pygame。
原則：輸入什麼、輸出什麼，不改全域變數，不讀時間，不用隨機（亂數用 core/rng.py，種子存在狀態裡）。
"""
from dataclasses import replace
import config
from core import ai
from core.chars import char_of, body_rect, center_x, hitbox_size, floor_y, anim_length, size_mult
from core.collision import rects_overlap
from core.rng import rand_below
from core.state import Projectile, Potion, Star, GameState, AIState, make_fighter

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
    w, _ = hitbox_size(fighter)
    return max(0, min(x, config.INTERNAL_WIDTH - w))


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
    w, h = hitbox_size(fighter)
    m = size_mult(fighter)
    height = spec["height"] * m if "height" in spec else h
    y = fighter.y + h - height                       # 底部對齊腳底，往上長高
    reach = spec["reach"] * m
    if fighter.facing == config.FACING_RIGHT:
        return (fighter.x, y, w + reach, height)
    return (fighter.x - reach, y, w + reach, height)


def projectile_config(fighters, arrow):
    return char_of(fighters[arrow.owner])["skills"][arrow.skill]["projectile"]


def projectile_rect(arrow, cfg):
    return (arrow.x, arrow.y - cfg["height"] // 2, cfg["length"], cfg["height"])


def potion_rect(potion):
    pw, ph = config.POTION_SIZE
    return (potion.x, potion.y, pw, ph)


def star_rect(star):
    sw, sh = config.STAR_SIZE
    return (star.x, star.y, sw, sh)


def _random_delay(interval, rng):
    """將固定秒數或 (最小秒, 最大秒) 區間換算為幀數（使用決定性亂數）。"""
    if not interval:
        return 0, rng
    if isinstance(interval, (tuple, list)):
        low_s, high_s = interval
    else:
        low_s = high_s = interval
    if high_s <= 0:
        return 0, rng
    min_frames = round(low_s * config.FPS)
    max_frames = round(high_s * config.FPS)
    if max_frames <= min_frames:
        return min_frames, rng
    offset, rng = rand_below(rng, max_frames - min_frames + 1)
    return min_frames + offset, rng


def next_potion_delay(diff_cfg, rng):
    """依難度設定決定下一瓶藥水掉落的間隔幀數與新亂數種子。支援固定秒數或 (最小秒, 最大秒) 隨機區間。"""
    if not diff_cfg.get("spawn_potion", False):
        return 0, rng
    return _random_delay(diff_cfg.get("potion_interval", config.POTION_INTERVAL_SECONDS), rng)


def next_star_delay(diff_cfg, rng):
    """依難度設定決定下一顆無敵星星掉落的間隔幀數與新亂數種子。"""
    return _random_delay(diff_cfg.get("star_interval", 0), rng)


def spawn_star(boss, rng):
    """在畫面上方隨機 x 生成無敵星星，保證其水平範圍不與 Boss 該瞬間的判定框重疊。"""
    pos, rng = spawn_potion(boss, rng)
    return Star(x=pos.x, y=pos.y), rng


def spawn_potion(boss, rng):
    """在畫面上方隨機 x 生成恢復藥水，保證其水平範圍不與 Boss 該瞬間的判定框重疊。"""
    pw, ph = config.POTION_SIZE
    margin = 20
    min_x = margin
    max_x = config.INTERNAL_WIDTH - margin - pw
    bx, _, bw, _ = body_rect(boss)

    # 與 Boss 水平重疊的藥水左上角 x 範圍為 [bx - pw + 1, bx + bw - 1]
    # 因此合法區間為左半段 [min_x, bx - pw] 與右半段 [bx + bw, max_x]
    left_end = min(max_x, bx - pw)
    left_count = max(0, left_end - min_x + 1)

    right_start = max(min_x, bx + bw)
    right_count = max(0, max_x - right_start + 1)

    total = left_count + right_count
    if total <= 0:
        return Potion(x=min_x, y=-ph), rng

    pick, rng = rand_below(rng, total)
    if pick < left_count:
        x = min_x + pick
    else:
        x = right_start + (pick - left_count)
    return Potion(x=x, y=-ph), rng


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

    # --- 計時類：冷卻、藥水冷卻、無敵時間、衝能回復、持續傷害 ---
    cooldowns = tuple(max(0, v - 1) for v in f.cooldowns)
    potion_cd = max(0, f.potion_cooldown - 1)
    inv_frames = max(0, f.invincible_frames - 1)
    pass_ready = f.pass_through_ready if inv_frames > 0 else True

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
        if dot % config.FPS == 0 and inv_frames == 0:    # 每滿 1 秒跳一次（無敵期間不扣血）
            health -= f.dot_per_tick
    if health <= 0:
        return replace(f, health=0, energy=energy, energy_timer=energy_timer, cooldowns=cooldowns,
                       potion_cooldown=0, invincible_frames=0, pass_through_ready=True,
                       dot_frames_left=0, action="death", action_frame=0, attack_hit=False)

    f = replace(f, health=health, energy=energy, energy_timer=energy_timer,
                cooldowns=cooldowns, potion_cooldown=potion_cd,
                invincible_frames=inv_frames, pass_through_ready=pass_ready, dot_frames_left=dot)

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
    mult = config.INVINCIBLE_DAMAGE_MULT if attacker.invincible_frames > 0 else 1
    return max(1, damage * attacker.damage_pct * mult // 100)


def apply_hit(target, damage, blocked):
    """直接傷害。無敵狀態：完全不扣血也不受擊硬直。防禦成立：不扣血，進入防禦硬直。沒擋到：扣血，沒死就受擊僵直。"""
    if target.invincible_frames > 0:
        return target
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
    if target.invincible_frames > 0:
        return target
    seconds = spec["damage"] // spec["dot_per_second"]
    return replace(target, dot_frames_left=seconds * config.FPS,
                   dot_per_tick=scaled(attacker, spec["dot_per_second"]))


def make_projectile(fighter, owner, skill):
    cfg = char_of(fighter)["skills"][skill]["projectile"]
    w, h = hitbox_size(fighter)
    m = size_mult(fighter)
    foot_y = fighter.y + h
    y = foot_y - cfg["y_above_foot"]
    cx = center_x(fighter)
    spawn_offset = cfg["spawn_offset"] * m
    if fighter.facing == config.FACING_RIGHT:
        x = cx + spawn_offset
    else:
        x = cx - spawn_offset - cfg["length"]
    return Projectile(x=x, y=y, direction=fighter.facing, owner=owner, skill=skill)


def enrage_threshold(diff_cfg, max_health):
    """回傳該難度下 Boss 觸發狂暴的血量門檻（0 表示該難度不會狂暴）。"""
    if "enrage_hp" in diff_cfg:
        return diff_cfg["enrage_hp"]
    pct = diff_cfg.get("enrage_hp_pct", 0)
    return max_health * pct // 100 if pct > 0 else 0


def check_boss_enrage(boss, diff_cfg, ground_y):
    """若 Boss 達到狂暴血量門檻且尚未狂暴，觸發狂暴：身形變大 2 倍（以腳底中心為基準對齊）、傷害提升 1.5 倍。"""
    if boss.enraged or boss.action == "death" or boss.health <= 0:
        return boss
    threshold = enrage_threshold(diff_cfg, boss.max_health)
    if threshold <= 0 or boss.health > threshold:
        return boss

    old_w, old_h = hitbox_size(boss)
    old_cx = boss.x + old_w // 2
    old_foot_y = boss.y + old_h

    enraged_boss = replace(
        boss,
        enraged=True,
        damage_pct=boss.damage_pct * config.ENRAGE_DAMAGE_MULT_PCT // 100,
    )
    new_w, new_h = hitbox_size(enraged_boss)
    new_x = max(0, min(old_cx - new_w // 2, config.INTERNAL_WIDTH - new_w))
    new_y = min(floor_y(enraged_boss, ground_y), old_foot_y - new_h)
    return replace(enraged_boss, x=new_x, y=new_y)


def _is_fully_inside_boss(player, boss):
    """玩家判定框是否完全進入 Boss 判定框內。"""
    px, py, pw, ph = body_rect(player)
    bx, by, bw, bh = body_rect(boss)
    return px >= bx and px + pw <= bx + bw and py >= by and py + ph <= by + bh


def _is_fully_outside_boss(player, boss):
    """玩家判定框是否完全離開 Boss 判定框（從左右任意一側或上方離開皆算）。"""
    return not rects_overlap(body_rect(player), body_rect(boss))


def check_invincible_pass_through(player, boss):
    """無敵狀態下：
    1. 當玩家判定框「完全進入」Boss 判定框的瞬間（且 pass_through_ready 為 True），立刻消耗 Boss 最大血量 5%，並將 pass_through_ready 設為 False。
    2. 之後玩家必須從任意一側「完全離開」Boss 判定框，pass_through_ready 才會重設為 True，避免停在 Boss 判定框裡持續扣血。
    """
    if player.invincible_frames <= 0 or player.action == "death" or boss.action == "death":
        return replace(player, pass_through_ready=True), boss

    ready = player.pass_through_ready
    if _is_fully_outside_boss(player, boss):
        ready = True
    elif ready and _is_fully_inside_boss(player, boss):
        dmg = max(1, boss.max_health * config.INVINCIBLE_PASS_DMG_PCT // 100)
        new_hp = max(0, boss.health - dmg)
        if new_hp == 0:
            boss = replace(boss, health=0, action="death", action_frame=0,
                           attack_hit=False, dot_frames_left=0)
        else:
            boss = replace(boss, health=new_hp)
        ready = False

    return replace(player, pass_through_ready=ready), boss


# ---------------------------------------------------------------- 整個遊戲
def new_game(difficulty=config.DEFAULT_DIFFICULTY, ground_y=config.GROUND_Y, boss=config.DEFAULT_BOSS):
    """boss：要打哪一隻 Boss（config.CHARACTERS 裡的名字，例如 "demon" 或 "boss"）。"""
    d = config.DIFFICULTIES[difficulty]
    sw, sh = config.CHARACTERS["soldier"]["hitbox"]
    bw, bh = config.CHARACTERS[boss]["hitbox"]
    p1 = make_fighter("soldier", 200, ground_y - sh, config.FACING_RIGHT)
    boss_fighter = make_fighter(boss, config.INTERNAL_WIDTH - bw - 80, ground_y - bh, config.FACING_LEFT,
                                max_health=d["boss_health"], damage_pct=d["damage_pct"],
                                speed_pct=d["speed_pct"], cooldown_pct=d["cooldown_pct"])
    potion_timer, rng = next_potion_delay(d, config.RNG_SEED)
    star_timer, rng = next_star_delay(d, rng)
    return GameState(fighters=(p1, boss_fighter), potion_timer=potion_timer, star_timer=star_timer,
                     ground_y=ground_y, difficulty=difficulty, ai_index=1,
                     ai=AIState(timer=d["start_delay"], plan="idle"), rng=rng)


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
                    t = target
                    init_dmg = spec.get("hit_damage", 0)
                    if init_dmg > 0:
                        t = apply_hit(t, scaled(attacker, init_dmg), False)
                    if t.action != "death":
                        t = apply_dot(t, spec, attacker)
                    fighters[j] = t
                else:
                    fighters[j] = apply_hit(target, scaled(attacker, spec["damage"]), False)
                hit = True
                break
        off_screen = new_x + cfg["length"] < 0 or new_x > config.INTERNAL_WIDTH
        if not hit and not off_screen:
            alive.append(replace(arrow, x=new_x))

    # 5. 無敵穿越傷害與 Boss 狂暴判定
    diff_cfg = config.DIFFICULTIES.get(state.difficulty, {})
    player_idx = 1 - state.ai_index
    boss_idx = state.ai_index
    fighters[player_idx], fighters[boss_idx] = check_invincible_pass_through(
        fighters[player_idx], fighters[boss_idx]
    )
    fighters[boss_idx] = check_boss_enrage(fighters[boss_idx], diff_cfg, ground_y)

    # 6. 恢復藥水：依難度間隔掉落（避開 Boss 該瞬間的判定框）、落地停留、玩家觸碰回血並進入藥水冷卻
    potions = list(state.potions)
    potion_timer = state.potion_timer
    rng = state.rng
    match_over = any(f.action == "death" for f in fighters)

    if diff_cfg.get("spawn_potion", False) and not match_over:
        if potion_timer > 1:
            potion_timer -= 1
        else:
            new_potion, rng = spawn_potion(fighters[boss_idx], rng)
            potions.append(new_potion)
            potion_timer, rng = next_potion_delay(diff_cfg, rng)

    _, ph = config.POTION_SIZE
    potion_floor = ground_y - ph
    heal_pct = diff_cfg.get("potion_heal_pct", config.POTION_HEAL_PCT)
    cd_frames = round(diff_cfg.get("potion_cooldown", 0) * config.FPS)
    remaining_potions = []
    for p in potions:
        ny = min(potion_floor, p.y + config.POTION_FALL_SPEED)
        moved_p = replace(p, y=ny)
        player = fighters[player_idx]
        if (player.action != "death"
                and player.potion_cooldown == 0
                and rects_overlap(potion_rect(moved_p), body_rect(player))):
            heal = max(1, player.max_health * heal_pct // 100)
            fighters[player_idx] = replace(
                player,
                health=min(player.max_health, player.health + heal),
                potion_cooldown=cd_frames,
            )
        else:
            remaining_potions.append(moved_p)

    # 7. 無敵星星：依難度隨機間隔掉落（避開 Boss 該瞬間的判定框）、落地停留、玩家觸碰獲得無敵狀態
    stars = list(state.stars)
    star_timer = state.star_timer
    if diff_cfg.get("star_interval") and not match_over:
        if star_timer > 1:
            star_timer -= 1
        else:
            new_star, rng = spawn_star(fighters[boss_idx], rng)
            stars.append(new_star)
            star_timer, rng = next_star_delay(diff_cfg, rng)

    _, sh = config.STAR_SIZE
    star_floor = ground_y - sh
    inv_duration_frames = round(diff_cfg.get("invincible_duration", 7) * config.FPS)
    remaining_stars = []
    for s in stars:
        ny = min(star_floor, s.y + config.STAR_FALL_SPEED)
        moved_s = replace(s, y=ny)
        player = fighters[player_idx]
        if player.action != "death" and rects_overlap(star_rect(moved_s), body_rect(player)):
            already_inside = _is_fully_inside_boss(player, fighters[boss_idx])
            fighters[player_idx] = replace(
                player,
                invincible_frames=inv_duration_frames,
                pass_through_ready=not already_inside,
            )
        else:
            remaining_stars.append(moved_s)

    return replace(state, fighters=tuple(fighters), projectiles=tuple(alive),
                   potions=tuple(remaining_potions), potion_timer=potion_timer,
                   stars=tuple(remaining_stars), star_timer=star_timer,
                   rng=rng, frame=state.frame + 1)