from typing import Any

# ===== 畫面 =====
INTERNAL_WIDTH = 960
INTERNAL_HEIGHT = 540
RESOLUTIONS = ((1280, 720), (1600, 900), (1920, 1080))
DEFAULT_RESOLUTION_INDEX = 0
FPS = 60
GROUND_Y = 440
COUNTDOWN_SECONDS = 3            # 開戰前倒數秒數（3, 2, 1）

# ===== 顏色 =====
BACKGROUND_COLOR = (0, 0, 0)
FIGHTER_COLOR = (255, 0, 0)      # 找不到素材時用來代替角色的色塊
HITBOX_COLOR = (255, 60, 60)     # 角色判定框（F1）
ATTACK_BOX_COLOR = (255, 220, 0) # 攻擊判定框（F1）

FACING_RIGHT = 1
FACING_LEFT = -1

# ===== 物理 =====
GRAVITY = 1                      # 每幀往下加速多少（整數）
JUMP_SPEED = -19                 # 起跳瞬間的向上速度（負數 = 往上）。約跳 170 px 高、空中約 0.6 秒

# ===== 防禦 =====
# 按「遠離對手的方向」時，若剛好被打到就算防禦成立：不扣血、不能動 BLOCKSTUN_FRAMES 幀、出現盾牌。
# 沒被打到時，往後走就只是普通的後退。
BLOCKSTUN_FRAMES = 14
BLOCK_CHIP_PCT = 0               # 防禦成立時仍會受到的傷害（%）。0 = 完全免傷；想要「擦傷」可以設 10~20
SHIELD_FILE = "assets/effects/Shield.png"
SHIELD_FRAME = (14, 26)          # 盾牌圖每一格的大小（像素），圖是橫向 3 格：衝擊、穩定、消散
SHIELD_SCALE = 5

# ===== 衝能（只有 uses_energy = True 的角色才有）=====
# 每 ENERGY_REGEN_INTERVAL 幀回 ENERGY_REGEN_AMOUNT 點（6 幀 +1 = 每秒 +10）
ENERGY_REGEN_INTERVAL = 6
ENERGY_REGEN_AMOUNT = 1

# ===== Boss 狂暴（Enrage）=====
ENRAGE_SCALE_MULT = 2            # 狂暴時身形放大倍率（2 倍）
ENRAGE_DAMAGE_MULT_PCT = 150     # 狂暴時攻擊傷害倍率（150% = 1.5 倍）
ENRAGE_FLASH_INTERVAL = 8        # 紅色閃爍切換間隔（每幾幀閃一次）
ENRAGE_TINT_COLOR = (95, 0, 0)   # 狂暴紅光疊加色（BLEND_RGB_ADD，只亮紅通道、不影響透明背景）

# ===== 隨機（AI 用）=====
# 遊戲邏輯不能用 random 模組，所以自己做一個「有種子」的亂數，種子存在遊戲狀態裡。
# 同樣的種子 + 同樣的輸入 = 同樣的結果，回放才對得起來。
RNG_SEED = 20261121

# ===== 輸入旗標（bitmask）=====
# 每個按鍵佔一個位元。順序一旦決定就不要改，之後回放檔會依賴它。
INPUT_LEFT   = 1 << 0
INPUT_RIGHT  = 1 << 1
INPUT_UP     = 1 << 2
INPUT_DOWN   = 1 << 3
INPUT_PUNCH  = 1 << 4
INPUT_KICK   = 1 << 5
INPUT_ATTACK = 1 << 6
INPUT_SKILL1 = 1 << 7
INPUT_SKILL2 = 1 << 8

