import copy
import random
import pygame
import config
import save_data
import settings
from core import step
from frontend import assets, audio, keyboard, render

ORDER = config.DIFFICULTY_ORDER

# 畫面流程：player（輸入名字／選存檔）-> stage（選關卡）-> difficulty（選難度）-> battle（戰鬥）
SCREEN_PLAYER = "player"
SCREEN_STAGE = "stage"
SCREEN_DIFFICULTY = "difficulty"
SCREEN_SHOP = "shop"
SCREEN_INVENTORY = "inventory"
SCREEN_SETTINGS = "settings"
SCREEN_BATTLE = "battle"

def main():
    pygame.init()
    pygame.display.set_caption("Boss Rush")
    user_settings = settings.load_settings()

    def _check_window_bounds(rw, rh, fullscreen):
        """檢查視窗尺寸與位置是否超過使用者螢幕或標題列跑到螢幕外，回傳 True 代表合法。"""
        desktop_sizes = pygame.display.get_desktop_sizes()
        if not desktop_sizes:
            return True
        dw, dh = desktop_sizes[0]
        if rw > dw or rh > dh:
            return False
        if fullscreen:
            return True
        try:
            from pygame._sdl2.video import Window
            win = Window.from_display_module()
            wx, wy = win.position
            # 視窗標題列跑到螢幕上方外、或左右／下方超出螢幕範圍導致無法拖曳
            if wy < 0 or wx < 0 or wx + rw > dw or wy + rh > dh:
                return False
        except Exception:
            pass
        return True

    def apply_display(cfg):
        """套用解析度與視窗模式；若超過螢幕尺寸或跑到螢幕外，強制還原預設解析度並回傳 (window, error_msg)。"""
        res_idx = cfg.get("resolution_index", config.DEFAULT_RESOLUTION_INDEX)
        rw, rh = config.RESOLUTIONS[res_idx]
        fullscreen = bool(cfg.get("fullscreen", False))
        flags = pygame.FULLSCREEN if fullscreen else 0

        desktop_sizes = pygame.display.get_desktop_sizes()
        if desktop_sizes and (rw > desktop_sizes[0][0] or rh > desktop_sizes[0][1]):
            cfg["resolution_index"] = config.DEFAULT_RESOLUTION_INDEX
            dw, dh = config.RESOLUTIONS[config.DEFAULT_RESOLUTION_INDEX]
            win_surf = pygame.display.set_mode((dw, dh), flags)
            return win_surf, "Screen Error: Resolution exceeds screen size! Reverted to default."

        try:
            win_surf = pygame.display.set_mode((rw, rh), flags)
        except pygame.error:
            cfg["resolution_index"] = config.DEFAULT_RESOLUTION_INDEX
            dw, dh = config.RESOLUTIONS[config.DEFAULT_RESOLUTION_INDEX]
            win_surf = pygame.display.set_mode((dw, dh), flags)
            return win_surf, "Screen Error: Failed to apply resolution! Reverted to default."

        if not _check_window_bounds(rw, rh, fullscreen):
            cfg["resolution_index"] = config.DEFAULT_RESOLUTION_INDEX
            dw, dh = config.RESOLUTIONS[config.DEFAULT_RESOLUTION_INDEX]
            win_surf = pygame.display.set_mode((dw, dh), flags)
            return win_surf, "Screen Error: Window went off-screen! Reverted to default."

        return win_surf, ""

    window, startup_screen_err = apply_display(user_settings)
    if startup_screen_err:
        settings.save_settings(user_settings)
    icon = pygame.image.load(assets.resource_path("assets", "icon", "icon.png"))
    pygame.display.set_icon(icon)
    canvas = pygame.Surface((config.INTERNAL_WIDTH, config.INTERNAL_HEIGHT))
    clock = pygame.time.Clock()

    def to_canvas(pos):
        ww, wh = window.get_size()
        return (
            pos[0] * config.INTERNAL_WIDTH // max(1, ww),
            pos[1] * config.INTERNAL_HEIGHT // max(1, wh),
        )

    # 素材：必須在 set_mode 之後、迴圈之前載入，而且只載入一次
    sprites = {}                                 # 角色名稱 -> 動畫。用到才載入、載過就不再載（每隻角色都放大過，很吃記憶體）

    def get_sprites(name):
        if name not in sprites:
            sprites[name] = assets.load_all_animations(name)
        return sprites[name]

    shield_frames = assets.load_shield()
    stage_backgrounds = {
        s.get("bg", config.BACKGROUND_FILE): assets.load_background(s.get("bg", config.BACKGROUND_FILE))
        for s in config.STAGES
    }
    menu_background = assets.load_background(config.MENU_BACKGROUND_FILE)
    shop_background = assets.load_background(config.SHOP_BACKGROUND_FILE)
    shop_merchant = assets.load_shop_merchant()
    shop_sign = assets.load_shop_sign()
    shop_panel = assets.load_shop_panel()
    shop_icons = assets.load_shop_item_icons()
    settings_icon = assets.load_settings_icon((44, 44))
    inventory_icon = assets.load_inventory_icon((44, 44))
    sfx = audio.AudioManager()
    sfx.set_bgm_volume(user_settings["bgm_volume"])
    sfx.set_sfx_volume(user_settings["sfx_volume"])
    sfx.set_muted(user_settings["muted"])
    sfx.play_bgm("menu")
    keyboard.apply_controls(user_settings["controls"])
    settings_draft = copy.deepcopy(user_settings)
    rebinding_action = None
    settings_notice = startup_screen_err
    settings_notice_ok = not bool(startup_screen_err)
    font = pygame.font.Font(None, 22)
    font_menu_option = pygame.font.Font(None, 28)
    font_menu_title = pygame.font.Font(None, 46)
    font_big = pygame.font.Font(None, 90)
    font_countdown = pygame.font.Font(None, 270)

    get_sprites("soldier")
    boss_previews = {}                           # 大地圖上的 Boss 待機動畫
    map_sizes = {"boss": (90, 84), "demon": (82, 78), "skeleton": (84, 84)}
    for i, stage in enumerate(config.STAGES):
        if stage["boss"]:
            facing = render.STAGE_MAP_SPOTS[i][2] if i < len(render.STAGE_MAP_SPOTS) else "left"
            size = map_sizes.get(stage["boss"], (88, 84))
            boss_previews[stage["boss"]] = render.make_boss_preview(
                get_sprites(stage["boss"]), size, facing=facing
            )

    stage_index = 0                              # 目前進入的關卡
    stage_cursor = 0                             # 關卡畫面上游標停在哪一張卡片
    boss_name = config.STAGES[stage_index]["boss"]
    difficulty = ORDER[0]
    menu_index = 0
    state = step.new_game(difficulty=difficulty, boss=boss_name)
    countdown_frames = 0                         # 開戰倒數剩餘幀數（3, 2, 1）

    tutorial_seen = False                        # 本次啟動是否已顯示過一次性新手教學
    in_tutorial = False                          # 是否正在進行新手教學
    tutorial_step = 0                            # 目前教學步驟（0~3）
    tutorial_action_done = False                 # 該步驟的指定動作是否已練習過

    # 存檔
    players = save_data.list_players()
    current_player = players[0] if players else None
    wins = losses = None
    coins = 0
    owned_items: list[str] = []
    inventory: dict[str, int] = {}
    equipped: dict[str, str | None] = {"potion": None, "gear": None}
    inventory_feedback = ""
    show_gear_info = False
    battle_potion_used = False
    best_times: dict[tuple[str, str], float] = {}
    player_input_text = ""
    player_error = ""
    shop_quote = config.SHOP_MERCHANT_QUOTES[0] if config.SHOP_MERCHANT_QUOTES else ""
    shop_quote_changed_at = -9999
    shop_selected_index = None
    shop_scroll_y = 0
    shop_feedback = ""
    shop_feedback_ok = True
    shop_feedback_until = 0
    screen = SCREEN_STAGE if current_player else SCREEN_PLAYER
    if screen == SCREEN_PLAYER:
        pygame.key.start_text_input()
    else:
        pygame.key.stop_text_input()

    battle_frames = 0
    match_saved = False
    match_summary = None

    last_input = 0                               # 只在除錯輸出用
    running = True

    # ------------------------------------------------------------ 存檔 / 進度
    def refresh_player():
        nonlocal wins, losses, coins, owned_items, inventory, equipped, best_times
        wins = losses = None
        coins = 0
        owned_items = []
        inventory = {}
        equipped = {"potion": None, "gear": None}
        best_times = {}
        if current_player is None:
            return
        try:
            stats = save_data.get_stats(current_player)
            wins, losses = stats["wins"], stats["losses"]
            coins = stats["coins"]
            owned_items = stats["owned_items"]
            inventory = stats["inventory"]
            equipped = stats["equipped"]
            best_times = stats["best_times"]
        except save_data.SaveError:
            pass

    def open_inventory():
        nonlocal screen, inventory_feedback
        screen = SCREEN_INVENTORY
        inventory_feedback = ""
        sfx.play_sfx("menu_confirm")

    def toggle_equip(slot, item_id):
        nonlocal equipped, inventory_feedback
        if current_player is None:
            return
        new_id = None if equipped.get(slot) == item_id else item_id
        try:
            equipped = save_data.set_equipped(current_player, slot, new_id)
            if new_id is None:
                inventory_feedback = f"Unequipped {slot}."
            else:
                item_name = next((x["name"] for x in config.SHOP_ITEMS if x["id"] == new_id), new_id)
                inventory_feedback = f"Equipped {item_name}!"
            sfx.play_sfx("menu_confirm")
        except save_data.SaveError as e:
            inventory_feedback = str(e)
            sfx.play_sfx("menu_move")

    def open_shop():
        nonlocal screen, shop_quote, shop_quote_changed_at, shop_selected_index, shop_scroll_y
        nonlocal shop_feedback, shop_feedback_until
        screen = SCREEN_SHOP
        shop_quote = config.SHOP_MERCHANT_QUOTES[0] if config.SHOP_MERCHANT_QUOTES else ""
        shop_quote_changed_at = pygame.time.get_ticks()
        shop_selected_index = None
        shop_scroll_y = 0
        shop_feedback = ""
        shop_feedback_until = 0
        sfx.play_sfx("menu_confirm")

    def set_shop_feedback(msg, ok=True):
        nonlocal shop_feedback, shop_feedback_ok, shop_feedback_until
        shop_feedback = msg
        shop_feedback_ok = ok
        shop_feedback_until = pygame.time.get_ticks() + 2000

    def buy_selected_item():
        if current_player is None or shop_selected_index is None:
            return
        if not (0 <= shop_selected_index < len(config.SHOP_ITEMS)):
            return
        item = config.SHOP_ITEMS[shop_selected_index]
        try:
            save_data.buy_item(
                current_player,
                item["id"],
                item["price"],
                consumable=bool(item.get("consumable", False)),
            )
            refresh_player()
            set_shop_feedback(f"Purchased {item['name']}!", True)
            sfx.play_sfx("potion")
        except save_data.SaveError as e:
            set_shop_feedback(str(e), False)
            sfx.play_sfx("menu_move")

    def try_use_potion(potion_id):
        nonlocal state, inventory, equipped, battle_potion_used
        if in_tutorial or countdown_frames > 0 or battle_potion_used:
            return
        if any(f.action == "death" for f in state.fighters):
            return
        if not potion_id or inventory.get(potion_id, 0) <= 0:
            sfx.play_sfx("menu_move")
            return
        new_state, used = step.use_potion(state, 1 - state.ai_index, potion_id)
        if not used:
            sfx.play_sfx("menu_move")
            return
        state = new_state
        battle_potion_used = True
        if current_player is not None:
            try:
                inventory, equipped = save_data.consume_item(current_player, potion_id)
            except save_data.SaveError:
                pass
        sfx.play_sfx("potion")

    def next_merchant_quote():
        nonlocal shop_quote, shop_quote_changed_at
        quotes = config.SHOP_MERCHANT_QUOTES
        if not quotes:
            return
        if len(quotes) > 1:
            choices = [q for q in quotes if q != shop_quote]
            shop_quote = random.choice(choices) if choices else random.choice(quotes)
        else:
            shop_quote = quotes[0]
        shop_quote_changed_at = pygame.time.get_ticks()
        sfx.play_sfx("menu_move")

    def unlocked_count(boss):
        """這一關解鎖了幾個難度：EASY 一定開放，打贏前一個難度才開放下一個。"""
        n = 1
        while n < len(ORDER) and (boss, ORDER[n - 1]) in best_times:
            n += 1
        return n

    def select_player(name):
        nonlocal players, current_player, screen, player_error, stage_cursor
        current_player = name
        players = save_data.list_players()
        refresh_player()
        player_error = ""
        stage_cursor = stage_index
        screen = SCREEN_STAGE
        pygame.key.stop_text_input()

    def open_player_menu():
        nonlocal screen, player_input_text, player_error
        screen = SCREEN_PLAYER
        player_input_text = ""
        player_error = ""
        pygame.key.start_text_input()
        sfx.play_sfx("menu_move")

    def enter_stage(i):
        nonlocal stage_index, boss_name, menu_index, screen
        if config.STAGES[i]["boss"] is None:     # COMING SOON
            return
        stage_index = i
        boss_name = config.STAGES[i]["boss"]
        menu_index = unlocked_count(boss_name) - 1   # 游標預設停在最新解鎖的難度
        screen = SCREEN_DIFFICULTY
        sfx.play_sfx("menu_confirm")

    def back_to_difficulty_menu():
        nonlocal screen, in_tutorial, menu_index
        if difficulty in ORDER:
            menu_index = ORDER.index(difficulty)
        in_tutorial = False
        screen = SCREEN_DIFFICULTY
        sfx.play_bgm("menu")

    # ------------------------------------------------------------ 戰鬥
    def start_match(diff_key, force_tutorial=False):
        nonlocal difficulty, state, countdown_frames, tutorial_seen, in_tutorial, tutorial_step, tutorial_action_done
        nonlocal screen, battle_frames, match_saved, match_summary, show_gear_info, battle_potion_used
        if ORDER.index(diff_key) >= unlocked_count(boss_name):   # 還沒解鎖
            return
        difficulty = diff_key
        eq_gear = [equipped["gear"]] if equipped.get("gear") else ()
        state = step.new_game(difficulty=difficulty, boss=boss_name, owned_items=eq_gear)
        screen = SCREEN_BATTLE
        battle_frames = 0
        match_saved = False
        match_summary = None
        show_gear_info = False
        battle_potion_used = False
        sfx.play_bgm("battle")
        if force_tutorial or not tutorial_seen:
            tutorial_seen = True
            in_tutorial = True
            tutorial_step = 0
            tutorial_action_done = False
            countdown_frames = 0
        else:
            in_tutorial = False
            countdown_frames = config.COUNTDOWN_SECONDS * config.FPS

    def finish_tutorial():
        nonlocal state, in_tutorial, countdown_frames, battle_frames, match_saved, match_summary, show_gear_info, battle_potion_used
        in_tutorial = False
        eq_gear = [equipped["gear"]] if equipped.get("gear") else ()
        state = step.new_game(difficulty=difficulty, boss=boss_name, owned_items=eq_gear)
        battle_frames = 0
        match_saved = False
        match_summary = None
        show_gear_info = False
        battle_potion_used = False
        countdown_frames = config.COUNTDOWN_SECONDS * config.FPS

    def advance_tutorial():
        nonlocal tutorial_step, tutorial_action_done
        if tutorial_step + 1 < len(render.TUTORIAL_STEPS):
            tutorial_step += 1
            tutorial_action_done = False
        else:
            finish_tutorial()

    def record_match():
        """分出勝負時寫入存檔，並產生結算畫面的訊息（時間、新紀錄、解鎖）。"""
        nonlocal players, match_summary
        duration_sec = round(battle_frames / config.FPS, 2)
        p1 = state.fighters[1 - state.ai_index]
        boss = state.fighters[state.ai_index]
        result = "win" if boss.action == "death" and p1.action != "death" else "loss"
        parts = [f"Time: {duration_sec:.1f}s"]

        if current_player is not None:
            prev_best = best_times.get((boss_name, difficulty))
            was_unlocked = unlocked_count(boss_name)
            was_all_cleared = all((boss_name, d) in best_times for d in ORDER)
            earned = 0
            try:
                match_record = save_data.add_match(
                    current_player,
                    result=result,
                    boss=boss_name,
                    difficulty=difficulty,
                    player_health=p1.health,
                    boss_health=boss.health,
                    enraged=boss.enraged,
                    duration_seconds=duration_sec,
                )
                raw_earned = match_record.get("coins_earned", 0)
                earned = raw_earned if isinstance(raw_earned, int) and not isinstance(raw_earned, bool) else 0
                players = save_data.list_players()
            except save_data.SaveError:
                pass
            refresh_player()

            if result == "win":
                if earned > 0:
                    parts.append(f"+{earned} G")
                if prev_best is None or duration_sec < prev_best:
                    parts.append("NEW BEST!")
                now_unlocked = unlocked_count(boss_name)
                if now_unlocked > was_unlocked:
                    parts.append(f"{config.DIFFICULTIES[ORDER[now_unlocked - 1]]['name']} UNLOCKED!")
                elif not was_all_cleared and all((boss_name, d) in best_times for d in ORDER):
                    parts.append("STAGE CLEARED!")
        match_summary = "  |  ".join(parts)

    refresh_player()

    while running:
        # 1. 事件
        for event in pygame.event.get():
            mpos = to_canvas(event.pos) if hasattr(event, "pos") else (0, 0)
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_F3:
                user_settings["muted"] = sfx.toggle_mute()
                if screen == SCREEN_SETTINGS:
                    settings_draft["muted"] = user_settings["muted"]

            # ---- 玩家存檔畫面：輸入名字建立，或點選既有玩家
            elif screen == SCREEN_PLAYER:
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        if current_player is not None:
                            screen = SCREEN_STAGE
                            player_error = ""
                            pygame.key.stop_text_input()
                        else:
                            running = False
                    elif event.key == pygame.K_BACKSPACE:
                        player_input_text = player_input_text[:-1]
                        player_error = ""
                    elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                        try:
                            created = save_data.create_player(player_input_text)
                            sfx.play_sfx("menu_confirm")
                            player_input_text = ""
                            select_player(created["name"])
                        except save_data.SaveError as e:
                            player_error = str(e)
                    elif event.unicode and event.unicode.isprintable() and len(player_input_text) < save_data.MAX_NAME_LENGTH:
                        player_input_text += event.unicode
                        player_error = ""
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    for name, rect in render.get_player_option_rects(players):
                        if rect.collidepoint(mpos):
                            sfx.play_sfx("menu_confirm")
                            select_player(name)
                            break

            # ---- 關卡選擇畫面
            elif screen == SCREEN_STAGE:
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        running = False
                    elif event.key == pygame.K_p:
                        open_player_menu()
                    elif event.key == pygame.K_i:
                        open_inventory()
                    elif event.key in (pygame.K_LEFT, pygame.K_a):
                        stage_cursor = (stage_cursor - 1) % len(config.STAGES)
                        sfx.play_sfx("menu_move")
                    elif event.key in (pygame.K_RIGHT, pygame.K_d):
                        stage_cursor = (stage_cursor + 1) % len(config.STAGES)
                        sfx.play_sfx("menu_move")
                    elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                        enter_stage(stage_cursor)
                elif event.type == pygame.MOUSEMOTION:
                    for i, rect in enumerate(render.get_stage_card_rects()):
                        if rect.collidepoint(mpos):
                            stage_cursor = i
                            break
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if render.get_player_bar_rect().collidepoint(mpos):
                        open_player_menu()
                    elif render.get_inventory_icon_rect().collidepoint(mpos):
                        open_inventory()
                    elif render.get_settings_icon_rect().collidepoint(mpos):
                        settings_draft = copy.deepcopy(user_settings)
                        rebinding_action = None
                        settings_notice = ""
                        settings_notice_ok = True
                        screen = SCREEN_SETTINGS
                        sfx.play_sfx("menu_confirm")
                    elif render.get_shop_hut_rect().collidepoint(mpos):
                        open_shop()
                    else:
                        for i, rect in enumerate(render.get_stage_card_rects()):
                            if rect.collidepoint(mpos):
                                stage_cursor = i
                                enter_stage(i)
                                break

            # ---- 背包畫面
            elif screen == SCREEN_INVENTORY:
                irects = render.get_inventory_rects(inventory, owned_items)
                if event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE, pygame.K_i):
                        screen = SCREEN_STAGE
                        sfx.play_sfx("menu_move")
                    elif event.key == pygame.K_p:
                        open_player_menu()
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if render.get_player_bar_rect().collidepoint(mpos):
                        open_player_menu()
                    elif irects["close"].collidepoint(mpos):
                        screen = SCREEN_STAGE
                        sfx.play_sfx("menu_move")
                    elif irects["slot_potion"].collidepoint(mpos) and equipped.get("potion"):
                        toggle_equip("potion", equipped["potion"])
                    elif irects["slot_gear"].collidepoint(mpos) and equipped.get("gear"):
                        toggle_equip("gear", equipped["gear"])
                    else:
                        handled = False
                        for pid, rect in irects["potions"]:
                            if rect.collidepoint(mpos):
                                toggle_equip("potion", pid)
                                handled = True
                                break
                        if not handled:
                            for gid, rect in irects["gears"]:
                                if rect.collidepoint(mpos):
                                    toggle_equip("gear", gid)
                                    break

            # ---- 設定畫面
            elif screen == SCREEN_SETTINGS:
                srects = render.get_settings_rects()
                if event.type == pygame.KEYDOWN:
                    if rebinding_action is not None:
                        if event.key != pygame.K_ESCAPE:
                            old_key = settings_draft["controls"][rebinding_action]
                            for act, k in list(settings_draft["controls"].items()):
                                if k == event.key and act != rebinding_action:
                                    settings_draft["controls"][act] = old_key
                            settings_draft["controls"][rebinding_action] = event.key
                            settings_notice = ""
                            sfx.play_sfx("menu_confirm")
                        rebinding_action = None
                    elif event.key == pygame.K_ESCAPE:
                        sfx.set_bgm_volume(user_settings["bgm_volume"])
                        sfx.set_sfx_volume(user_settings["sfx_volume"])
                        sfx.set_muted(user_settings["muted"])
                        screen = SCREEN_STAGE
                        sfx.play_sfx("menu_move")
                elif event.type == pygame.MOUSEMOTION and pygame.mouse.get_pressed()[0]:
                    if srects["bgm_bar"].inflate(0, 10).collidepoint(mpos):
                        rel = (mpos[0] - srects["bgm_bar"].x) / max(1, srects["bgm_bar"].w)
                        settings_draft["bgm_volume"] = max(0.0, min(1.0, round(rel, 2)))
                        sfx.set_bgm_volume(settings_draft["bgm_volume"])
                    elif srects["sfx_bar"].inflate(0, 10).collidepoint(mpos):
                        rel = (mpos[0] - srects["sfx_bar"].x) / max(1, srects["sfx_bar"].w)
                        settings_draft["sfx_volume"] = max(0.0, min(1.0, round(rel, 2)))
                        sfx.set_sfx_volume(settings_draft["sfx_volume"])
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    rebinding_action = None
                    settings_notice = ""
                    if srects["bgm_bar"].inflate(0, 10).collidepoint(mpos):
                        rel = (mpos[0] - srects["bgm_bar"].x) / max(1, srects["bgm_bar"].w)
                        settings_draft["bgm_volume"] = max(0.0, min(1.0, round(rel, 2)))
                        sfx.set_bgm_volume(settings_draft["bgm_volume"])
                    elif srects["sfx_bar"].inflate(0, 10).collidepoint(mpos):
                        rel = (mpos[0] - srects["sfx_bar"].x) / max(1, srects["sfx_bar"].w)
                        settings_draft["sfx_volume"] = max(0.0, min(1.0, round(rel, 2)))
                        sfx.set_sfx_volume(settings_draft["sfx_volume"])
                        sfx.play_sfx("menu_move")
                    elif srects["mute_box"].collidepoint(mpos):
                        settings_draft["muted"] = not settings_draft["muted"]
                        sfx.set_muted(settings_draft["muted"])
                        sfx.play_sfx("menu_move")
                    elif srects["res_prev"].collidepoint(mpos):
                        settings_draft["resolution_index"] = (settings_draft["resolution_index"] - 1) % len(config.RESOLUTIONS)
                        sfx.play_sfx("menu_move")
                    elif srects["res_next"].collidepoint(mpos):
                        settings_draft["resolution_index"] = (settings_draft["resolution_index"] + 1) % len(config.RESOLUTIONS)
                        sfx.play_sfx("menu_move")
                    elif srects["windowed"].collidepoint(mpos):
                        settings_draft["fullscreen"] = False
                        sfx.play_sfx("menu_move")
                    elif srects["fullscreen"].collidepoint(mpos):
                        settings_draft["fullscreen"] = True
                        sfx.play_sfx("menu_move")
                    elif srects["hitbox_box"].collidepoint(mpos):
                        settings_draft["show_hitbox"] = not settings_draft.get("show_hitbox", False)
                        sfx.play_sfx("menu_move")
                    elif srects["default"].collidepoint(mpos):
                        settings_draft = settings.default_settings()
                        sfx.set_bgm_volume(settings_draft["bgm_volume"])
                        sfx.set_sfx_volume(settings_draft["sfx_volume"])
                        sfx.set_muted(settings_draft["muted"])
                        settings_notice = "Reset to defaults (click APPLY to save)"
                        settings_notice_ok = True
                        sfx.play_sfx("menu_move")
                    elif srects["apply"].collidepoint(mpos):
                        user_settings = copy.deepcopy(settings_draft)
                        window, screen_err = apply_display(user_settings)
                        if screen_err:
                            settings_draft["resolution_index"] = user_settings["resolution_index"]
                            settings_notice = screen_err
                            settings_notice_ok = False
                            sfx.play_sfx("menu_move")
                        else:
                            settings_notice = "Settings applied & saved!"
                            settings_notice_ok = True
                            sfx.play_sfx("menu_confirm")
                        sfx.set_bgm_volume(user_settings["bgm_volume"])
                        sfx.set_sfx_volume(user_settings["sfx_volume"])
                        sfx.set_muted(user_settings["muted"])
                        keyboard.apply_controls(user_settings["controls"])
                        settings.save_settings(user_settings)
                    elif srects["close"].collidepoint(mpos):
                        sfx.set_bgm_volume(user_settings["bgm_volume"])
                        sfx.set_sfx_volume(user_settings["sfx_volume"])
                        sfx.set_muted(user_settings["muted"])
                        screen = SCREEN_STAGE
                        sfx.play_sfx("menu_move")
                    else:
                        for action, btn_rect in srects["controls"].items():
                            if btn_rect.collidepoint(mpos):
                                rebinding_action = action
                                sfx.play_sfx("menu_move")
                                break

            # ---- 商店畫面
            elif screen == SCREEN_SHOP:
                if event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
                        screen = SCREEN_STAGE
                        sfx.play_sfx("menu_move")
                    elif event.key == pygame.K_p:
                        open_player_menu()
                    elif event.key == pygame.K_i:
                        open_inventory()
                    elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                        buy_selected_item()
                elif event.type == pygame.MOUSEWHEEL:
                    max_scroll = render.get_shop_max_scroll()
                    shop_scroll_y = max(0, min(max_scroll, shop_scroll_y - event.y * 32))
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if render.get_player_bar_rect().collidepoint(mpos):
                        open_player_menu()
                    elif (render.get_shop_merchant_rect().collidepoint(mpos)
                          or (shop_quote and render.get_shop_bubble_rect(font, shop_quote).collidepoint(mpos))):
                        next_merchant_quote()
                    elif shop_selected_index is not None and render.get_shop_buy_button_rect().collidepoint(mpos):
                        buy_selected_item()
                    elif render.get_shop_viewport_rect().collidepoint(mpos):
                        for i, rect in render.get_shop_item_rects(shop_scroll_y):
                            if rect.collidepoint(mpos):
                                shop_selected_index = i
                                sfx.play_sfx("menu_move")
                                break

            # ---- 難度選擇畫面（某一關內）
            elif screen == SCREEN_DIFFICULTY:
                if event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
                        stage_cursor = stage_index
                        screen = SCREEN_STAGE
                        sfx.play_sfx("menu_move")
                    elif event.key == pygame.K_p:
                        open_player_menu()
                    elif event.key == pygame.K_i:
                        open_inventory()
                    elif event.key in (pygame.K_UP, pygame.K_w):
                        menu_index = (menu_index - 1) % len(ORDER)
                        sfx.play_sfx("menu_move")
                    elif event.key in (pygame.K_DOWN, pygame.K_s):
                        menu_index = (menu_index + 1) % len(ORDER)
                        sfx.play_sfx("menu_move")
                    elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                        if menu_index < unlocked_count(boss_name):
                            sfx.play_sfx("menu_confirm")
                            start_match(ORDER[menu_index])
                elif event.type == pygame.MOUSEMOTION:
                    for i, (_, rect) in enumerate(render.get_menu_option_rects()):
                        if rect.collidepoint(mpos):
                            menu_index = i
                            break
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if render.get_player_bar_rect().collidepoint(mpos):
                        open_player_menu()
                    else:
                        for i, (key, rect) in enumerate(render.get_menu_option_rects()):
                            if rect.collidepoint(mpos):
                                menu_index = i
                                if i < unlocked_count(boss_name):
                                    sfx.play_sfx("menu_confirm")
                                    start_match(key)
                                break

            # ---- 戰鬥中
            else:
                if event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_ESCAPE, pygame.K_m, pygame.K_TAB):
                        back_to_difficulty_menu()
                    elif event.key == pygame.K_h:
                        start_match(difficulty, force_tutorial=True)
                    elif in_tutorial and event.key == pygame.K_n:
                        advance_tutorial()
                    elif in_tutorial and event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                        finish_tutorial()
                    elif not in_tutorial and event.key == pygame.K_r:
                        start_match(difficulty)
                    elif event.key == user_settings["controls"].get("use_potion"):
                        try_use_potion(equipped.get("potion"))
                    elif event.key == user_settings["controls"].get("gear_info"):
                        show_gear_info = not show_gear_info
                        sfx.play_sfx("menu_move")
                elif in_tutorial and event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if render.get_tutorial_next_rect().collidepoint(mpos):
                        advance_tutorial()

        # 2. 只有戰鬥畫面才推進遊戲幀
        if screen == SCREEN_BATTLE:
            if in_tutorial:
                player_input = keyboard.read_input(keyboard.KEY_MAP_P1)
                # 教學期間 Boss 站在原地待機、不扣血，玩家衝能保持滿格方便自由練習招式
                prev_state = state
                state = step.step_game(state, (player_input, 0))
                p1, boss = state.fighters
                p1 = step.replace(p1, energy=config.CHARACTERS[p1.character]["max_energy"])
                boss = step.replace(boss, health=boss.max_health, dot_frames_left=0)
                state = step.replace(state, fighters=(p1, boss))
                sfx.emit_frame_events(prev_state, state)

                # 標記玩家是否已嘗試過該步驟的動作（不自動跳步，由玩家按 N 決定何時進入下一步／開始）
                if tutorial_step == 0 and (player_input & (config.INPUT_LEFT | config.INPUT_RIGHT)):
                    tutorial_action_done = True
                elif tutorial_step == 1 and (p1.action == "jump" or (player_input & config.INPUT_UP)):
                    tutorial_action_done = True
                elif tutorial_step == 2 and p1.action in ("attack1", "skill1"):
                    tutorial_action_done = True
                elif tutorial_step == 3 and p1.action == "skill2":
                    tutorial_action_done = True
            elif countdown_frames > 0:
                if countdown_frames % config.FPS == 0:
                    sfx.play_sfx("countdown")
                countdown_frames -= 1
                if countdown_frames == 0:
                    sfx.play_sfx("fight")
                state = step.step_game(state, (0,) * len(state.fighters))
            else:
                player_input = keyboard.read_input(keyboard.KEY_MAP_P1)
                prev_state = state
                if not any(f.action == "death" for f in state.fighters):
                    battle_frames += 1
                state = step.step_vs_ai(state, player_input)
                sfx.emit_frame_events(prev_state, state)

                if not match_saved and any(f.action == "death" for f in state.fighters):
                    match_saved = True
                    record_match()

                if config.DEBUG_INPUT and player_input != last_input:
                    print(f"P1 {player_input:09b}")
                last_input = player_input

        # 3. 繪圖（只讀狀態，不改狀態）
        if screen == SCREEN_BATTLE:
            bg_file = config.STAGES[stage_index].get("bg", config.BACKGROUND_FILE)
            render.draw_background(canvas, stage_backgrounds.get(bg_file, menu_background))
            for fighter in state.fighters:
                render.draw_fighter(canvas, get_sprites(fighter.character), fighter, state.frame)
                render.draw_shield(canvas, shield_frames, fighter)
            for proj in state.projectiles:
                render.draw_projectile(canvas, state.fighters, proj, state.frame)

            if user_settings.get("show_hitbox", False):
                for fighter in state.fighters:
                    render.draw_hitbox(canvas, fighter)
                    render.draw_attack_hitbox(canvas, fighter)
                for proj in state.projectiles:
                    render.draw_projectile_hitbox(canvas, state.fighters, proj)
            loadout_keys = (
                keyboard.key_display_name(user_settings["controls"]["use_potion"]),
                keyboard.key_display_name(user_settings["controls"]["gear_info"]),
            )
            render.draw_hud(canvas, font, state, keyboard.SKILL_LABELS,
                            shop_icons=shop_icons, inventory=inventory,
                            equipped=equipped, show_gear_info=show_gear_info,
                            loadout_keys=loadout_keys, potion_used=battle_potion_used)
            render.draw_ko(canvas, font_big, font, state, match_summary)
            if in_tutorial:
                render.draw_tutorial(canvas, font_menu_option, font, tutorial_step, tutorial_action_done,
                                     controls=user_settings["controls"])
            elif countdown_frames > 0:
                render.draw_countdown(canvas, font_countdown, countdown_frames)
        else:
            render.draw_background(canvas, shop_background if screen == SCREEN_SHOP else menu_background)
            if screen == SCREEN_PLAYER:
                render.draw_player_menu(
                    canvas,
                    font_menu_title,
                    font_menu_option,
                    font,
                    players,
                    current_player,
                    player_input_text,
                    player_error,
                    can_cancel=(current_player is not None),
                )
            elif screen == SCREEN_STAGE:
                render.draw_stage_menu(
                    canvas,
                    font_menu_title,
                    font_menu_option,
                    font,
                    stage_cursor,
                    current_player,
                    wins,
                    losses,
                    best_times,
                    boss_previews,
                    coins=coins,
                    settings_icon=settings_icon,
                    inventory_icon=inventory_icon,
                    mouse_pos=to_canvas(pygame.mouse.get_pos()),
                )
            elif screen == SCREEN_INVENTORY:
                render.draw_inventory_menu(
                    canvas,
                    font_menu_option,
                    font,
                    current_player,
                    coins,
                    shop_icons,
                    inventory,
                    owned_items,
                    equipped,
                    mouse_pos=to_canvas(pygame.mouse.get_pos()),
                    feedback=inventory_feedback,
                )
            elif screen == SCREEN_SETTINGS:
                render.draw_settings_menu(
                    canvas,
                    font_menu_title,
                    font_menu_option,
                    font,
                    settings_draft,
                    rebinding_action=rebinding_action,
                    notice=settings_notice,
                    notice_ok=settings_notice_ok,
                )
            elif screen == SCREEN_SHOP:
                active_fb = shop_feedback if pygame.time.get_ticks() < shop_feedback_until else ""
                render.draw_shop_menu(
                    canvas,
                    font,
                    current_player,
                    coins,
                    shop_merchant,
                    shop_sign,
                    shop_panel=shop_panel,
                    shop_icons=shop_icons,
                    selected_index=shop_selected_index,
                    scroll_y=shop_scroll_y,
                    merchant_quote=shop_quote,
                    quote_pop_age_ms=pygame.time.get_ticks() - shop_quote_changed_at,
                    owned_items=owned_items,
                    inventory=inventory,
                    feedback=active_fb,
                    feedback_ok=shop_feedback_ok,
                )
            elif screen == SCREEN_DIFFICULTY:
                render.draw_difficulty_menu(
                    canvas,
                    font_menu_title,
                    font_menu_option,
                    font,
                    menu_index,
                    stage_index,
                    unlocked_count(boss_name),
                    best_times,
                    player_name=current_player,
                    wins=wins,
                    losses=losses,
                    coins=coins,
                )

        if window.get_size() == canvas.get_size():
            window.blit(canvas, (0, 0))
        else:
            pygame.transform.scale(canvas, window.get_size(), window)
        pygame.display.flip()

        # 4. 控制速度
        clock.tick(config.FPS)

    pygame.quit()


if __name__ == "__main__":
    main()
