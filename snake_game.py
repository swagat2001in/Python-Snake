"""Classic Snake game using Pygame."""

from __future__ import annotations

import array
import colorsys
import math
import os
import random
import sys
from pathlib import Path

import pygame

# --- Constants ---
CELL = 20
COLS = 40
ROWS = 30
WIDTH = COLS * CELL
HEIGHT = ROWS * CELL
SCREEN_W = WIDTH
SCREEN_H = HEIGHT
OFFSET_X = 0
OFFSET_Y = 0
HUD_H = 36
SWIPE_THRESHOLD = 36
RENDER_FPS = 60
STEP_HZ = 12
STEP_MS = 1000.0 / STEP_HZ
INITIAL_LENGTH = 4
TURN_QUEUE_MAX = 2
DEATH_FREEZE_MS = 450
SHAKE_START = 8.0
SHAKE_DECAY = 0.88
SHAKE_CAP = 14.0
PARTICLE_COUNT = 14
SHARD_COUNT = 28
STREAK_COUNT = 16
COMBO_WINDOW_MS = 2500
SAT_BOOST_MS = 600
RGB_SPLIT_MS = 90
SCREEN_FLASH_MS = 55
COMBO_BANNER_MS = 550
MAX_PARTICLES = 220
MAX_RINGS = 24
MAX_BLASTS = 16
MAX_POPUPS = 12
ASSETS_DIR = Path(__file__).resolve().parent / "assets"
MENU_BG_PATH = ASSETS_DIR / "menu_bg.png"
SFX_DIR = ASSETS_DIR / "sfx"
SAMPLE_RATE = 22050

MENU = "menu"
PLAYING = "playing"
PAUSED = "paused"
GAME_OVER = "game_over"

COLOR_BG = (24, 36, 28)
COLOR_GRID = (34, 52, 40)
COLOR_SNAKE = (62, 168, 78)
COLOR_SNAKE_DARK = (36, 110, 52)
COLOR_SNAKE_BELLY = (170, 220, 120)
COLOR_HEAD = (74, 190, 90)
COLOR_HEAD_GLOW = (40, 120, 70, 90)
COLOR_EYE_WHITE = (245, 245, 245)
COLOR_EYE_PUPIL = (20, 20, 20)
COLOR_TONGUE = (220, 60, 70)
COLOR_FOOD_STEM = (70, 140, 60)
COLOR_FOOD_LEAF = (90, 180, 70)
COLOR_TEXT = (230, 235, 230)
COLOR_HUD = (8, 12, 28, 180)
COLOR_HUD_EDGE = (0, 220, 255)

FRUIT_KINDS = ("apple", "orange", "banana", "grape", "cherry", "lemon", "blueberry")
FRUIT_COLORS = {
    "apple": ((210, 55, 55), (255, 180, 160)),
    "orange": ((235, 140, 40), (255, 210, 140)),
    "banana": ((240, 210, 60), (255, 245, 160)),
    "grape": ((130, 70, 180), (190, 140, 230)),
    "cherry": ((200, 30, 50), (255, 120, 140)),
    "lemon": ((240, 230, 70), (255, 255, 180)),
    "blueberry": ((50, 90, 200), (140, 170, 255)),
}
COLOR_MUTED = (170, 190, 170)
COLOR_OVERLAY = (0, 0, 0, 160)
COLOR_TITLE = (120, 220, 140)

UP = (0, -1)
DOWN = (0, 1)
LEFT = (-1, 0)
RIGHT = (1, 0)
OPPOSITE = {UP: DOWN, DOWN: UP, LEFT: RIGHT, RIGHT: LEFT}

KEY_TO_DIR = {
    pygame.K_UP: UP,
    pygame.K_w: UP,
    pygame.K_DOWN: DOWN,
    pygame.K_s: DOWN,
    pygame.K_LEFT: LEFT,
    pygame.K_a: LEFT,
    pygame.K_RIGHT: RIGHT,
    pygame.K_d: RIGHT,
}


def is_android() -> bool:
    return "ANDROID_ARGUMENT" in os.environ or sys.platform.startswith("android")