# =====================================================================
# 角色資料：每個角色一份，邏輯層和畫面層都從這裡讀
# =====================================================================
# dir / frame_size / scale / anchor   素材資料夾、每格大小、放大倍率、錨點（單格裡「腳底中央」的像素位置）
# hitbox          (寬, 高) 判定框，不等於圖片大小
# max_health / uses_energy / max_energy
# move_speed      每幀移動 px（整數）
# can_jump / can_block / super_armor   super_armor = 出招中被打到只扣血，不會被打斷
# animations      file 檔名 / frames 格數 / hold 每格停幾幀 / loop False = 播到最後一格就停住
# skills          cooldown 秒、cost 衝能、damage 傷害；melee 看 reach（斬擊多伸出幾 px）和 active_frames
#                 （有判定的「圖片格」範圍 [開始, 結束)）；ranged 看 release_frame（第幾格放出）和 projectile
CHARACTERS: dict[str, dict[str, Any]] = {
    "soldier": {
        "dir": "assets/characters",
        "frame_size": 100, "scale": 5, "anchor": (50, 57),
        "hitbox": (60, 95),
        "max_health": 100, "uses_energy": True, "max_energy": 100,
        "move_speed": 6,
        "can_jump": True, "can_block": True, "super_armor": False,
        "animations": {
            "idle":    {"file": "Soldier_Idle.png",     "frames": 6, "hold": 8},
            "walk":    {"file": "Soldier_Walk.png",     "frames": 8, "hold": 5},
            "attack1": {"file": "Soldier_Attack01.png", "frames": 6, "hold": 4, "loop": False},
            "skill1":  {"file": "Soldier_Attack02.png", "frames": 6, "hold": 4, "loop": False},
            "skill2":  {"file": "Soldier_Attack03.png", "frames": 9, "hold": 4, "loop": False},
            "hurt":    {"file": "Soldier_Hurt.png",     "frames": 4, "hold": 6, "loop": False},
            "death":   {"file": "Soldier_Death.png",    "frames": 4, "hold": 8, "loop": False},
        },
        "skill_order": ("attack1", "skill1", "skill2"),
        "skills": {
            "attack1": {"input": INPUT_ATTACK, "type": "melee", "cooldown": 1, "cost": 5,
                        "damage": 10, "active_frames": (3, 5), "reach": 80},
            "skill1": {"input": INPUT_SKILL1, "type": "melee", "cooldown": 7, "cost": 50,
                        "damage": 25, "active_frames": (3, 6), "reach": 80},
            # 弓箭：命中後變成持續傷害，持續秒數 = damage // dot_per_second（24 // 6 = 4 秒）
            "skill2": {
                "input": INPUT_SKILL2, "type": "ranged", "cooldown": 10, "cost": 75,
                "hit_damage": 20,          # 新增：命中的初始傷害（可依手感調整）
                "damage": 42, "dot_per_second": 6, "release_frame": 7,
                "projectile": {"style": "arrow", "speed": 16, "length": 50, "height": 10,
                            "y_above_foot": 50, "spawn_offset": 65, "color": (235, 225, 190)}
            },
        },
    },

    "boss": {
        "display_name": "Blood Monster",
        "dir": "assets/characters",
        "frame_size": 100, "scale": 9, "anchor": (51, 57),
        "hitbox": (180, 135),
        "max_health": 300, "uses_energy": False, "max_energy": 0,   # 血量實際值由難度決定
        "move_speed": 4,                                            # 實際速度 = move_speed x 難度的 speed_pct
        "can_jump": False, "can_block": False, "super_armor": True,
        "ai": {"melee": "attack1", "ranged": "attack2"},            # AI 用哪個技能當近戰、哪個當遠程
        "animations": {
            "idle":    {"file": "Blood_Monster_A_Idle.png",    "frames": 6, "hold": 8},
            "walk":    {"file": "Blood_Monster_A_Walk.png",    "frames": 8, "hold": 6},
            "attack1": {"file": "Blood_Monster_A_Attack01.png", "frames": 8, "hold": 6, "loop": False},
            "attack2": {"file": "Blood_Monster_A_Attack02.png", "frames": 8, "hold": 6, "loop": False},
            "hurt":    {"file": "Blood_Monster_A_Hurt.png",    "frames": 4, "hold": 4, "loop": False},
            "death":   {"file": "Blood_Monster_A_Death.png",   "frames": 4, "hold": 10, "loop": False},
        },
        "skill_order": ("attack1", "attack2"),
        "skills": {
            # 月牙斬：第 4~5 格有判定。圖上的弧線很高（約 225 px），所以判定框也加高，跳起來也會被打到
            "attack1": {"input": INPUT_SKILL1, "type": "melee", "cooldown": 2.5, "cost": 0,
                        "damage": 12, "active_frames": (4, 6), "reach": 90, "height": 225},
            # 地面衝擊波：第 5 格放出，貼地往前飛，要跳起來閃或按後防禦
            "attack2": {"input": INPUT_SKILL2, "type": "ranged", "cooldown": 6, "cost": 0,
                        "damage": 15, "release_frame": 5,
                        "projectile": {"style": "wave", "speed": 8, "length": 80, "height": 60,
                                       "y_above_foot": 30, "spawn_offset": 150, "color": (200, 40, 70)}},
        },
    },

    # ---- Demon：敏捷型 Boss。突刺斬 + 會飛的斬擊波 ----
    "demon": {
        "display_name": "Demon",
        "dir": "assets/characters",
        "frame_size": 100, "scale": 8, "anchor": (50, 57),
        "hitbox": (127, 150),
        "max_health": 300, "uses_energy": False, "max_energy": 0,   # 血量實際值由難度決定
        "move_speed": 5,                                            # 比 Blood Monster（4）快；實際速度 = move_speed x 難度 speed_pct
        "can_jump": False, "can_block": False, "super_armor": True,
        "ai": {"melee": "attack1", "ranged": "attack2"},
        "animations": {
            "idle":    {"file": "Demon_A_Idle.png",    "frames": 6, "hold": 8},
            "walk":    {"file": "Demon_A_Walk.png",    "frames": 8, "hold": 5},
            "attack1": {"file": "Demon_A_Attack01.png", "frames": 7, "hold": 5, "loop": False},
            "attack2": {"file": "Demon_A_Attack02.png", "frames": 7, "hold": 5, "loop": False},
            "hurt":    {"file": "Demon_A_Hurt.png",    "frames": 4, "hold": 4, "loop": False},
            "death":   {"file": "Demon_A_Death.png",   "frames": 4, "hold": 10, "loop": False},
        },
        "skill_order": ("attack1", "attack2"),
        
        "skills": {
            # 突刺斬：第 4~6 格刀光往前伸（圖上刀光最遠到身體中心右邊約 24 像素 x 8 倍），揮擊速度比月牙斬快
            "attack1": {"input": INPUT_SKILL1, "type": "melee", "cooldown": 2, "cost": 0,
                        "damage": 10, "active_frames": (4, 7), "reach": 130},
            # 斬擊波：第 3 格揮出，胸口高度往前飛，速度比 Blood Monster 的衝擊波快，要按後防禦或抓時機跳過
            "attack2": {"input": INPUT_SKILL2, "type": "ranged", "cooldown": 5, "cost": 0,
                        "damage": 12, "release_frame": 3,
                        "projectile": {"style": "wave", "speed": 11, "length": 90, "height": 60,
                                       "y_above_foot": 50, "spawn_offset": 100,
                                       "color": (205, 205, 225), "edge_color": (255, 255, 255)}},
        },
    },
    # ---- Skeleton Knight：第三關 Boss，持盾劍士 + 旋轉光球 ----
    "skeleton": {
        "display_name": "Skeleton Knight",
        "dir": "assets/characters",
        "frame_size": 150, "scale": 4, "anchor": (72, 101),
        "hitbox": (144, 205),
        "max_health": 300, "uses_energy": False, "max_energy": 0,   # 血量實際值由難度決定
        "move_speed": 6,                                            # 速度最快，適合第三關
        "can_jump": False, "can_block": False, "super_armor": True,
        "ai": {"melee": "attack1", "ranged": "attack2"},
        "animations": {
            "idle":    {"file": "Skeleton_Idle.png",     "frames": 4, "hold": 8},
            "walk":    {"file": "Skeleton_Walk.png",     "frames": 6, "hold": 5},
            "attack1": {"file": "Skeleton_Attack01.png", "frames": 6, "hold": 5, "loop": False},
            "attack2": {"file": "Skeleton_Attack02.png", "frames": 6, "hold": 5, "loop": False},
            "hurt":    {"file": "Skeleton_Hurt.png",     "frames": 4, "hold": 4, "loop": False},
            "death":   {"file": "Skeleton_Death.png",    "frames": 5, "hold": 10, "loop": False},
        },
        "skill_order": ("attack1", "attack2"),
        "skills": {
            # 持盾突刺斬：第 3~5 格有判定
            "attack1": {"input": INPUT_SKILL1, "type": "melee", "cooldown": 1.8, "cost": 0,
                        "damage": 11, "active_frames": (3, 6), "reach": 115},
            # 旋轉光球：第 3 格放出 Skeleton_Orb.png
            "attack2": {"input": INPUT_SKILL2, "type": "ranged", "cooldown": 4.5, "cost": 0,
                        "damage": 14, "release_frame": 3,
                        "projectile": {"style": "orb", "sprite": "assets/effects/Skeleton_Orb.png",
                                       "frame_size": (92, 102), "frames": 3,
                                       "speed": 10, "length": 44, "height": 44,
                                       "y_above_foot": 80, "spawn_offset": 85,
                                       "color": (220, 235, 255)}},
        },
    },
}

