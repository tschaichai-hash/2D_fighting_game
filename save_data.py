
"""玩家存檔。每位玩家一個 JSON 檔，放在遊戲資料夾裡的 saves/。
只用 Python 內建功能，不 import pygame，也不碰遊戲邏輯。
 
    save_data.create_player("Leo")
    save_data.add_match("Leo", result="win", boss="demon", difficulty="normal",
                        player_health=42, boss_health=0, enraged=True, duration_seconds=73.5)
    save_data.get_stats("Leo")["wins"]
 
名字不分大小寫："Leo" 和 "leo" 是同一位玩家。
每次存檔都會多寫一份 .bak 備份；主檔損壞時自動用備份還原，壞掉的檔案改名成 .corrupt-時間 保留下來。
"""
import sys
import hashlib
import json
import os
import unicodedata
from datetime import datetime
from pathlib import Path
import config
 
BASE_DIR = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
SAVE_DIR = BASE_DIR / "saves"
SAVE_VERSION = 1
MAX_NAME_LENGTH = 12
RESULTS = ("win", "loss")
 
 
# ---------------------------------------------------------------- 錯誤
# 訊息用英文，因為遊戲畫面的預設字型無法顯示中文，這樣可以直接畫在畫面上。
class SaveError(Exception):
    """存檔相關錯誤的共同父類別；檔案無法讀寫時也會直接丟這個。"""
 
 
class InvalidNameError(SaveError, ValueError):
    """名字不合法。reason 是 "empty"、"too_long" 或 "invalid_char"。"""
    def __init__(self, reason, message):
        super().__init__(message)
        self.reason = reason
 
 
class PlayerExistsError(SaveError, ValueError):
    """已經有同名玩家（不分大小寫）。"""
 
 
class PlayerNotFoundError(SaveError, LookupError):
    """找不到這位玩家。"""
 
 
# ---------------------------------------------------------------- 名字與檔名
def clean_name(name):
    """整理名字（去頭尾空白、合併連續空白），不合法就丟 InvalidNameError。"""
    name = " ".join(unicodedata.normalize("NFC", name).split())
    if any(unicodedata.category(ch) in ("Cc", "Cs") for ch in name):
        raise InvalidNameError("invalid_char", "Name contains an unsupported character")
    if not any(unicodedata.category(ch)[0] not in "CZ" for ch in name):    # 空白，或只有看不見的字元
        raise InvalidNameError("empty", "Name cannot be empty")
    if len(name) > MAX_NAME_LENGTH:
        raise InvalidNameError("too_long", f"Name is too long (max {MAX_NAME_LENGTH})")
    return name
 
 
def _player_path(name):
    """名字 -> 檔案路徑。檔名用雜湊值，所以名字含 / : ? 等符號也不會出問題；真正的名字存在檔案內容裡。"""
    key = unicodedata.normalize("NFC", name.casefold())
    return SAVE_DIR / f"player_{hashlib.sha256(key.encode('utf-8')).hexdigest()[:16]}.json"
 
 
def _backup_path(path):
    return path.with_suffix(".bak")
 
 
# ---------------------------------------------------------------- 讀寫檔案
def _now():
    return datetime.now().astimezone().isoformat(timespec="seconds")
 
 
def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)
 
 
def _check_match(m):
    """檢查一場紀錄的欄位，有問題就丟 ValueError。寫入前和讀取後都用同一套規則。"""
    if not isinstance(m, dict):
        raise ValueError("match must be an object")
    if m.get("result") not in RESULTS:
        raise ValueError(f"result must be one of {RESULTS}")
    for key in ("boss", "difficulty"):
        if not isinstance(m.get(key), str) or not m[key]:
            raise ValueError(f"{key} must be a non-empty string")
    for key in ("player_health", "boss_health", "duration_seconds"):
        if not _is_number(m.get(key)) or not 0 <= m[key] < float("inf"):
            raise ValueError(f"{key} must be a number >= 0")
    if not isinstance(m.get("enraged"), bool):
        raise ValueError("enraged must be True or False")
    datetime.fromisoformat(m["date"])
 
 
def _parse(raw):
    """檔案內容 -> 玩家 dict，內容損壞就丟例外。"""
    data = json.loads(raw.decode("utf-8"))
    if clean_name(data["name"]) != data["name"]:
        raise ValueError("bad name")
    datetime.fromisoformat(data["created_at"])
    if not isinstance(data["matches"], list):
        raise ValueError("matches must be a list")
    for m in data["matches"]:
        _check_match(m)
    coins = data.get("coins", 0)
    if not isinstance(coins, int) or isinstance(coins, bool) or coins < 0:
        raise ValueError("coins must be an integer >= 0")
    owned = data.get("owned_items", [])
    if not isinstance(owned, list) or not all(isinstance(x, str) for x in owned):
        raise ValueError("owned_items must be a list of strings")
    inventory = data.get("inventory", {})
    if not isinstance(inventory, dict) or not all(
        isinstance(k, str) and isinstance(v, int) and not isinstance(v, bool) and v >= 0
        for k, v in inventory.items()
    ):
        raise ValueError("inventory must be a dict of item_id -> non-negative int")
    data["coins"] = coins
    data["owned_items"] = owned
    data["inventory"] = {k: v for k, v in inventory.items() if v > 0}
    eq = data.get("equipped", {"potion": None, "gear": None})
    if not isinstance(eq, dict):
        raise ValueError("equipped must be an object")
    for slot in ("potion", "gear"):
        val = eq.get(slot)
        if val is not None and not isinstance(val, str):
            raise ValueError(f"equipped.{slot} must be a string or null")
    data["equipped"] = {"potion": eq.get("potion"), "gear": eq.get("gear")}
    return data
 
 
