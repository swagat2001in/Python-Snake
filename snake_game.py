"""Classic Snake game using Pygame."""

from __future__ import annotations

import array
import math
import random
import sys
import wave
from pathlib import Path

import pygame

# --- Constants ---
CELL = 20
COLS = 40
ROWS = 30
WIDTH = COLS * CELL
HEIGHT = ROWS * CELL
RENDER_FPS = 60
STEP_HZ = 12
STEP_MS = 1000.0 / STEP_HZ
INITIAL_LENGTH = 4
TURN_QUEUE_MAX = 2
DEATH_FREEZE_MS = 300
SHAKE_START = 8.0
SHAKE_DECAY = 0.88
PARTICLE_COUNT = 10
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


def _write_wav(path: Path, samples: array.array) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "w") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE)
        wav.writeframes(samples.tobytes())


def ensure_default_sfx() -> None:
    """Write tiny procedural SFX if the files are missing."""
    specs = {
        "eat.wav": (880, 90, 0.4),
        "death.wav": (140, 280, 0.45),
        "ui.wav": (520, 70, 0.3),
        "pause.wav": (330, 120, 0.3),
    }
    for name, (freq, ms, vol) in specs.items():
        path = SFX_DIR / name
        if not path.is_file():
            _write_wav(path, _tone_samples(freq, ms, vol))


class Audio:
    def __init__(self) -> None:
        self.sounds: dict[str, pygame.mixer.Sound] = {}
        self.ready = False
        try:
            pygame.mixer.init(frequency=SAMPLE_RATE, size=-16, channels=1, buffer=512)
        except pygame.error:
            return
        self.ready = True
        for name in ("eat", "death", "ui", "pause"):
            path = SFX_DIR / f"{name}.wav"
            if not path.is_file():
                continue
            try:
                self.sounds[name] = pygame.mixer.Sound(str(path))
            except pygame.error:
                continue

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


def handle_input(state: dict, event: pygame.event.Event) -> bool:
    """Handle input for the current mode. Returns False to quit the app."""
    if event.type == pygame.QUIT:
        return False
    if event.type != pygame.KEYDOWN:
        return True

    if event.key == pygame.K_f:
        state["muted"] = not state.get("muted", False)
        return True

    mode = state["mode"]

    if mode == MENU:
        if event.key in (pygame.K_RETURN, pygame.K_SPACE):
            _play(state, "ui")
            _preserve_and_reset(state)
        elif event.key in (pygame.K_ESCAPE, pygame.K_q):
            return False
        return True

    if mode == PLAYING:
        if event.key in (pygame.K_p, pygame.K_ESCAPE):
            state["mode"] = PAUSED
            _play(state, "pause")
            return True
        if event.key == pygame.K_q:
            return False
        new_dir = KEY_TO_DIR.get(event.key)
        if new_dir is not None:
            _enqueue_turn(state, new_dir)
        return True

    if mode == PAUSED:
        if event.key in (pygame.K_p, pygame.K_ESCAPE, pygame.K_SPACE):
            state["mode"] = PLAYING
            _play(state, "ui")
        elif event.key == pygame.K_m:
            state["mode"] = MENU
        elif event.key == pygame.K_q:
            return False
        return True

    if mode == GAME_OVER:
        if event.key == pygame.K_r:
            _play(state, "ui")
            _preserve_and_reset(state)
        elif event.key == pygame.K_m:
            state["mode"] = MENU
        elif event.key in (pygame.K_ESCAPE, pygame.K_q):
            return False
        return True

    return True


def _spawn_eat_fx(state: dict, cell: tuple[int, int], kind: str) -> None:
    cx, cy = cell_center(*cell)
    body, highlight = FRUIT_COLORS[kind]
    for _ in range(PARTICLE_COUNT):
        ang = random.uniform(0, math.tau)
        speed = random.uniform(40, 140)
        state["particles"].append(
            {
                "x": cx,
                "y": cy,
                "vx": math.cos(ang) * speed,
                "vy": math.sin(ang) * speed,
                "life": random.uniform(0.28, 0.5),
                "max_life": 0.5,
                "color": body if random.random() < 0.7 else highlight,
            }
        )
    state["popups"].append({"x": cx, "y": cy, "life": 0.7, "text": "+1"})
    state["fruit_flash_ms"] = 80