def configure_layout(screen_w: int, screen_h: int) -> None:
    """Fit the 40x30 grid into the screen, letterboxed under a HUD."""
    global CELL, WIDTH, HEIGHT, SCREEN_W, SCREEN_H, OFFSET_X, OFFSET_Y, HUD_H, SWIPE_THRESHOLD
    SCREEN_W, SCREEN_H = max(320, screen_w), max(240, screen_h)
    HUD_H = max(40, SCREEN_H // 14)
    usable_h = max(80, SCREEN_H - HUD_H)
    CELL = max(8, min(SCREEN_W // COLS, usable_h // ROWS))
    WIDTH = COLS * CELL
    HEIGHT = ROWS * CELL
    OFFSET_X = (SCREEN_W - WIDTH) // 2
    OFFSET_Y = HUD_H + (usable_h - HEIGHT) // 2
    SWIPE_THRESHOLD = max(28, CELL * 1.6)


def cell_center(gx: int, gy: int) -> tuple[float, float]:
    return gx * CELL + CELL / 2, gy * CELL + CELL / 2


def pick_fruit_kind(exclude: str | None = None) -> str:
    choices = [k for k in FRUIT_KINDS if k != exclude]
    return random.choice(choices)


def spawn_food(
    snake: list[tuple[int, int]],
    exclude_kind: str | None = None,
) -> tuple[tuple[int, int], str]:
    occupied = set(snake)
    free = [(x, y) for x in range(COLS) for y in range(ROWS) if (x, y) not in occupied]
    pos = snake[0] if not free else random.choice(free)
    return pos, pick_fruit_kind(exclude_kind)


def _tone_samples(freq: float, ms: int, volume: float = 0.35) -> array.array:
    n = int(SAMPLE_RATE * ms / 1000)
    samples = array.array("h")
    for i in range(n):
        env = 1.0 - i / max(1, n)
        val = int(volume * 32767 * math.sin(2 * math.pi * freq * i / SAMPLE_RATE) * env)
        samples.append(val)
    return samples


def _sound_from_tone(freq: float, ms: int, volume: float) -> pygame.mixer.Sound | None:
    try:
        return pygame.mixer.Sound(buffer=_tone_samples(freq, ms, volume).tobytes())
    except pygame.error:
        return None


def _fruit_colors(kind: str) -> tuple[tuple[int, int, int], tuple[int, int, int]]:
    return FRUIT_COLORS.get(kind, FRUIT_COLORS["apple"])


def _trim_fx(items: list, limit: int) -> None:
    extra = len(items) - limit
    if extra > 0:
        del items[:extra]


class Audio:
    """Load packaged WAV files when present; otherwise synthesize in memory (no disk writes)."""

    _GENERATED = {
        "eat": (880, 90, 0.4),
        "death": (140, 280, 0.45),
        "ui": (520, 70, 0.3),
        "pause": (330, 120, 0.3),
    }

    def __init__(self) -> None:
        self.sounds: dict[str, pygame.mixer.Sound] = {}
        self.ready = False
        try:
            pygame.mixer.init(frequency=SAMPLE_RATE, size=-16, channels=1, buffer=512)
        except pygame.error:
            return
        self.ready = True
        for name, spec in self._GENERATED.items():
            path = SFX_DIR / f"{name}.wav"
            if path.is_file():
                try:
                    self.sounds[name] = pygame.mixer.Sound(str(path))
                    continue
                except pygame.error:
                    pass
            generated = _sound_from_tone(*spec)
            if generated is not None:
                self.sounds[name] = generated

    def play(self, name: str, muted: bool, pitch: float = 1.0) -> None:
        if muted or not self.ready:
            return
        if name == "eat":
            freq = 780 * pitch
            try:
                snd = pygame.mixer.Sound(buffer=_tone_samples(freq, 80, 0.38).tobytes())
                snd.play()
                return
            except pygame.error:
                pass
        snd = self.sounds.get(name)
        if snd is not None:
            snd.play()


def reset_game() -> dict:
    mid_x, mid_y = COLS // 2, ROWS // 2
    snake = [(mid_x - i, mid_y) for i in range(INITIAL_LENGTH)]
    direction = RIGHT
    food_pos, fruit_kind = spawn_food(snake)
    return {
        "mode": PLAYING,
        "snake": snake,
        "prev_snake": list(snake),
        "direction": direction,
        "turn_queue": [],
        "food": food_pos,
        "fruit_kind": fruit_kind,
        "score": 0,
        "step_accum": 0.0,
        "particles": [],
        "popups": [],
        "shake": 0.0,
        "death_freeze_ms": 0.0,
        "fruit_flash_ms": 0.0,
        "dying": False,
        "swipe_start": None,
        "combo": 0,
        "combo_ms": 0.0,
        "sat_boost_ms": 0.0,
        "combo_banner_ms": 0.0,
        "rings": [],
        "blasts": [],
        "rgb_split_ms": 0.0,
        "rgb_split_cell": None,
        "screen_flash_ms": 0.0,
        "death_streaks": [],
        "trail_surf": None,
    }


def new_app_state(audio: Audio | None = None) -> dict:
    state = reset_game()
    state["mode"] = MENU
    state["high_score"] = 0
    state["muted"] = False
    state["audio"] = audio
    return state


def _preserve_and_reset(state: dict) -> None:
    high = state.get("high_score", 0)
    muted = state.get("muted", False)
    audio = state.get("audio")
    state.update(reset_game())
    state["high_score"] = high
    state["muted"] = muted
    state["audio"] = audio


def _play(state: dict, name: str, pitch: float = 1.0) -> None:
    audio = state.get("audio")
    if audio is not None:
        audio.play(name, state.get("muted", False), pitch)


def _enqueue_turn(state: dict, new_dir: tuple[int, int]) -> None:
    queue: list[tuple[int, int]] = state["turn_queue"]
    last = queue[-1] if queue else state["direction"]
    if new_dir == last or new_dir == OPPOSITE[last]:
        return
    if len(queue) < TURN_QUEUE_MAX:
        queue.append(new_dir)


def _pause_game(state: dict) -> None:
    if state["mode"] == PLAYING and not state.get("dying"):
        state["mode"] = PAUSED
        _play(state, "pause")


def apply_button(state: dict, action: str) -> bool:
    """Apply a UI action. Returns False to quit."""
    if action == "start":
        _play(state, "ui")
        _preserve_and_reset(state)
    elif action == "pause":
        _pause_game(state)
    elif action == "resume":
        state["mode"] = PLAYING
        _play(state, "ui")
    elif action == "menu":
        state["mode"] = MENU
    elif action == "restart":
        _play(state, "ui")
        _preserve_and_reset(state)
    elif action == "mute":
        state["muted"] = not state.get("muted", False)
    elif action == "quit":
        return False
    return True


def _button_row(labels: list[tuple[str, str]], y: int, width: int = 200, height: int = 44) -> dict[str, pygame.Rect]:
    gap = 12
    total = len(labels) * width + (len(labels) - 1) * gap
    x0 = (SCREEN_W - total) // 2
    rects: dict[str, pygame.Rect] = {}
    for i, (action, _label) in enumerate(labels):
        rects[action] = pygame.Rect(x0 + i * (width + gap), y, width, height)
    return rects


def ui_buttons(state: dict) -> list[tuple[str, str, pygame.Rect]]:
    """Visible tappable buttons for the current mode (action, label, rect)."""
    mode = state["mode"]
    mute = "Unmute" if state.get("muted") else "Mute"
    items: list[tuple[str, str, pygame.Rect]] = []
    if mode == MENU:
        specs = [("start", "Start"), ("mute", mute), ("quit", "Quit")]
        rects = _button_row(specs, SCREEN_H // 2 + 70, width=140, height=48)
        items = [(a, lab, rects[a]) for a, lab in specs]
    elif mode == PLAYING:
        items.append(("pause", "Pause", pygame.Rect(SCREEN_W - 108, 6, 96, HUD_H - 12)))
    elif mode == PAUSED:
        specs = [("resume", "Resume"), ("menu", "Menu"), ("mute", mute)]
        rects = _button_row(specs, SCREEN_H // 2 + 70, width=140, height=48)
        items = [(a, lab, rects[a]) for a, lab in specs]
    elif mode == GAME_OVER:
        specs = [("restart", "Restart"), ("menu", "Menu")]
        rects = _button_row(specs, SCREEN_H // 2 + 70, width=160, height=48)
        items = [(a, lab, rects[a]) for a, lab in specs]
    return items


def hit_button(state: dict, pos: tuple[int, int]) -> str | None:
    for action, _label, rect in ui_buttons(state):
        if rect.collidepoint(pos):
            return action
    return None


def _pointer_pos(event: pygame.event.Event) -> tuple[int, int] | None:
    if event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
        return event.pos
    if event.type in (pygame.FINGERDOWN, pygame.FINGERUP):
        return int(event.x * SCREEN_W), int(event.y * SCREEN_H)
    return None


def _swipe_direction(start: tuple[int, int], end: tuple[int, int]) -> tuple[int, int] | None:
    dx = end[0] - start[0]
    dy = end[1] - start[1]
    if max(abs(dx), abs(dy)) < SWIPE_THRESHOLD:
        return None
    if abs(dx) > abs(dy):
        return RIGHT if dx > 0 else LEFT
    return DOWN if dy > 0 else UP


def handle_input(state: dict, event: pygame.event.Event) -> bool:
    """Handle input for the current mode. Returns False to quit the app."""
    if event.type == pygame.QUIT:
        return False

    background = getattr(pygame, "APP_WILLENTERBACKGROUND", None)
    if background is not None and event.type == background:
        _pause_game(state)
        return True

    if event.type == pygame.VIDEORESIZE and not is_android():
        configure_layout(event.w, event.h)
        state["needs_resize"] = True
        return True

    if event.type == pygame.MOUSEBUTTONDOWN and getattr(event, "button", 1) != 1:
        return True
    if event.type in (pygame.MOUSEBUTTONDOWN, pygame.FINGERDOWN):
        pos = _pointer_pos(event)
        if pos is None:
            return True
        action = hit_button(state, pos)
        if action:
            return apply_button(state, action)
        if state["mode"] == PLAYING:
            state["swipe_start"] = pos
        return True

    if event.type in (pygame.MOUSEBUTTONUP, pygame.FINGERUP):
        pos = _pointer_pos(event)
        start = state.get("swipe_start")
        state["swipe_start"] = None
        if pos is not None and start is not None and state["mode"] == PLAYING:
            direction = _swipe_direction(start, pos)
            if direction is not None:
                _enqueue_turn(state, direction)
        return True

    if event.type != pygame.KEYDOWN:
        return True

    ac_back = getattr(pygame, "K_AC_BACK", None)
    if event.key == ac_back or (event.key in (pygame.K_ESCAPE,) and is_android()):
        if state["mode"] == PLAYING:
            _pause_game(state)
            return True
        if state["mode"] == PAUSED:
            state["mode"] = MENU
            return True
        return False

    if event.key == pygame.K_f:
        return apply_button(state, "mute")

    mode = state["mode"]

    if mode == MENU:
        if event.key in (pygame.K_RETURN, pygame.K_SPACE):
            return apply_button(state, "start")
        if event.key in (pygame.K_ESCAPE, pygame.K_q):
            return False
        return True

    if mode == PLAYING:
        if event.key in (pygame.K_p, pygame.K_ESCAPE):
            _pause_game(state)
            return True
        if event.key == pygame.K_q:
            return False
        new_dir = KEY_TO_DIR.get(event.key)
        if new_dir is not None:
            _enqueue_turn(state, new_dir)
        return True

    if mode == PAUSED:
        if event.key in (pygame.K_p, pygame.K_ESCAPE, pygame.K_SPACE):
            return apply_button(state, "resume")
        if event.key == pygame.K_m:
            return apply_button(state, "menu")
        if event.key == pygame.K_q:
            return False
        return True

    if mode == GAME_OVER:
        if event.key == pygame.K_r:
            return apply_button(state, "restart")
        if event.key == pygame.K_m:
            return apply_button(state, "menu")
        if event.key in (pygame.K_ESCAPE, pygame.K_q):
            return False
        return True

    return True


def _hsv(hue: float, sat: float, val: float) -> tuple[int, int, int]:
    r, g, b = colorsys.hsv_to_rgb(hue % 1.0, max(0.0, min(1.0, sat)), max(0.0, min(1.0, val)))
    return int(r * 255), int(g * 255), int(b * 255)


def _segment_hue_colors(
    index: int, now_ms: int, sat: float
) -> tuple[tuple[int, int, int], tuple[int, int, int], tuple[int, int, int]]:
    hue = (index * 0.08 + now_ms / 1600.0) % 1.0
    body = _hsv(hue, sat, 0.92)
    dark = _hsv(hue, min(1.0, sat + 0.15), 0.45)
    belly = _hsv(hue, max(0.2, sat - 0.25), 1.0)
    return body, dark, belly


def _ensure_trail(state: dict) -> pygame.Surface:
    surf = state.get("trail_surf")
    if surf is None or surf.get_size() != (WIDTH, HEIGHT):
        surf = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        state["trail_surf"] = surf
    return surf


def _spawn_eat_fx(state: dict, cell: tuple[int, int], kind: str) -> None:
    cx, cy = cell_center(*cell)
    body, highlight = _fruit_colors(kind)
    flash = (255, 250, 210)
    ember = (255, 160, 40)

    # Core fireball
    state.setdefault("blasts", []).append(
        {"x": cx, "y": cy, "life": 0.22, "max_life": 0.22, "color": flash}
    )
    state["blasts"].append(
        {"x": cx, "y": cy, "life": 0.38, "max_life": 0.38, "color": body}
    )

    # Shockwaves
    for delay_life, speed in ((0.42, 280), (0.32, 360), (0.22, 420)):
        state["rings"].append(
            {
                "x": cx,
                "y": cy,
                "r": 4.0,
                "life": delay_life,
                "max_life": delay_life,
                "speed": speed,
                "color": highlight if delay_life < 0.35 else body,
            }
        )

    # Sparks (light gravity)
    for _ in range(PARTICLE_COUNT):
        ang = random.uniform(0, math.tau)
        speed = random.uniform(80, 200)
        state["particles"].append(
            {
                "x": cx,
                "y": cy,
                "vx": math.cos(ang) * speed,
                "vy": math.sin(ang) * speed,
                "life": random.uniform(0.25, 0.45),
                "max_life": 0.45,
                "size": random.randint(3, 5),
                "kind": "spark",
                "grav": 60,
                "color": flash if random.random() < 0.35 else body,
            }
        )

    # Fast debris shards (no gravity — blast outward)
    for _ in range(SHARD_COUNT):
        ang = random.uniform(0, math.tau)
        speed = random.uniform(160, 420)
        state["particles"].append(
            {
                "x": cx,
                "y": cy,
                "vx": math.cos(ang) * speed,
                "vy": math.sin(ang) * speed,
                "life": random.uniform(0.28, 0.55),
                "max_life": 0.55,
                "size": random.randint(6, 12),
                "kind": "shard",
                "grav": 0,
                "color": random.choice((body, highlight, ember, flash)),
            }
        )

    # Radial streaks
    for i in range(STREAK_COUNT):
        ang = i * (math.tau / STREAK_COUNT) + random.uniform(-0.08, 0.08)
        state["particles"].append(
            {
                "x": cx,
                "y": cy,
                "vx": math.cos(ang) * 380,
                "vy": math.sin(ang) * 380,
                "life": random.uniform(0.12, 0.22),
                "max_life": 0.22,
                "size": 10,
                "kind": "streak",
                "grav": 0,
                "ang": ang,
                "color": flash,
            }
        )

    state["popups"].append({"x": cx, "y": cy, "life": 0.7, "text": "+1"})
    state["fruit_flash_ms"] = 120
    state["rgb_split_ms"] = RGB_SPLIT_MS
    state["rgb_split_cell"] = cell
    state["shake"] = min(SHAKE_CAP, max(state.get("shake", 0.0), 5.0))

    if state.get("combo_ms", 0) > 0:
        state["combo"] = state.get("combo", 0) + 1
    else:
        state["combo"] = 1
    state["combo_ms"] = COMBO_WINDOW_MS
    state["sat_boost_ms"] = SAT_BOOST_MS
    if state["combo"] >= 2:
        state["combo_banner_ms"] = COMBO_BANNER_MS
    if state["combo"] > 0 and state["combo"] % 5 == 0:
        state["screen_flash_ms"] = SCREEN_FLASH_MS
        state["shake"] = min(SHAKE_CAP, state["shake"] + 5)
    _trim_fx(state["particles"], MAX_PARTICLES)
    _trim_fx(state["rings"], MAX_RINGS)
    _trim_fx(state["blasts"], MAX_BLASTS)
    _trim_fx(state["popups"], MAX_POPUPS)


def _begin_death(state: dict) -> None:
    state["dying"] = True
    state["death_freeze_ms"] = DEATH_FREEZE_MS
    state["shake"] = SHAKE_START
    state["high_score"] = max(state.get("high_score", 0), state["score"])
    hx, hy = cell_center(*state["snake"][0])
    state["death_streaks"] = []
    for i in range(12):
        ang = i * (math.tau / 12) + random.uniform(-0.15, 0.15)
        state["death_streaks"].append(
            {"x": hx, "y": hy, "ang": ang, "life": 0.4, "max_life": 0.4}
        )
    _play(state, "death")


def step_snake(state: dict) -> None:
    if state["mode"] != PLAYING or state.get("dying"):
        return

    queue = state["turn_queue"]
    if queue:
        state["direction"] = queue.pop(0)

    state["prev_snake"] = list(state["snake"])
    dx, dy = state["direction"]
    head_x, head_y = state["snake"][0]
    new_head = ((head_x + dx) % COLS, (head_y + dy) % ROWS)

    if new_head in state["snake"]:
        _begin_death(state)
        return

    state["snake"].insert(0, new_head)
    if new_head == state["food"]:
        eaten_kind = state["fruit_kind"]
        eaten_cell = new_head
        state["score"] += 1
        state["high_score"] = max(state.get("high_score", 0), state["score"])
        state["food"], state["fruit_kind"] = spawn_food(
            state["snake"],
            exclude_kind=state["fruit_kind"],
        )
        _spawn_eat_fx(state, eaten_cell, eaten_kind)
        _play(state, "eat", pitch=random.uniform(0.92, 1.18))
    else:
        state["snake"].pop()


def update_fx(state: dict, dt_ms: float) -> None:
    dt = dt_ms / 1000.0
    state["shake"] *= SHAKE_DECAY
    if state["shake"] < 0.4:
        state["shake"] = 0.0
    for key in ("fruit_flash_ms", "rgb_split_ms", "screen_flash_ms", "combo_banner_ms", "sat_boost_ms", "combo_ms"):
        if state.get(key, 0) > 0:
            state[key] = max(0.0, state[key] - dt_ms)
    if state.get("combo_ms", 0) <= 0:
        state["combo"] = 0

    alive = []
    for p in state["particles"]:
        p["life"] -= dt
        if p["life"] <= 0:
            continue
        p["x"] += p["vx"] * dt
        p["y"] += p["vy"] * dt
        p["vy"] += p.get("grav", 180) * dt
        alive.append(p)
    state["particles"] = alive

    blasts = []
    for b in state.get("blasts", []):
        b["life"] -= dt
        if b["life"] > 0:
            blasts.append(b)
    state["blasts"] = blasts

    rings = []
    for ring in state.get("rings", []):
        ring["life"] -= dt
        if ring["life"] <= 0:
            continue
        ring["r"] += ring.get("speed", 220) * dt
        rings.append(ring)
    state["rings"] = rings

    streaks = []
    for s in state.get("death_streaks", []):
        s["life"] -= dt
        if s["life"] <= 0:
            continue
        streaks.append(s)
    state["death_streaks"] = streaks

    popups = []
    for pop in state["popups"]:
        pop["life"] -= dt
        if pop["life"] <= 0:
            continue
        pop["y"] -= 40 * dt
        popups.append(pop)
    state["popups"] = popups

    if state.get("dying") and state["mode"] == PLAYING:
        state["death_freeze_ms"] -= dt_ms
        if state["death_freeze_ms"] <= 0:
            state["dying"] = False
            state["mode"] = GAME_OVER


def update(state: dict, dt_ms: float) -> None:
    update_fx(state, dt_ms)
    if state["mode"] != PLAYING or state.get("dying"):
        return
    state["step_accum"] += dt_ms
    while state["step_accum"] >= STEP_MS:
        state["step_accum"] -= STEP_MS
        step_snake(state)
        if state.get("dying"):
            break


def _segments_adjacent(a: tuple[float, float], b: tuple[float, float]) -> bool:
    """True if two pixel centers belong to neighboring (non-wrapping) cells."""
    return abs(a[0] - b[0]) + abs(a[1] - b[1]) <= CELL * 1.5


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def interpolated_centers(prev: list[tuple[int, int]], curr: list[tuple[int, int]], alpha: float) -> list[tuple[float, float]]:
    t = max(0.0, min(1.0, alpha))
    centers: list[tuple[float, float]] = []
    n = len(curr)
    for i in range(n):
        bx, by = cell_center(*curr[i])
        if i >= len(prev):
            centers.append((bx, by))
            continue
        ax, ay = cell_center(*prev[i])
        if abs(ax - bx) + abs(ay - by) > CELL * 1.5:
            centers.append((bx, by))
        else:
            centers.append((_lerp(ax, bx, t), _lerp(ay, by, t)))
    return centers


def draw_food(screen: pygame.Surface, food: tuple[int, int], kind: str, pulse: float, flash: bool) -> None:
    cx, cy = cell_center(*food)
    scale = 1.0 + 0.12 * pulse
    r = max(3, int((CELL // 2 - 2) * scale))
    body, highlight = _fruit_colors(kind)
    if flash:
        body = (255, 255, 255)
        highlight = (255, 255, 230)

    if kind == "banana":
        for offset in (-3, 0, 3):
            rect = pygame.Rect(0, 0, r + 4, r - 1)
            rect.center = (cx + offset, cy + abs(offset) // 2)
            pygame.draw.ellipse(screen, body, rect)
        pygame.draw.circle(screen, (90, 70, 30), (int(cx - r + 1), int(cy - 1)), 2)
        return

    if kind == "grape":
        for ox, oy in ((-3, 2), (3, 2), (0, -2), (-2, -3), (2, -3)):
            pygame.draw.circle(screen, body, (int(cx + ox), int(cy + oy)), max(3, r // 2))
        pygame.draw.line(screen, COLOR_FOOD_STEM, (cx, cy - r + 2), (cx, cy - r - 3), 2)
        return

    if kind == "cherry":
        pygame.draw.circle(screen, body, (int(cx - 3), int(cy + 2)), r - 2)
        pygame.draw.circle(screen, body, (int(cx + 4), int(cy + 2)), r - 2)
        pygame.draw.circle(screen, highlight, (int(cx - 5), int(cy)), 2)
        pygame.draw.lines(
            screen,
            COLOR_FOOD_STEM,
            False,
            [(cx - 3, cy - 2), (cx, cy - r - 2), (cx + 4, cy - 2)],
            2,
        )
        return

    if kind == "lemon":
        rect = pygame.Rect(0, 0, r * 2 + 2, r * 2 - 2)
        rect.center = (cx, cy)
        pygame.draw.ellipse(screen, body, rect)
        pygame.draw.circle(screen, highlight, (int(cx - 3), int(cy - 2)), max(2, r // 4))
        return

    if kind == "blueberry":
        pygame.draw.circle(screen, body, (int(cx), int(cy)), r - 1)
        pygame.draw.circle(screen, highlight, (int(cx - 2), int(cy - 2)), max(2, r // 4))
        for ox in (-3, 0, 3):
            pygame.draw.circle(screen, (30, 50, 120), (int(cx + ox), int(cy - r + 3)), 2)
        return

    pygame.draw.circle(screen, body, (int(cx), int(cy + 1)), r)
    pygame.draw.circle(screen, highlight, (int(cx - r // 3), int(cy - r // 4)), max(2, r // 4))
    pygame.draw.line(screen, COLOR_FOOD_STEM, (cx, cy - r + 1), (cx, cy - r - 4), 2)
    leaf = [(cx + 1, cy - r - 2), (cx + 7, cy - r - 5), (cx + 3, cy - r + 1)]
    pygame.draw.polygon(screen, COLOR_FOOD_LEAF, leaf)


def draw_snake(
    screen: pygame.Surface,
    centers: list[tuple[float, float]],
    direction: tuple[int, int],
    now_ms: int = 0,
    sat: float = 0.55,
) -> None:
    """Draw a continuous 2D snake: rainbow ribbon, scales, head with eyes/tongue."""
    if not centers:
        return

    body_width = max(4, CELL - 4)
    radius = body_width // 2

    for i in range(len(centers) - 1):
        a, b = centers[i], centers[i + 1]
        if not _segments_adjacent(a, b):
            continue
        body, dark, _belly = _segment_hue_colors(i, now_ms, sat)
        pygame.draw.line(screen, dark, a, b, body_width + 2)
        pygame.draw.line(screen, body, a, b, body_width)

    for i, (cx, cy) in enumerate(reversed(centers[1:]), start=1):
        seg_i = len(centers) - i
        pos = (int(cx), int(cy))
        body, dark, belly = _segment_hue_colors(seg_i, now_ms, sat)
        pygame.draw.circle(screen, dark, pos, radius + 1)
        pygame.draw.circle(screen, body, pos, radius)
        pygame.draw.circle(screen, belly, pos, max(2, radius // 2))
        if seg_i % 2 == 0 and seg_i + 1 < len(centers) and _segments_adjacent(centers[seg_i], centers[seg_i - 1]):
            nx, ny = centers[seg_i - 1]
            ang = math.atan2(cy - ny, cx - nx)
            for side in (-1, 1):
                ox = int(math.cos(ang + side * 0.9) * (radius - 2))
                oy = int(math.sin(ang + side * 0.9) * (radius - 2))
                pygame.draw.circle(screen, dark, (int(cx) + ox, int(cy) + oy), 2)

    hx, hy = centers[0]
    dx, dy = direction
    head_r = radius + 2
    body, dark, _belly = _segment_hue_colors(0, now_ms, min(1.0, sat + 0.1))
    glow = pygame.Surface((head_r * 6, head_r * 6), pygame.SRCALPHA)
    gr, gg, gb = body
    pygame.draw.circle(glow, (gr, gg, gb, 90), (glow.get_width() // 2, glow.get_height() // 2), head_r + 8)
    screen.blit(glow, glow.get_rect(center=(int(hx), int(hy))))
    pygame.draw.circle(screen, dark, (int(hx), int(hy)), head_r + 1)
    pygame.draw.circle(screen, body, (int(hx), int(hy)), head_r)
    snout = pygame.Rect(0, 0, head_r * 2 + 4, head_r * 2 - 2)
    snout.center = (hx + dx * 3, hy + dy * 3)
    pygame.draw.ellipse(screen, body, snout)

    px, py = -dy, dx
    eye_dist = head_r * 0.45
    forward = 2
    for side in (-1, 1):
        ex = int(hx + dx * forward + side * px * eye_dist)
        ey = int(hy + dy * forward + side * py * eye_dist)
        pygame.draw.circle(screen, COLOR_EYE_WHITE, (ex, ey), max(3, CELL // 5))
        pygame.draw.circle(
            screen,
            COLOR_EYE_PUPIL,
            (ex + dx * 1, ey + dy * 1),
            max(1, CELL // 9),
        )

    tip_x = hx + dx * (head_r + 4)
    tip_y = hy + dy * (head_r + 4)
    mid_x = hx + dx * (head_r + 1)
    mid_y = hy + dy * (head_r + 1)
    pygame.draw.line(screen, COLOR_TONGUE, (mid_x, mid_y), (tip_x, tip_y), 2)
    fork = 3
    pygame.draw.line(
        screen,
        COLOR_TONGUE,
        (tip_x, tip_y),
        (tip_x + dx * 2 + px * fork, tip_y + dy * 2 + py * fork),
        2,
    )
    pygame.draw.line(
        screen,
        COLOR_TONGUE,
        (tip_x, tip_y),
        (tip_x + dx * 2 - px * fork, tip_y + dy * 2 - py * fork),
        2,
    )


def _blit_centered(screen: pygame.Surface, surf: pygame.Surface, y: int) -> None:
    screen.blit(surf, surf.get_rect(center=(SCREEN_W // 2, y)))


def draw_buttons(screen: pygame.Surface, font: pygame.font.Font, state: dict) -> None:
    for _action, label, rect in ui_buttons(state):
        pygame.draw.rect(screen, (8, 10, 30), rect, border_radius=8)
        pygame.draw.rect(screen, COLOR_HUD_EDGE, rect, 2, border_radius=8)
        text = font.render(label, True, COLOR_TEXT)
        screen.blit(text, text.get_rect(center=rect.center))


def draw_overlay_message(
    screen: pygame.Surface,
    title_font: pygame.font.Font,
    font: pygame.font.Font,
    title: str,
    lines: list[str],
) -> None:
    overlay = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
    overlay.fill(COLOR_OVERLAY)
    screen.blit(overlay, (0, 0))
    _blit_centered(screen, title_font.render(title, True, COLOR_TITLE), SCREEN_H // 2 - 50)
    for i, line in enumerate(lines):
        _blit_centered(screen, font.render(line, True, COLOR_TEXT), SCREEN_H // 2 - 8 + i * 26)


def load_menu_background() -> pygame.Surface:
    image = pygame.image.load(str(MENU_BG_PATH)).convert()
    return pygame.transform.smoothscale(image, (SCREEN_W, SCREEN_H))


def draw_menu(
    screen: pygame.Surface,
    title_font: pygame.font.Font,
    font: pygame.font.Font,
    menu_bg: pygame.Surface | None,
    muted: bool,
    state: dict,
) -> None:
    if menu_bg is not None:
        bg = pygame.transform.smoothscale(menu_bg, (SCREEN_W, SCREEN_H))
        screen.blit(bg, (0, 0))
        veil = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        veil.fill((0, 0, 20, 110))
        screen.blit(veil, (0, 0))
    else:
        screen.fill(COLOR_BG)
        for x in range(0, SCREEN_W, CELL * 2):
            pygame.draw.line(screen, COLOR_GRID, (x, 0), (x, SCREEN_H))
        for y in range(0, SCREEN_H, CELL * 2):
            pygame.draw.line(screen, COLOR_GRID, (0, y), (SCREEN_W, y))

    panel_h = 280
    panel = pygame.Surface((min(520, SCREEN_W - 40), panel_h), pygame.SRCALPHA)
    panel.fill((8, 10, 30, 170))
    pygame.draw.rect(panel, (0, 220, 255), panel.get_rect(), 2, border_radius=8)
    screen.blit(panel, panel.get_rect(center=(SCREEN_W // 2, SCREEN_H // 2 + 10)))

    _blit_centered(screen, title_font.render("SNAKE", True, COLOR_TITLE), SCREEN_H // 2 - 90)
    lines = [
        "Swipe to steer  ·  tap buttons",
        "Walls wrap · die on self only",
        "Keyboard still works on desktop",
    ]
    for i, line in enumerate(lines):
        _blit_centered(screen, font.render(line, True, COLOR_MUTED), SCREEN_H // 2 - 40 + i * 26)
    draw_buttons(screen, font, state)


def draw_particles(screen: pygame.Surface, particles: list[dict]) -> None:
    for p in particles:
        fade = max(0.0, min(1.0, p["life"] / p["max_life"]))
        kind = p.get("kind", "spark")
        if kind == "streak":
            length = 8 + 28 * (1.0 - fade)
            ang = p.get("ang", 0.0)
            x2 = p["x"] + math.cos(ang) * length
            y2 = p["y"] + math.sin(ang) * length
            pygame.draw.line(
                screen,
                p["color"],
                (p["x"], p["y"]),
                (x2, y2),
                max(1, int(4 * fade)),
            )
            continue
        if kind == "shard":
            speed = math.hypot(p["vx"], p["vy"]) or 1.0
            ux, uy = p["vx"] / speed, p["vy"] / speed
            length = p.get("size", 8) * (0.6 + 0.8 * fade)
            pygame.draw.line(
                screen,
                p["color"],
                (p["x"] - ux * length, p["y"] - uy * length),
                (p["x"] + ux * length, p["y"] + uy * length),
                max(2, int(4 * fade)),
            )
            continue
        r = max(1, int(p.get("size", 4) * fade))
        pygame.draw.circle(screen, p["color"], (int(p["x"]), int(p["y"])), r)


def draw_blasts(screen: pygame.Surface, blasts: list[dict]) -> None:
    for b in blasts:
        t = 1.0 - max(0.0, min(1.0, b["life"] / b["max_life"]))
        radius = max(4, int(CELL * (0.4 + 1.8 * t)))
        alpha = int(200 * (1.0 - t))
        blob = pygame.Surface((radius * 2 + 4, radius * 2 + 4), pygame.SRCALPHA)
        cr, cg, cb = b["color"]
        pygame.draw.circle(blob, (cr, cg, cb, alpha), (radius + 2, radius + 2), radius)
        inner = max(2, radius // 2)
        pygame.draw.circle(blob, (255, 255, 240, min(255, alpha + 40)), (radius + 2, radius + 2), inner)
        screen.blit(blob, (int(b["x"]) - radius - 2, int(b["y"]) - radius - 2))


def draw_rings(screen: pygame.Surface, rings: list[dict]) -> None:
    for ring in rings:
        fade = max(0.0, min(1.0, ring["life"] / ring["max_life"]))
        width = max(2, int(5 * fade))
        pygame.draw.circle(
            screen,
            ring["color"],
            (int(ring["x"]), int(ring["y"])),
            int(ring["r"]),
            width,
        )


def draw_death_streaks(screen: pygame.Surface, streaks: list[dict]) -> None:
    for s in streaks:
        fade = max(0.0, min(1.0, s["life"] / s["max_life"]))
        length = 18 + 40 * (1.0 - fade)
        x2 = s["x"] + math.cos(s["ang"]) * length
        y2 = s["y"] + math.sin(s["ang"]) * length
        color = (255, 255, int(180 * fade))
        pygame.draw.line(screen, color, (s["x"], s["y"]), (x2, y2), max(1, int(3 * fade)))


def draw_hud(screen: pygame.Surface, font: pygame.font.Font, title_font: pygame.font.Font, state: dict) -> None:
    bar = pygame.Surface((SCREEN_W, HUD_H), pygame.SRCALPHA)
    bar.fill(COLOR_HUD)
    pygame.draw.line(bar, COLOR_HUD_EDGE, (0, HUD_H - 1), (SCREEN_W, HUD_H - 1), 2)
    screen.blit(bar, (0, 0))
    mute = "MUTE" if state.get("muted") else ""
    combo = state.get("combo", 0)
    combo_txt = f"    x{combo}" if combo >= 2 else ""
    label = f"Score: {state['score']}    Best: {state.get('high_score', 0)}{combo_txt}    {mute}"
    screen.blit(font.render(label, True, COLOR_TEXT), (12, max(6, HUD_H // 2 - 10)))
    if state["mode"] == PLAYING:
        draw_buttons(screen, font, state)
    banner_ms = state.get("combo_banner_ms", 0)
    if combo >= 2 and banner_ms > 0:
        t = banner_ms / COMBO_BANNER_MS
        scale = 1.15 + 0.25 * math.sin((1.0 - t) * math.pi)
        text = title_font.render(f"x{combo}", True, COLOR_TITLE)
        w, h = text.get_size()
        scaled = pygame.transform.smoothscale(text, (max(8, int(w * scale)), max(8, int(h * scale))))
        scaled.set_alpha(int(255 * min(1.0, t * 2)))
        screen.blit(scaled, scaled.get_rect(center=(SCREEN_W // 2, HUD_H + 36)))


def draw_popups(screen: pygame.Surface, font: pygame.font.Font, popups: list[dict]) -> None:
    for pop in popups:
        fade = max(0.0, min(1.0, pop["life"] / 0.7))
        surf = font.render(pop["text"], True, COLOR_TITLE)
        surf.set_alpha(int(255 * fade))
        screen.blit(surf, surf.get_rect(center=(int(pop["x"]), int(pop["y"]))))


def draw_playfield(target: pygame.Surface, state: dict, now_ms: int) -> None:
    target.fill(COLOR_BG)
    for x in range(COLS + 1):
        pygame.draw.line(target, COLOR_GRID, (x * CELL, 0), (x * CELL, HEIGHT))
    for y in range(ROWS + 1):
        pygame.draw.line(target, COLOR_GRID, (0, y * CELL), (WIDTH, y * CELL))

    pulse = math.sin(now_ms / 220.0)
    flash = state.get("fruit_flash_ms", 0) > 0
    split = state.get("rgb_split_ms", 0) > 0 and state.get("rgb_split_cell")
    if split:
        cell = state["rgb_split_cell"]
        ox, oy = 3, 0
        # chromatic split of the fruit silhouette
        ghost = pygame.Surface((CELL * 3, CELL * 3), pygame.SRCALPHA)
        draw_food(ghost, (1, 1), state["fruit_kind"], pulse, False)
        red = ghost.copy()
        red.fill((255, 40, 40, 180), special_flags=pygame.BLEND_RGBA_MULT)
        cyan = ghost.copy()
        cyan.fill((40, 255, 255, 180), special_flags=pygame.BLEND_RGBA_MULT)
        px, py = cell_center(*cell)
        target.blit(red, (px - CELL * 1.5 - ox, py - CELL * 1.5))
        target.blit(cyan, (px - CELL * 1.5 + ox, py - CELL * 1.5 + oy))
    draw_food(target, state["food"], state["fruit_kind"], pulse, flash)

    sat = 0.5 + 0.45 * min(1.0, state.get("sat_boost_ms", 0) / SAT_BOOST_MS)
    alpha = 1.0 if state.get("dying") else state["step_accum"] / STEP_MS
    centers = interpolated_centers(state["prev_snake"], state["snake"], alpha)

    snake_layer = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    draw_snake(snake_layer, centers, state["direction"], now_ms, sat)

    trail = _ensure_trail(state)
    fade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    fade.fill((0, 0, 0, 72))
    trail.blit(fade, (0, 0), special_flags=pygame.BLEND_RGBA_SUB)
    trail.blit(snake_layer, (0, 0))
    target.blit(trail, (0, 0))
    target.blit(snake_layer, (0, 0))

    draw_blasts(target, state.get("blasts", []))
    draw_rings(target, state.get("rings", []))
    draw_particles(target, state["particles"])
    draw_death_streaks(target, state.get("death_streaks", []))

    if state.get("dying"):
        desat = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        desat.fill((20, 20, 30, 100))
        target.blit(desat, (0, 0))

    if state.get("screen_flash_ms", 0) > 0:
        flash_s = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        flash_s.fill((255, 255, 255, 80))
        target.blit(flash_s, (0, 0))


def draw(
    screen: pygame.Surface,
    playfield: pygame.Surface,
    font: pygame.font.Font,
    title_font: pygame.font.Font,
    state: dict,
    menu_bg: pygame.Surface | None = None,
) -> None:
    mode = state["mode"]
    now_ms = pygame.time.get_ticks()

    if mode == MENU:
        draw_menu(screen, title_font, font, menu_bg, state.get("muted", False), state)
        pygame.display.flip()
        return

    draw_playfield(playfield, state, now_ms)
    shake = state.get("shake", 0.0)
    ox = OFFSET_X + (int(random.uniform(-shake, shake)) if shake else 0)
    oy = OFFSET_Y + (int(random.uniform(-shake, shake)) if shake else 0)
    screen.fill(COLOR_BG)
    screen.blit(playfield, (ox, oy))
    for pop in state["popups"]:
        fade = max(0.0, min(1.0, pop["life"] / 0.7))
        surf = font.render(pop["text"], True, COLOR_TITLE)
        surf.set_alpha(int(255 * fade))
        screen.blit(surf, surf.get_rect(center=(int(pop["x"]) + ox, int(pop["y"]) + oy)))
    draw_hud(screen, font, title_font, state)

    if mode == PAUSED:
        draw_overlay_message(
            screen,
            title_font,
            font,
            "Paused",
            ["Swipe still works after resume", "Back / Esc — Menu"],
        )
        draw_buttons(screen, font, state)
    elif mode == GAME_OVER:
        draw_overlay_message(
            screen,
            title_font,
            font,
            "Game Over",
            [f"Score: {state['score']}    Best: {state.get('high_score', 0)}"],
        )
        draw_buttons(screen, font, state)

    pygame.display.flip()


def main() -> None:
    pygame.init()
    pygame.display.set_caption("Snake")
    if is_android():
        info = pygame.display.Info()
        screen = pygame.display.set_mode((info.current_w, info.current_h), pygame.FULLSCREEN)
    else:
        screen = pygame.display.set_mode((800, 600), pygame.RESIZABLE)
    configure_layout(*screen.get_size())
    audio = Audio()
    playfield = pygame.Surface((WIDTH, HEIGHT))
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("consolas", 22)
    title_font = pygame.font.SysFont("consolas", 48, bold=True)
    menu_bg = pygame.image.load(str(MENU_BG_PATH)).convert() if MENU_BG_PATH.is_file() else None

    state = new_app_state(audio)
    running = True

    while running:
        dt_ms = clock.tick(RENDER_FPS)
        for event in pygame.event.get():
            if not handle_input(state, event):
                running = False
                break

        if state.pop("needs_resize", False):
            screen = pygame.display.set_mode((SCREEN_W, SCREEN_H), pygame.RESIZABLE)
            playfield = pygame.Surface((WIDTH, HEIGHT))

        update(state, dt_ms)
        draw(screen, playfield, font, title_font, state, menu_bg)

    pygame.quit()
    sys.exit(0)


if __name__ == "__main__":
    main()
