# ===== 畫面 =====
INTERNAL_WIDTH = 960
INTERNAL_HEIGHT = 540
FPS = 60
GROUND_Y = 440

# ===== 顏色 =====
BACKGROUND_COLOR = (0, 0, 0)
GROUND_COLOR = (255, 255, 255)
FIGHTER_COLOR = (255, 0, 0)      # 找不到素材時用來代替角色的色塊
HITBOX_COLOR = (255, 60, 60)     # 角色判定框（F1）
ATTACK_BOX_COLOR = (255, 220, 0) # 攻擊判定框（F1）
P2_TINT = (140, 170, 255)        # P2 的染色（RGB 相乘），讓兩個士兵好分辨

# ===== 角色（判定框，不等於圖片大小）=====
FIGHTER_WIDTH = 50
FIGHTER_HEIGHT = 105
MOVE_SPEED = 6                   # 每一幀移動幾 px（整數）
FACING_RIGHT = 1
FACING_LEFT = -1

MAX_HEALTH = 100
MAX_ENERGY = 100
# 衝能自動回復：每 ENERGY_REGEN_INTERVAL 幀回 ENERGY_REGEN_AMOUNT 點（6 幀 +1 = 每秒 +10）
ENERGY_REGEN_INTERVAL = 6
ENERGY_REGEN_AMOUNT = 1

# ===== 輸入旗標（bitmask）=====
# 每個按鍵佔一個位元。順序一旦決定就不要改，之後回放檔會依賴它。
INPUT_LEFT   = 1 << 0
INPUT_RIGHT  = 1 << 1
INPUT_UP     = 1 << 2
INPUT_DOWN   = 1 << 3
INPUT_PUNCH  = 1 << 4
INPUT_KICK   = 1 << 5
INPUT_SKILL1 = 1 << 6
INPUT_SKILL2 = 1 << 7
INPUT_SKILL3 = 1 << 8

# ===== 動畫素材 =====
SPRITE_SCALE = 5                 # 整數倍放大（最近鄰，像素風不會糊）
SPRITE_FRAME_SIZE = 100          # 這包素材每格 100x100
# 錨點：單格裡「腳底中央」的位置（用 sprite_viewer.py 量到的：腳底 y=60，身體中心 x=49）
SPRITE_ANCHOR_X = 49
SPRITE_ANCHOR_Y = 60

# 素材資料夾（相對於專案根目錄）。要和你實際的資料夾名稱一致（asset 或 assets）
CHARACTER_DIR = "assets/characters"

# 每個動作：
#   file   檔名
#   frames 圖片的格數（載入時會檢查，不一致會警告；邏輯層也用它算動作長度）
#   hold   每一格停幾「幀」（60 FPS 下，hold=4 代表一格 4/60 秒）
#   loop   False = 播到最後一格就停住（預設 True）
ANIMATIONS = {
    "idle":    {"file": "Soldier_Idle.png",     "frames": 6, "hold": 8},
    "walk":    {"file": "Soldier_Walk.png",     "frames": 8, "hold": 5},
    "attack1": {"file": "Soldier_Attack01.png", "frames": 6, "hold": 4, "loop": False},
    "attack2": {"file": "Soldier_Attack02.png", "frames": 6, "hold": 4, "loop": False},
    "attack3": {"file": "Soldier_Attack03.png", "frames": 9, "hold": 4, "loop": False},
    "hurt":    {"file": "Soldier_Hurt.png",     "frames": 4, "hold": 6, "loop": False},
    "death":   {"file": "Soldier_Death.png",    "frames": 4, "hold": 8, "loop": False},
}

# ===== 技能 =====
# 順序決定冷卻陣列的索引，也決定同時按多個技能鍵時誰優先（前面的優先）
SKILL_ORDER = ("attack1", "attack2", "attack3")

# cooldown       冷卻秒數（可以是小數）
# cost           消耗衝能（點，總量 100）
# damage         傷害（attack3 是「總傷害」，見 dot_per_second）
# active_frames  有判定的「圖片格」範圍 [開始, 結束)，不是幀數；邏輯會乘上 hold
# reach          斬擊從角色判定框往面向方向多伸出幾 px（依圖片量測：揮砍弧線約多伸出 16 個像素 x 5 倍）
# release_frame  弓箭在第幾格放出箭
# dot_per_second 每秒持續傷害；持續秒數 = damage // dot_per_second（24 // 6 = 4 秒）
SKILLS = {
    "attack1": {"input": INPUT_SKILL1, "type": "melee", "cooldown": 3,  "cost": 25,
                "damage": 8,  "active_frames": (3, 5), "reach": 80},
    "attack2": {"input": INPUT_SKILL2, "type": "melee", "cooldown": 7,  "cost": 50,
                "damage": 18, "active_frames": (3, 6), "reach": 80},
    "attack3": {"input": INPUT_SKILL3, "type": "ranged", "cooldown": 10, "cost": 75,
                "damage": 24, "dot_per_second": 6, "release_frame": 7},
}

# ===== 弓箭 =====
ARROW_SPEED = 16                 # 每幀飛行 px
ARROW_LENGTH = 50                # 箭的長度（判定框寬）
ARROW_HEIGHT = 10                # 箭的判定框高度
ARROW_SPRITE_Y = 50              # 放箭那一格裡，箭所在的像素列（量測得到）
ARROW_SPAWN_OFFSET = 65          # 箭尾距離角色中心的水平距離（13 個像素 x 5）
ARROW_COLOR = (235, 225, 190)

# ===== 背景 =====
BACKGROUND_DIR = "assets/backgrounds"    # 要和你實際的資料夾名稱一致（asset 或 assets）
BACKGROUND_FILE = "bg_stage1.png"
SHOW_GROUND_LINE = True                  # 白色地板線（除錯用）。遊戲中按 F2 也能開關

# ===== 除錯 =====
DEBUG_INPUT = False              # True：輸入改變時在終端機印出二進位