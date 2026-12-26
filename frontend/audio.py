"""音樂與音效管理。所有 pygame.mixer 操作都集中在這裡，沒有音訊裝置時自動靜音降級。"""
import os
import sys
import pygame
import config
from core.chars import char_of

BASE_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


BGM_FILES = {
    "menu": "bgm_menu.wav",
    "battle": "bgm_battle.wav",
}

SFX_FILES = {
    "sword_light": "sfx_sword_light.wav",
    "sword_heavy": "sfx_sword_heavy.wav",
    "bow_shoot": "sfx_bow_shoot.wav",
    "boss_melee": "sfx_boss_melee.wav",
    "boss_ranged": "sfx_boss_ranged.wav",
    "hit_light": "sfx_hit_light.wav",
    "hit_heavy": "sfx_hit_heavy.wav",
    "block": "sfx_block.wav",
    "death": "sfx_death.wav",
    "jump": "sfx_jump.wav",
    "potion": "sfx_potion.wav",
    "enrage": "sfx_enrage.wav",
    "countdown": "sfx_countdown.wav",
    "fight": "sfx_fight.wav",
    "menu_move": "sfx_menu_move.wav",
    "menu_confirm": "sfx_menu_confirm.wav",
}

# 各角色施放技能時對應的音效（近戰在起手瞬間播放，遠程在放出飛行道具時播放）
SKILL_CAST_SFX = {
    ("soldier", "attack1"): "sword_light",
    ("soldier", "skill1"): "sword_heavy",
    ("boss", "attack1"): "boss_melee",
    ("demon", "attack1"): "boss_melee",
    ("skeleton", "attack1"): "boss_melee",
}

PROJECTILE_RELEASE_SFX = {
    ("soldier", "skill2"): "bow_shoot",
    ("boss", "attack2"): "boss_ranged",
    ("demon", "attack2"): "boss_ranged",
    ("skeleton", "attack2"): "boss_ranged",
}


class AudioManager:
    def __init__(self):
        self.available = False
        self.muted = False
        self.bgm_volume = config.BGM_VOLUME
        self.sfx_volume = config.SFX_VOLUME
        self.current_bgm = None
        self.sfx: dict[str, pygame.mixer.Sound] = {}
        self._init_mixer()

    def _init_mixer(self):
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
            pygame.mixer.set_num_channels(16)
            self.available = True
        except pygame.error:
            self.available = False
            return

        for name, filename in SFX_FILES.items():
            path = os.path.join(BASE_DIR, config.AUDIO_SFX_DIR, filename)
            if os.path.exists(path):
                try:
                    sound = pygame.mixer.Sound(path)
                    sound.set_volume(config.SFX_VOLUME)
                    self.sfx[name] = sound
                except pygame.error:
                    pass

    def play_bgm(self, name):
        if not self.available or self.current_bgm == name:
            return
        filename = BGM_FILES.get(name)
        if not filename:
            return
        path = os.path.join(BASE_DIR, config.AUDIO_MUSIC_DIR, filename)
        if not os.path.exists(path):
            return
        try:
            pygame.mixer.music.load(path)
            pygame.mixer.music.set_volume(0.0 if self.muted else self.bgm_volume)
            pygame.mixer.music.play(-1)
            self.current_bgm = name
        except pygame.error:
            pass

    def play_sfx(self, name):
        if not self.available or self.muted:
            return
        sound = self.sfx.get(name)
        if sound is not None:
            sound.play()

    def set_bgm_volume(self, vol):
        self.bgm_volume = max(0.0, min(1.0, float(vol)))
        if self.available:
            pygame.mixer.music.set_volume(0.0 if self.muted else self.bgm_volume)

    def set_sfx_volume(self, vol):
        self.sfx_volume = max(0.0, min(1.0, float(vol)))
        if self.available:
            for sound in self.sfx.values():
                sound.set_volume(0.0 if self.muted else self.sfx_volume)

    def set_muted(self, muted):
        self.muted = bool(muted)
        if self.available:
            pygame.mixer.music.set_volume(0.0 if self.muted else self.bgm_volume)
            for sound in self.sfx.values():
                sound.set_volume(0.0 if self.muted else self.sfx_volume)
        return self.muted

    def toggle_mute(self):
        return self.set_muted(not self.muted)

    def emit_frame_events(self, prev_state, curr_state):
        """比對前一幀與這一幀的狀態變化，觸發招式、命中、防禦、死亡與道具音效。"""
        if not self.available or self.muted:
            return

        for prev_f, curr_f in zip(prev_state.fighters, curr_state.fighters):
            c = char_of(curr_f)

            # 1. 近戰施放招式 / 遠程放出飛行道具
            if curr_f.action != prev_f.action and curr_f.action in c["skills"]:
                sfx_name = SKILL_CAST_SFX.get((curr_f.character, curr_f.action))
                if sfx_name:
                    self.play_sfx(sfx_name)

            spec = c["skills"].get(curr_f.action)
            if spec and spec["type"] == "ranged":
                release = spec["release_frame"] * c["animations"][curr_f.action]["hold"]
                if curr_f.action_frame == release and (
                    curr_f.action != prev_f.action or curr_f.action_frame != prev_f.action_frame
                ):
                    sfx_name = PROJECTILE_RELEASE_SFX.get((curr_f.character, curr_f.action))
                    if sfx_name:
                        self.play_sfx(sfx_name)

            # 2. 跳躍
            if curr_f.action == "jump" and prev_f.action != "jump" and curr_f.vy < 0:
                self.play_sfx("jump")

            # 3. 防禦成立
            if curr_f.action == "block" and (prev_f.action != "block" or curr_f.action_frame == 0):
                self.play_sfx("block")

            # 4. 死亡 / KO
            if curr_f.action == "death" and prev_f.action != "death":
                self.play_sfx("death")
                continue

            # 5. 被打到（含無 super_armor 的 hurt，以及 Boss super_armor 出招中/無敵撞擊扣血）
            hurt_started = curr_f.action == "hurt" and prev_f.action != "hurt"
            hp_dropped = curr_f.health < prev_f.health
            dot_ticked = (
                prev_f.dot_frames_left > 0
                and curr_f.dot_frames_left == prev_f.dot_frames_left - 1
                and curr_f.dot_frames_left % config.FPS == 0
                and (prev_f.health - curr_f.health) == prev_f.dot_per_tick
            )
            if hurt_started or (hp_dropped and not dot_ticked):
                dmg = prev_f.health - curr_f.health
                self.play_sfx("hit_heavy" if dmg >= 12 else "hit_light")

        # 6. Boss 狂暴
        boss_idx = curr_state.ai_index
        prev_boss, curr_boss = prev_state.fighters[boss_idx], curr_state.fighters[boss_idx]

        if curr_boss.enraged and not prev_boss.enraged:
            self.play_sfx("enrage")