def _read_file(path):
    """回傳 (玩家 dict 或 None, 是否損壞)。檔案不存在是 (None, False)。"""
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        return None, False
    except OSError as e:                             # 例如沒有權限：不是損壞，不能當成沒有這位玩家
        raise SaveError(f"Cannot read save file: {path.name}") from e
    try:
        return _parse(raw), False
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        return None, True
 
 
def _write_file(path, text):
    """先寫暫存檔再一次換上去，寫到一半當機也不會弄壞原本的檔案。"""
    tmp = path.with_name(path.name + ".tmp")
    try:
        SAVE_DIR.mkdir(parents=True, exist_ok=True)
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except OSError as e:
        raise SaveError(f"Cannot write save file: {path.name}") from e

def _save(path, data):
    text = json.dumps(data, ensure_ascii=False, indent=2)
    _write_file(path, text)
    try:
        _write_file(_backup_path(path), text)
    except SaveError:
        pass                                         # 主檔已經存好，備份失敗不影響遊戲
 
 
def _load(path):
    """讀取一個存檔；主檔損壞或遺失時改用備份還原。都沒有就回傳 None。"""
    data, damaged = _read_file(path)
    if data is not None:
        return data
    backup, _ = _read_file(_backup_path(path))
    if damaged:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        try:
            os.replace(path, path.with_name(f"{path.stem}.corrupt-{stamp}"))
        except OSError as e:
            raise SaveError(f"Cannot move damaged save file: {path.name}") from e
    if backup is not None:
        _save(path, backup)
    return backup
 
 
# ---------------------------------------------------------------- 給遊戲用的功能
def list_players():
    """所有玩家的名字，最近玩過的排前面。還沒有任何存檔時回傳 []。"""
    found = []
    paths = {p.with_suffix(".json") for ext in ("json", "bak") for p in SAVE_DIR.glob(f"player_*.{ext}")}
    for path in paths:
        try:
            data = _load(path)
            if data is None or _player_path(data["name"]) != path:    # 損壞，或手動複製出來的檔案
                continue
            last = data["matches"][-1]["date"] if data["matches"] else data["created_at"]
            found.append((datetime.fromisoformat(last).timestamp(), path.stat().st_mtime_ns, data["name"]))
        except (SaveError, OSError):
            continue                                 # 一個檔案讀不到，不要擋住其他玩家
    return [name for _, _, name in sorted(found, reverse=True)]
 
 
def create_player(name):
    """建立玩家並回傳玩家 dict。可能丟 InvalidNameError 或 PlayerExistsError。"""
    name = clean_name(name)
    path = _player_path(name)
    if _load(path) is not None:
        raise PlayerExistsError("This name is already taken")
    data = {
        "version": SAVE_VERSION,
        "name": name,
        "created_at": _now(),
        "coins": 0,
        "owned_items": [],
        "inventory": {},
        "equipped": {"potion": None, "gear": None},
        "matches": [],
    }
    _save(path, data)
    return data
 
 
def load_player(name):
    """讀取玩家：{"version", "name", "created_at", "matches": [...]}（舊的在前）。找不到回傳 None。"""
    try:
        return _load(_player_path(clean_name(name)))
    except InvalidNameError:
        return None
 
 
def calc_coin_reward(duration_seconds: float, difficulty: str = "") -> int:
    """依擊敗 Boss 的速度與難度倍率計算金幣獎勵。"""
    if duration_seconds <= 50:
        base = config.COIN_REWARD_FAST
    elif duration_seconds <= 200:
        base = config.COIN_REWARD_MEDIUM
    else:
        base = config.COIN_REWARD_SLOW
    mult = config.COIN_DIFFICULTY_MULT.get(difficulty, 1.0)
    return int(round(base * mult))