# ===== Boss 選擇（難度選單裡用 A / D 或 左右鍵 切換）=====
# 這裡的名字就是 CHARACTERS 裡的名字："boss" 是 Blood Monster，"demon" 是 Demon
DEFAULT_BOSS = "boss"

# ===== 闖關模式 =====
# 一關 = 一隻 Boss，每關都有 DIFFICULTY_ORDER 的四個難度；打贏一個難度就解鎖同一關的下一個難度。
# 三個關卡一開始全部開放。boss 填 None = 還沒做好，關卡畫面顯示成上鎖的 COMING SOON。
STAGES: tuple[dict[str, Any], ...] = (
    {"name": "STAGE 1", "boss": "boss",     "bg": "bg_stage1.png"},  # Blood Monster（荒漠）
    {"name": "STAGE 2", "boss": "demon",    "bg": "bg_stage2.jpg"},  # Demon（瀑布木台）
    {"name": "STAGE 3", "boss": "skeleton", "bg": "bg_stage3.jpg"},  # Skeleton Knight（大樹石陣）
)

# =====================================================================
# 難度：只改參數，不用改程式。透過主畫面難度選單切換（會重新開始）
# =====================================================================
# 數值（會改變 Boss 本身）
#   boss_health      Boss 血量
#   damage_pct       Boss 傷害倍率（100 = 原本）
#   speed_pct        Boss 移動速度倍率
#   cooldown_pct     Boss 技能冷卻倍率（越小越頻繁）
# AI 行為
#   start_delay      開場先發呆幾幀
#   think_interval   每幾幀重新決定一次要做什麼（越小越靈敏）
#   *_weight         各種選擇的權重（越大越常選；0 = 永遠不選）
#   ranged_min_dist  距離超過這個值才會考慮放遠程技能
DEFAULT_DIFFICULTY = "normal"
DIFFICULTY_ORDER = ("easy", "normal", "hard", "extreme")
DIFFICULTIES: dict[str, dict[str, Any]] = {
    "easy":    {"name": "EASY",    "boss_health": 200, "damage_pct": 70,  "speed_pct": 60,  "cooldown_pct": 160,
                "start_delay": 120, "think_interval": 45, "attack_weight": 40,  "ranged_weight": 20,
                "approach_weight": 50, "retreat_weight": 15, "idle_weight": 40,
                "ranged_min_dist": 350, "enrage_hp": 0},
    "normal":  {"name": "NORMAL",  "boss_health": 300, "damage_pct": 100, "speed_pct": 100, "cooldown_pct": 100,
                "start_delay": 90,  "think_interval": 30, "attack_weight": 60,  "ranged_weight": 30,
                "approach_weight": 60, "retreat_weight": 10, "idle_weight": 20,
                "ranged_min_dist": 300, "enrage_hp": 100},
    "hard":    {"name": "HARD",    "boss_health": 400, "damage_pct": 125, "speed_pct": 125, "cooldown_pct": 70,
                "start_delay": 45,  "think_interval": 18, "attack_weight": 80,  "ranged_weight": 40,
                "approach_weight": 70, "retreat_weight": 5,  "idle_weight": 8,
                "ranged_min_dist": 250, "enrage_hp_pct": 50},
    "extreme": {"name": "EXTREME", "boss_health": 500, "damage_pct": 160, "speed_pct": 150, "cooldown_pct": 50,
                "start_delay": 20,  "think_interval": 8,  "attack_weight": 100, "ranged_weight": 50,
                "approach_weight": 80, "retreat_weight": 0,  "idle_weight": 0,
                "ranged_min_dist": 200, "enrage_hp_pct": 50},
}