def _begin_death(state: dict) -> None:
    state["dying"] = True
    state["death_freeze_ms"] = DEATH_FREEZE_MS
    state["shake"] = SHAKE_START
    state["high_score"] = max(state.get("high_score", 0), state["score"])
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
    if state["fruit_flash_ms"] > 0:
        state["fruit_flash_ms"] = max(0.0, state["fruit_flash_ms"] - dt_ms)

    alive = []
    for p in state["particles"]:
        p["life"] -= dt
        if p["life"] <= 0:
            continue
        p["x"] += p["vx"] * dt
        p["y"] += p["vy"] * dt
        p["vy"] += 180 * dt
        alive.append(p)
    state["particles"] = alive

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
    body, highlight = FRUIT_COLORS[kind]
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
) -> None:
    """Draw a continuous 2D snake: thick body ribbon, scales, head with eyes/tongue."""
    if not centers:
        return

    body_width = CELL - 4
    radius = body_width // 2

    for i in range(len(centers) - 1):
        a, b = centers[i], centers[i + 1]
        if not _segments_adjacent(a, b):
            continue
        pygame.draw.line(screen, COLOR_SNAKE_DARK, a, b, body_width + 2)
        pygame.draw.line(screen, COLOR_SNAKE, a, b, body_width)

    for i, (cx, cy) in enumerate(reversed(centers[1:]), start=1):
        seg_i = len(centers) - i
        pos = (int(cx), int(cy))
        pygame.draw.circle(screen, COLOR_SNAKE_DARK, pos, radius + 1)
        pygame.draw.circle(screen, COLOR_SNAKE, pos, radius)
        pygame.draw.circle(screen, COLOR_SNAKE_BELLY, pos, max(2, radius // 2))
        if seg_i % 2 == 0 and seg_i + 1 < len(centers) and _segments_adjacent(centers[seg_i], centers[seg_i - 1]):
            nx, ny = centers[seg_i - 1]
            ang = math.atan2(cy - ny, cx - nx)
            for side in (-1, 1):
                ox = int(math.cos(ang + side * 0.9) * (radius - 2))
                oy = int(math.sin(ang + side * 0.9) * (radius - 2))
                pygame.draw.circle(screen, COLOR_SNAKE_DARK, (int(cx) + ox, int(cy) + oy), 2)

    hx, hy = centers[0]
    dx, dy = direction
    head_r = radius + 2
    glow = pygame.Surface((head_r * 6, head_r * 6), pygame.SRCALPHA)
    pygame.draw.circle(glow, COLOR_HEAD_GLOW, (glow.get_width() // 2, glow.get_height() // 2), head_r + 8)
    screen.blit(glow, glow.get_rect(center=(int(hx), int(hy))))
    pygame.draw.circle(screen, COLOR_SNAKE_DARK, (int(hx), int(hy)), head_r + 1)
    pygame.draw.circle(screen, COLOR_HEAD, (int(hx), int(hy)), head_r)
    snout = pygame.Rect(0, 0, head_r * 2 + 4, head_r * 2 - 2)
    snout.center = (hx + dx * 3, hy + dy * 3)
    pygame.draw.ellipse(screen, COLOR_HEAD, snout)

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
    screen.blit(surf, surf.get_rect(center=(WIDTH // 2, y)))


def draw_overlay_message(
    screen: pygame.Surface,
    title_font: pygame.font.Font,
    font: pygame.font.Font,
    title: str,
    lines: list[str],
) -> None:
    overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    overlay.fill(COLOR_OVERLAY)
    screen.blit(overlay, (0, 0))
    _blit_centered(screen, title_font.render(title, True, COLOR_TITLE), HEIGHT // 2 - 40)
    for i, line in enumerate(lines):
        _blit_centered(screen, font.render(line, True, COLOR_TEXT), HEIGHT // 2 + 10 + i * 28)


def load_menu_background() -> pygame.Surface:
    image = pygame.image.load(str(MENU_BG_PATH)).convert()
    return pygame.transform.smoothscale(image, (WIDTH, HEIGHT))


def draw_menu(
    screen: pygame.Surface,
    title_font: pygame.font.Font,
    font: pygame.font.Font,
    menu_bg: pygame.Surface | None,
    muted: bool,
) -> None:
    if menu_bg is not None:
        screen.blit(menu_bg, (0, 0))
        veil = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        veil.fill((0, 0, 20, 110))
        screen.blit(veil, (0, 0))
    else:
        screen.fill(COLOR_BG)
        for x in range(0, WIDTH, CELL * 2):
            pygame.draw.line(screen, COLOR_GRID, (x, 0), (x, HEIGHT))
        for y in range(0, HEIGHT, CELL * 2):
            pygame.draw.line(screen, COLOR_GRID, (0, y), (WIDTH, y))

    panel = pygame.Surface((440, 250), pygame.SRCALPHA)
    panel.fill((8, 10, 30, 170))
    pygame.draw.rect(panel, (0, 220, 255), panel.get_rect(), 2, border_radius=8)
    screen.blit(panel, panel.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 20)))

    _blit_centered(screen, title_font.render("SNAKE", True, COLOR_TITLE), HEIGHT // 2 - 80)
    mute_label = "on" if muted else "off"
    lines = [
        "Enter / Space  —  Start",
        "P / Esc        —  Pause",
        f"F              —  Mute ({mute_label})",
        "Walls wrap · die on self only",
        "Q / Esc (menu) —  Quit",
    ]
    for i, line in enumerate(lines):
        color = COLOR_TEXT if i == 0 else COLOR_MUTED
        _blit_centered(screen, font.render(line, True, color), HEIGHT // 2 - 20 + i * 28)


def draw_particles(screen: pygame.Surface, particles: list[dict]) -> None:
    for p in particles:
        fade = max(0.0, min(1.0, p["life"] / p["max_life"]))
        r = max(1, int(4 * fade))
        pygame.draw.circle(screen, p["color"], (int(p["x"]), int(p["y"])), r)


def draw_popups(screen: pygame.Surface, font: pygame.font.Font, popups: list[dict]) -> None:
    for pop in popups:
        fade = max(0.0, min(1.0, pop["life"] / 0.7))
        surf = font.render(pop["text"], True, COLOR_TITLE)
        surf.set_alpha(int(255 * fade))
        screen.blit(surf, surf.get_rect(center=(int(pop["x"]), int(pop["y"]))))


def draw_hud(screen: pygame.Surface, font: pygame.font.Font, state: dict) -> None:
    bar = pygame.Surface((WIDTH, 36), pygame.SRCALPHA)
    bar.fill(COLOR_HUD)
    pygame.draw.line(bar, COLOR_HUD_EDGE, (0, 35), (WIDTH, 35), 2)
    screen.blit(bar, (0, 0))
    mute = "MUTE" if state.get("muted") else ""
    label = f"Score: {state['score']}    Best: {state.get('high_score', 0)}    {mute}"
    screen.blit(font.render(label, True, COLOR_TEXT), (12, 7))


def draw_playfield(target: pygame.Surface, state: dict, now_ms: int) -> None:
    target.fill(COLOR_BG)
    for x in range(COLS + 1):
        pygame.draw.line(target, COLOR_GRID, (x * CELL, 0), (x * CELL, HEIGHT))
    for y in range(ROWS + 1):
        pygame.draw.line(target, COLOR_GRID, (0, y * CELL), (WIDTH, y * CELL))

    pulse = math.sin(now_ms / 220.0)
    flash = state.get("fruit_flash_ms", 0) > 0
    draw_food(target, state["food"], state["fruit_kind"], pulse, flash)

    alpha = 1.0 if state.get("dying") else state["step_accum"] / STEP_MS
    centers = interpolated_centers(state["prev_snake"], state["snake"], alpha)
    draw_snake(target, centers, state["direction"])
    draw_particles(target, state["particles"])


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
        draw_menu(screen, title_font, font, menu_bg, state.get("muted", False))
        pygame.display.flip()
        return

    draw_playfield(playfield, state, now_ms)
    shake = state.get("shake", 0.0)
    ox = int(random.uniform(-shake, shake)) if shake else 0
    oy = int(random.uniform(-shake, shake)) if shake else 0
    screen.fill(COLOR_BG)
    screen.blit(playfield, (ox, oy))
    draw_popups(screen, font, state["popups"])
    draw_hud(screen, font, state)

    if mode == PAUSED:
        draw_overlay_message(
            screen,
            title_font,
            font,
            "Paused",
            ["P / Esc / Space — Resume", "M — Menu", "F — Mute", "Q — Quit"],
        )
    elif mode == GAME_OVER:
        draw_overlay_message(
            screen,
            title_font,
            font,
            "Game Over",
            [
                f"Score: {state['score']}    Best: {state.get('high_score', 0)}",
                "R — Restart",
                "M — Menu",
            ],
        )

    pygame.display.flip()


def main() -> None:
    pygame.init()
    ensure_default_sfx()
    audio = Audio()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    playfield = pygame.Surface((WIDTH, HEIGHT))
    pygame.display.set_caption("Snake")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("consolas", 22)
    title_font = pygame.font.SysFont("consolas", 48, bold=True)
    menu_bg = load_menu_background() if MENU_BG_PATH.is_file() else None

    state = new_app_state(audio)
    running = True

    while running:
        dt_ms = clock.tick(RENDER_FPS)
        for event in pygame.event.get():
            if not handle_input(state, event):
                running = False
                break

        update(state, dt_ms)
        draw(screen, playfield, font, title_font, state, menu_bg)

    pygame.quit()
    sys.exit(0)


if __name__ == "__main__":
    main()