def add_match(name, *, result, boss, difficulty, player_health, boss_health, enraged, duration_seconds):
    """新增一場對戰並立刻存檔，回傳這筆紀錄。
    result：玩家的結果，"win" 或 "loss"。boss / difficulty：config 裡的代號，例如 "demon"、"normal"。
    duration_seconds：對戰秒數，不含開場倒數。
    """
    match = {
        "date": _now(),
        "result": result,
        "boss": boss,
        "difficulty": difficulty,
        "player_health": player_health,
        "boss_health": boss_health,
        "enraged": enraged,
        "duration_seconds": duration_seconds,
    }
    _check_match(match)
    match["duration_seconds"] = round(duration_seconds, 2)
    earned = calc_coin_reward(duration_seconds, difficulty) if result == "win" else 0
    match["coins_earned"] = earned
    data = load_player(name)
    if data is None:
        raise PlayerNotFoundError(f"Player not found: {name}")
    data["coins"] = data.get("coins", 0) + earned
    data["matches"].append(match)
    _save(_player_path(data["name"]), data)
    return match


def buy_item(name: str, item_id: str, price: int, consumable: bool = False):
    """使用金幣購買商品並存檔。consumable=True 可重複購買並存入 inventory；否則限購一次存入 owned_items。"""
    data = load_player(name)
    if data is None:
        raise PlayerNotFoundError(f"Player not found: {name}")
    coins = data.get("coins", 0)
    if coins < price:
        raise SaveError("Not enough coins")
    if consumable:
        inv = data.setdefault("inventory", {})
        inv[item_id] = inv.get(item_id, 0) + 1
    else:
        owned = data.setdefault("owned_items", [])
        if item_id in owned:
            raise SaveError("Already owned")
        owned.append(item_id)
    data["coins"] = coins - price
    _save(_player_path(data["name"]), data)
    return data


def consume_item(name: str, item_id: str) -> tuple[dict[str, int], dict[str, str | None]]:
    """消耗一瓶背包中的消耗品並存檔；用完時從背包移除並自動卸下，回傳 (inventory, equipped)。"""
    data = load_player(name)
    if data is None:
        raise PlayerNotFoundError(f"Player not found: {name}")
    inv = data.setdefault("inventory", {})
    count = inv.get(item_id, 0)
    if count <= 0:
        raise SaveError("Out of stock")
    if count - 1 <= 0:
        del inv[item_id]
    else:
        inv[item_id] = count - 1
    eq = data.setdefault("equipped", {"potion": None, "gear": None})
    if eq.get("potion") == item_id and item_id not in inv:
        eq["potion"] = None
    _save(_player_path(data["name"]), data)
    return dict(inv), dict(eq)


def set_equipped(name: str, slot: str, item_id: str | None) -> dict[str, str | None]:
    """裝備或卸下戰前攜帶的道具（slot 為 'potion' 或 'gear'）。"""
    if slot not in ("potion", "gear"):
        raise SaveError(f"Invalid equipment slot: {slot}")
    data = load_player(name)
    if data is None:
        raise PlayerNotFoundError(f"Player not found: {name}")
    if item_id is not None:
        if slot == "potion" and data.get("inventory", {}).get(item_id, 0) <= 0:
            raise SaveError("Potion not in inventory")
        if slot == "gear" and item_id not in data.get("owned_items", []):
            raise SaveError("Gear not owned")
    eq = data.setdefault("equipped", {"potion": None, "gear": None})
    eq[slot] = item_id
    _save(_player_path(data["name"]), data)
    return dict(eq)
 
 
def _compute_best_times(matches) -> dict[tuple[str, str], float]:
    best: dict[tuple[str, str], float] = {}
    for m in matches:
        if m["result"] != "win":
            continue
        key = (m["boss"], m["difficulty"])
        dur = m["duration_seconds"]
        if key not in best or dur < best[key]:
            best[key] = dur
    return best


def get_best_times(name) -> dict[tuple[str, str], float]:
    """每個打贏過的 (boss, difficulty) -> 最快通關秒數。闖關模式用它判斷「這個難度打完了沒」來解鎖下一個難度。"""
    data = load_player(name)
    if data is None:
        raise PlayerNotFoundError(f"Player not found: {name}")
    return _compute_best_times(data["matches"])


def get_stats(name):
    """玩家統計：{"matches": 總場數, "wins": 勝場, "losses": 敗場, "best_times": {(boss, difficulty): 秒}}。
    best_times 只算獲勝的場次；沒贏過的組合不在裡面，請用 best_times.get((boss, difficulty))，會得到 None。
    """
    data = load_player(name)
    if data is None:
        raise PlayerNotFoundError(f"Player not found: {name}")
    wins = [m for m in data["matches"] if m["result"] == "win"]
    total = len(data["matches"])
    owned = list(data.get("owned_items", []))
    inv = {k: v for k, v in data.get("inventory", {}).items() if v > 0}
    raw_eq = data.get("equipped", {})
    eq_potion = raw_eq.get("potion")
    eq_gear = raw_eq.get("gear")
    if eq_potion not in inv:
        eq_potion = None
    if eq_gear not in owned:
        eq_gear = None
    return {
        "matches": total,
        "wins": len(wins),
        "losses": total - len(wins),
        "best_times": _compute_best_times(wins),
        "coins": data.get("coins", 0),
        "owned_items": owned,
        "inventory": inv,
        "equipped": {"potion": eq_potion, "gear": eq_gear},
    }