# ===== 背景 =====
BACKGROUND_DIR = "assets/backgrounds"    # 要和你實際的資料夾名稱一致（asset 或 assets）
BACKGROUND_FILE = "bg_stage1.png"
MENU_BACKGROUND_FILE = "bg_menu.jpg"
SHOP_BACKGROUND_FILE = "bg_shop.jpg"
SHOP_MERCHANT_FILE = "assets/ui/shop_merchant.png"
SHOP_SIGN_FILE = "assets/ui/shop_sign.png"
SHOP_PANEL_FILE = "assets/ui/shop_panel.png"
SETTINGS_ICON_FILE = "assets/ui/icon_settings.png"
INVENTORY_ICON_FILE = "assets/ui/icon_inventory.png"

# ===== 音效與音樂 =====
AUDIO_MUSIC_DIR = "assets/audio/music"
AUDIO_SFX_DIR = "assets/audio/sfx"
BGM_VOLUME = 0.45                # 背景音樂音量 (0.0 ~ 1.0)
SFX_VOLUME = 0.75                # 音效音量 (0.0 ~ 1.0)

# ===== 商店與金幣獎勵 =====
COIN_REWARD_FAST = 300           # 50 秒以內打贏 Boss
COIN_REWARD_MEDIUM = 200         # 50 ~ 200 秒打贏 Boss
COIN_REWARD_SLOW = 100           # 200 秒以上打贏 Boss
COIN_DIFFICULTY_MULT: dict[str, float] = {   # 各難度金幣倍率
    "easy": 1.0,
    "normal": 1.5,
    "hard": 2.5,
    "extreme": 5.0,
}

