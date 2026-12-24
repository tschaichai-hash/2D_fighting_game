import pygame
import config
from core import step
from frontend import assets, audio, keyboard, render


def main():
    pygame.init()
    pygame.display.set_caption("Final Project - Boss Mode")
    window = pygame.display.set_mode((config.INTERNAL_WIDTH, config.INTERNAL_HEIGHT))
    canvas = pygame.Surface((config.INTERNAL_WIDTH, config.INTERNAL_HEIGHT))
    clock = pygame.time.Clock()

    # 素材：必須在 set_mode 之後、迴圈之前載入，而且只載入一次
    sprites = {}                                 # 角色名稱 -> 動畫。用到才載入、載過就不再載（每隻角色都放大過，很吃記憶體）

    def get_sprites(name):
        if name not in sprites:
            sprites[name] = assets.load_all_animations(name)
        return sprites[name]

    def cycle_boss(current, delta):
        order = config.BOSS_ORDER
        if current not in order:
            return order[0]
        return order[(order.index(current) + delta) % len(order)]

    shield_frames = assets.load_shield()
    background = assets.load_background()
    sfx = audio.AudioManager()
    sfx.play_bgm("menu")
    font = pygame.font.Font(None, 22)
    font_menu_option = pygame.font.Font(None, 28)
    font_menu_title = pygame.font.Font(None, 46)
    font_big = pygame.font.Font(None, 90)
    font_countdown = pygame.font.Font(None, 270)

    difficulty = config.DEFAULT_DIFFICULTY
    boss_name = config.DEFAULT_BOSS              # 要打哪一隻 Boss，選單裡用 A/D 或 左右鍵切換
    get_sprites("soldier")
    get_sprites(boss_name)
    state = step.new_game(difficulty=difficulty, boss=boss_name)
    countdown_frames = 0                         # 開戰倒數剩餘幀數（3, 2, 1）

    tutorial_seen = False                        # 本次啟動是否已顯示過一次性新手教學
    in_tutorial = False                          # 是否正在進行新手教學
    tutorial_step = 0                            # 目前教學步驟（0~3）
    tutorial_action_done = False                 # 該步驟的指定動作是否已練習過

    in_menu = True                               # 開場先進入難度選單
    menu_index = (
        config.DIFFICULTY_ORDER.index(difficulty)
        if difficulty in config.DIFFICULTY_ORDER
        else 0
    )

    show_hitbox = True                           # 按 F1 開關
    show_ground_line = config.SHOW_GROUND_LINE   # 按 F2 開關
    last_input = 0                               # 只在除錯輸出用
    running = True

    def start_match(diff_key, force_tutorial=False):
        nonlocal difficulty, state, countdown_frames, tutorial_seen, in_tutorial, tutorial_step, tutorial_action_done, in_menu
        difficulty = diff_key
        state = step.new_game(difficulty=difficulty, boss=boss_name)
        in_menu = False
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
        nonlocal state, in_tutorial, countdown_frames
        in_tutorial = False
        state = step.new_game(difficulty=difficulty, boss=boss_name)
        countdown_frames = config.COUNTDOWN_SECONDS * config.FPS

    def advance_tutorial():
        nonlocal tutorial_step, tutorial_action_done
        if tutorial_step + 1 < len(render.TUTORIAL_STEPS):
            tutorial_step += 1
            tutorial_action_done = False
        else:
            finish_tutorial()

    while running:
        # 1. 事件（視窗關閉、選單操作、教學 N 下一步/開始、F1/F2 除錯、H 教學、M/ESC 選單、R 重開）
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_F1:
                show_hitbox = not show_hitbox
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_F2:
                show_ground_line = not show_ground_line
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_F3:
                sfx.toggle_mute()
            elif in_menu:
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        running = False
                    elif event.key in (pygame.K_UP, pygame.K_w):
                        menu_index = (menu_index - 1) % len(config.DIFFICULTY_ORDER)
                        sfx.play_sfx("menu_move")
                    elif event.key in (pygame.K_DOWN, pygame.K_s):
                        menu_index = (menu_index + 1) % len(config.DIFFICULTY_ORDER)
                        sfx.play_sfx("menu_move")
                    elif event.key in (pygame.K_LEFT, pygame.K_a):
                        boss_name = cycle_boss(boss_name, -1)
                        sfx.play_sfx("menu_move")
                    elif event.key in (pygame.K_RIGHT, pygame.K_d):
                        boss_name = cycle_boss(boss_name, 1)
                        sfx.play_sfx("menu_move")
                    elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                        sfx.play_sfx("menu_confirm")
                        start_match(config.DIFFICULTY_ORDER[menu_index])
                elif event.type == pygame.MOUSEMOTION:
                    for i, (_, rect) in enumerate(render.get_menu_option_rects()):
                        if rect.collidepoint(event.pos):
                            menu_index = i
                            break
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and render.boss_arrow_hit(event.pos):
                    boss_name = cycle_boss(boss_name, render.boss_arrow_hit(event.pos))
                    sfx.play_sfx("menu_move")
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    for i, (key, rect) in enumerate(render.get_menu_option_rects()):
                        if rect.collidepoint(event.pos):
                            menu_index = i
                            sfx.play_sfx("menu_confirm")
                            start_match(key)
                            break
            else:
                if event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_ESCAPE, pygame.K_m, pygame.K_TAB):
                        if difficulty in config.DIFFICULTY_ORDER:
                            menu_index = config.DIFFICULTY_ORDER.index(difficulty)
                        in_tutorial = False
                        in_menu = True
                        sfx.play_bgm("menu")
                    elif event.key == pygame.K_h:
                        start_match(difficulty, force_tutorial=True)
                    elif in_tutorial and event.key == pygame.K_n:
                        advance_tutorial()
                    elif in_tutorial and event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                        finish_tutorial()
                    elif not in_tutorial and event.key == pygame.K_r:
                        start_match(difficulty)
                elif in_tutorial and event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if render.get_tutorial_next_rect().collidepoint(event.pos):
                        advance_tutorial()

        # 2. 非選單狀態才推進遊戲幀
        if not in_menu:
            if in_tutorial:
                player_input = keyboard.read_input(keyboard.KEY_MAP_P1)
                saved_timer = state.potion_timer
                saved_star_timer = state.star_timer
                # 教學期間 Boss 站在原地待機、不扣血，玩家衝能保持滿格方便自由練習招式
                prev_state = state
                state = step.step_game(state, (player_input, 0))
                p1, boss = state.fighters
                p1 = step.replace(p1, energy=config.CHARACTERS[p1.character]["max_energy"])
                boss = step.replace(boss, health=boss.max_health, dot_frames_left=0)
                state = step.replace(
                    state,
                    fighters=(p1, boss),
                    potion_timer=saved_timer,
                    star_timer=saved_star_timer,
                )
                sfx.emit_frame_events(prev_state, state)

                # 標記玩家是否已嘗試過該步驟的動作（不自動跳步，由玩家按 N 決定何時進入下一步／開始）
                if tutorial_step == 0 and (player_input & (config.INPUT_LEFT | config.INPUT_RIGHT)):
                    tutorial_action_done = True
                elif tutorial_step == 1 and (p1.action == "jump" or (player_input & config.INPUT_UP)):
                    tutorial_action_done = True
                elif tutorial_step == 2 and p1.action in ("attack1", "attack2"):
                    tutorial_action_done = True
                elif tutorial_step == 3 and p1.action == "attack3":
                    tutorial_action_done = True
            elif countdown_frames > 0:
                if countdown_frames % config.FPS == 0:
                    sfx.play_sfx("countdown")
                countdown_frames -= 1
                if countdown_frames == 0:
                    sfx.play_sfx("fight")
                saved_timer = state.potion_timer
                saved_star_timer = state.star_timer
                state = step.step_game(state, (0,) * len(state.fighters))
                state = step.replace(state, potion_timer=saved_timer, star_timer=saved_star_timer)
            else:
                player_input = keyboard.read_input(keyboard.KEY_MAP_P1)
                prev_state = state
                state = step.step_vs_ai(state, player_input)
                sfx.emit_frame_events(prev_state, state)

                if config.DEBUG_INPUT and player_input != last_input:
                    print(f"P1 {player_input:09b}")
                last_input = player_input

        # 3. 繪圖（只讀狀態，不改狀態）
        render.draw_background(canvas, background)
        if show_ground_line:
            pygame.draw.line(
                canvas,
                config.GROUND_COLOR,
                (0, config.GROUND_Y),
                (config.INTERNAL_WIDTH, config.GROUND_Y),
                2,
            )
        for potion in state.potions:
            render.draw_potion(canvas, potion)
        for star in state.stars:
            render.draw_star(canvas, star, state.frame)
        for i, fighter in enumerate(state.fighters):
            render.draw_fighter(canvas, get_sprites(fighter.character), fighter, state.frame)
            render.draw_shield(canvas, shield_frames, fighter)
        for proj in state.projectiles:
            render.draw_projectile(canvas, state.fighters, proj)
        if show_hitbox:
            for fighter in state.fighters:
                render.draw_hitbox(canvas, fighter)
                render.draw_attack_hitbox(canvas, fighter)
            for proj in state.projectiles:
                render.draw_projectile_hitbox(canvas, state.fighters, proj)
            for potion in state.potions:
                render.draw_potion_hitbox(canvas, potion)
            for star in state.stars:
                render.draw_star_hitbox(canvas, star)
        render.draw_hud(canvas, font, state, keyboard.SKILL_LABELS)
        render.draw_ko(canvas, font_big, font, state)
        if not in_menu and in_tutorial:
            render.draw_tutorial(canvas, font_menu_option, font, tutorial_step, tutorial_action_done)
        elif not in_menu and countdown_frames > 0:
            render.draw_countdown(canvas, font_countdown, countdown_frames)
        if in_menu:
            render.draw_difficulty_menu(
                canvas,
                font_menu_title,
                font_menu_option,
                font,
                menu_index,
                difficulty,
                boss_name,
            )

        window.blit(canvas, (0, 0))
        pygame.display.flip()

        # 4. 控制速度
        clock.tick(config.FPS)

    pygame.quit()


if __name__ == "__main__":
    main()