# 商人對話框台詞（第一句是剛進商店時的預設台詞，點擊商人或對話框會隨機切換；可自由增刪修改，支援中英文）
SHOP_MERCHANT_QUOTES: tuple[str, ...] = (
    "Take a look! :3",
    "No refunds, heehee~",
    "Got coins? I got goods!",
    "That's la peace~",
    "Mambo!",
    "Fresh potions, maybe...",
)

# 商店商品設定（consumable=True 可重複購買放入背包，戰前裝備後於戰鬥中按 4 使用；False 為永久裝備，限購一次，戰前裝備後於戰鬥中按 5 查看效果）
SHOP_POTION_ORDER: tuple[str, ...] = ("potion_red", "potion_blue", "potion_green", "potion_purple")
SHOP_ITEMS: tuple[dict[str, Any], ...] = (
    {"id": "potion_red",    "name": "Red Potion",    "price": 100,  "consumable": True,  "heal": 20,
     "desc": "Consumable: Restores 20 HP. (Equip to Key 4)",
     "icon": "assets/ui/items/potion_red.png"},
    {"id": "potion_blue",   "name": "Blue Potion",   "price": 200,  "consumable": True,  "duration": 10,
     "desc": "Consumable: Halves skill CD for 10s. (Equip to Key 4)",
     "icon": "assets/ui/items/potion_blue.png"},
    {"id": "potion_green",  "name": "Green Potion",  "price": 200,  "consumable": True,  "duration": 15,
     "desc": "Consumable: Doubles energy regen for 15s. (Equip to Key 4)",
     "icon": "assets/ui/items/potion_green.png"},
    {"id": "potion_purple", "name": "Purple Potion", "price": 250,  "consumable": True,  "duration": 20,
     "desc": "Consumable: Triples DoT damage (3x) for 20s. (Equip to Key 4)",
     "icon": "assets/ui/items/potion_purple.png"},
    {"id": "sword",         "name": "Dagger",        "price": 1000, "consumable": False,
     "melee_bonus": 5,
     "desc": "Permanent: Melee DMG +5 (basic & skill 1).",
     "icon": "assets/ui/items/sword.png"},
    {"id": "axe",           "name": "Battle Axe",    "price": 5000, "consumable": False,
     "melee_bonus": 15,
     "desc": "Permanent: Melee DMG +15 (basic & skill 1).",
     "icon": "assets/ui/items/axe.png"},
    {"id": "ring",          "name": "Ruby Ring",     "price": 15000, "consumable": False,
     "melee_bonus": 10, "ranged_bonus": 10, "dot_bonus": 10,
     "desc": "Permanent: All DMG +10 (melee, ranged, DoT).",
     "icon": "assets/ui/items/ring.png"},
    {"id": "crossbow",      "name": "Crossbow",      "price": 1000, "consumable": False,
     "ranged_bonus": 10,
     "desc": "Permanent: Ranged DMG +10 (excl. DoT).",
     "icon": "assets/ui/items/crossbow.png"},
    {"id": "boots",         "name": "Boots",         "price": 5000, "consumable": False,
     "speed_pct": 150, "jump_pct": 150,
     "desc": "Permanent: Move speed x1.5, jump speed x1.5.",
     "icon": "assets/ui/items/boots.png"},
    {"id": "helmet",        "name": "Helmet",        "price": 5000, "consumable": False,
     "hp_pct": 150,
     "desc": "Permanent: Max HP x1.5.",
     "icon": "assets/ui/items/helmet.png"},
)

# ===== 除錯 =====
DEBUG_INPUT = False              # True：輸入改變時在終端機印出二進位