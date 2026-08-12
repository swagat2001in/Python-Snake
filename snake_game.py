"""Classic Snake game using Pygame."""

from __future__ import annotations

import math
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
FPS = 12
INITIAL_LENGTH = 4
ASSETS_DIR = Path(__file__).resolve().parent / "assets"
MENU_BG_PATH = ASSETS_DIR / "menu_bg.png"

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
COLOR_EYE_WHITE = (245, 245, 245)
COLOR_EYE_PUPIL = (20, 20, 20)
COLOR_TONGUE = (220, 60, 70)
COLOR_FOOD_STEM = (70, 140, 60)
COLOR_FOOD_LEAF = (90, 180, 70)
COLOR_TEXT = (230, 235, 230)

# Distinct fruit kinds — next spawn always differs from the one just eaten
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


def cell_center(gx: int, gy: int) -> tuple[int, int]:
    return gx * CELL + CELL // 2, gy * CELL + CELL // 2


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


def reset_game() -> dict:
    mid_x, mid_y = COLS // 2, ROWS // 2
    snake = [(mid_x - i, mid_y) for i in range(INITIAL_LENGTH)]
    direction = RIGHT
    food_pos, fruit_kind = spawn_food(snake)
    return {
        "mode": PLAYING,
        "snake": snake,
        "direction": direction,
        "pending_direction": direction,
        "food": food_pos,
        "fruit_kind": fruit_kind,
        "score": 0,
    }


def new_app_state() -> dict:
    state = reset_game()
    state["mode"] = MENU
    return state


def handle_input(state: dict, event: pygame.event.Event) -> bool:
    """Handle input for the current mode. Returns False to quit the app."""
    if event.type == pygame.QUIT:
        return False
    if event.type != pygame.KEYDOWN:
        return True

    mode = state["mode"]

    if mode == MENU:
        if event.key in (pygame.K_RETURN, pygame.K_SPACE):
            state.update(reset_game())
        elif event.key in (pygame.K_ESCAPE, pygame.K_q):
            return False
        return True

    if mode == PLAYING:
        if event.key in (pygame.K_p, pygame.K_ESCAPE):
            state["mode"] = PAUSED
            return True
        if event.key == pygame.K_q:
            return False
        new_dir = KEY_TO_DIR.get(event.key)
        if new_dir is not None and new_dir != OPPOSITE[state["pending_direction"]]:
            state["pending_direction"] = new_dir
        return True

    if mode == PAUSED:
        if event.key in (pygame.K_p, pygame.K_ESCAPE, pygame.K_SPACE):
            state["mode"] = PLAYING
        elif event.key == pygame.K_m:
            state["mode"] = MENU
        elif event.key == pygame.K_q:
            return False
        return True

    if mode == GAME_OVER:
        if event.key == pygame.K_r:
            state.update(reset_game())
        elif event.key == pygame.K_m:
            state["mode"] = MENU
        elif event.key in (pygame.K_ESCAPE, pygame.K_q):
            return False
        return True

    return True


def update(state: dict) -> None:
    if state["mode"] != PLAYING:
        return

    state["direction"] = state["pending_direction"]
    dx, dy = state["direction"]
    head_x, head_y = state["snake"][0]
    # Wrap through opposite wall instead of dying
    new_head = ((head_x + dx) % COLS, (head_y + dy) % ROWS)

    if new_head in state["snake"]:
        state["mode"] = GAME_OVER
        return

    state["snake"].insert(0, new_head)
    if new_head == state["food"]:
        state["score"] += 1
        state["food"], state["fruit_kind"] = spawn_food(
            state["snake"],
            exclude_kind=state["fruit_kind"],
        )
    else:
        state["snake"].pop()


def _segments_adjacent(a: tuple[int, int], b: tuple[int, int]) -> bool:
    """True if two cell centers belong to neighboring (non-wrapping) cells."""
    return abs(a[0] - b[0]) + abs(a[1] - b[1]) <= CELL


def draw_food(screen: pygame.Surface, food: tuple[int, int], kind: str) -> None:
    cx, cy = cell_center(*food)
    r = CELL // 2 - 2
    body, highlight = FRUIT_COLORS[kind]

    if kind == "banana":
        # Curved banana from a few overlapping ellipses
        for i, offset in enumerate((-3, 0, 3)):
            rect = pygame.Rect(0, 0, r + 4, r - 1)
            rect.center = (cx + offset, cy + abs(offset) // 2)
            pygame.draw.ellipse(screen, body, rect)
        pygame.draw.circle(screen, (90, 70, 30), (cx - r + 1, cy - 1), 2)
        return

    if kind == "grape":
        for ox, oy in ((-3, 2), (3, 2), (0, -2), (-2, -3), (2, -3)):
            pygame.draw.circle(screen, body, (cx + ox, cy + oy), max(3, r // 2))
        pygame.draw.line(screen, COLOR_FOOD_STEM, (cx, cy - r + 2), (cx, cy - r - 3), 2)
        return

    if kind == "cherry":
        pygame.draw.circle(screen, body, (cx - 3, cy + 2), r - 2)
        pygame.draw.circle(screen, body, (cx + 4, cy + 2), r - 2)
        pygame.draw.circle(screen, highlight, (cx - 5, cy), 2)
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
        pygame.draw.circle(screen, highlight, (cx - 3, cy - 2), max(2, r // 4))
        return

    if kind == "blueberry":
        pygame.draw.circle(screen, body, (cx, cy), r - 1)
        pygame.draw.circle(screen, highlight, (cx - 2, cy - 2), max(2, r // 4))
        # Crown
        for ox in (-3, 0, 3):
            pygame.draw.circle(screen, (30, 50, 120), (cx + ox, cy - r + 3), 2)
        return

    # apple / orange (round fruit with stem + leaf)
    pygame.draw.circle(screen, body, (cx, cy + 1), r)
    pygame.draw.circle(screen, highlight, (cx - r // 3, cy - r // 4), max(2, r // 4))
    pygame.draw.line(screen, COLOR_FOOD_STEM, (cx, cy - r + 1), (cx, cy - r - 4), 2)
    leaf = [(cx + 1, cy - r - 2), (cx + 7, cy - r - 5), (cx + 3, cy - r + 1)]
    pygame.draw.polygon(screen, COLOR_FOOD_LEAF, leaf)


def draw_snake(screen: pygame.Surface, snake: list[tuple[int, int]], direction: tuple[int, int]) -> None:
    """Draw a continuous 2D snake: thick body ribbon, scales, head with eyes/tongue."""
    if not snake:
        return

    centers = [cell_center(x, y) for x, y in snake]
    body_width = CELL - 4
    radius = body_width // 2

    # Body connectors — skip pairs that wrap across the board edge
    for i in range(len(centers) - 1):
        a, b = centers[i], centers[i + 1]
        if not _segments_adjacent(a, b):
            continue
        pygame.draw.line(screen, COLOR_SNAKE_DARK, a, b, body_width + 2)
        pygame.draw.line(screen, COLOR_SNAKE, a, b, body_width)

    # Overlapping discs + belly stripe for a scaled look
    for i, (cx, cy) in enumerate(reversed(centers[1:]), start=1):
        seg_i = len(centers) - i
        pygame.draw.circle(screen, COLOR_SNAKE_DARK, (cx, cy), radius + 1)
        pygame.draw.circle(screen, COLOR_SNAKE, (cx, cy), radius)
        pygame.draw.circle(screen, COLOR_SNAKE_BELLY, (cx, cy), max(2, radius // 2))
        if seg_i % 2 == 0 and seg_i + 1 < len(centers) and _segments_adjacent(centers[seg_i], centers[seg_i - 1]):
            nx, ny = centers[seg_i - 1]
            ang = math.atan2(cy - ny, cx - nx)
            for side in (-1, 1):
                ox = int(math.cos(ang + side * 0.9) * (radius - 2))
                oy = int(math.sin(ang + side * 0.9) * (radius - 2))
                pygame.draw.circle(screen, COLOR_SNAKE_DARK, (cx + ox, cy + oy), 2)

    # Head
    hx, hy = centers[0]
    dx, dy = direction
    head_r = radius + 2
    pygame.draw.circle(screen, COLOR_SNAKE_DARK, (hx, hy), head_r + 1)
    pygame.draw.circle(screen, COLOR_HEAD, (hx, hy), head_r)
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
) -> None:
    if menu_bg is not None:
        screen.blit(menu_bg, (0, 0))
        # Soft dark veil so neon art stays visible while text stays readable
        veil = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        veil.fill((0, 0, 20, 110))
        screen.blit(veil, (0, 0))
    else:
        screen.fill(COLOR_BG)
        for x in range(0, WIDTH, CELL * 2):
            pygame.draw.line(screen, COLOR_GRID, (x, 0), (x, HEIGHT))
        for y in range(0, HEIGHT, CELL * 2):
            pygame.draw.line(screen, COLOR_GRID, (0, y), (WIDTH, y))

    panel = pygame.Surface((420, 220), pygame.SRCALPHA)
    panel.fill((8, 10, 30, 170))
    pygame.draw.rect(panel, (0, 220, 255), panel.get_rect(), 2, border_radius=8)
    screen.blit(panel, panel.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 10)))

    _blit_centered(screen, title_font.render("SNAKE", True, COLOR_TITLE), HEIGHT // 2 - 70)
    lines = [
        "Enter / Space  —  Start",
        "P / Esc        —  Pause",
        "Walls wrap · die on self only",
        "Q / Esc (menu) —  Quit",
    ]
    for i, line in enumerate(lines):
        color = COLOR_TEXT if i == 0 else COLOR_MUTED
        _blit_centered(screen, font.render(line, True, color), HEIGHT // 2 - 10 + i * 30)


def draw_playfield(screen: pygame.Surface, state: dict) -> None:
    screen.fill(COLOR_BG)
    for x in range(COLS + 1):
        pygame.draw.line(screen, COLOR_GRID, (x * CELL, 0), (x * CELL, HEIGHT))
    for y in range(ROWS + 1):
        pygame.draw.line(screen, COLOR_GRID, (0, y * CELL), (WIDTH, y * CELL))
    draw_food(screen, state["food"], state["fruit_kind"])
    draw_snake(screen, state["snake"], state["direction"])


def draw(
    screen: pygame.Surface,
    font: pygame.font.Font,
    title_font: pygame.font.Font,
    state: dict,
    menu_bg: pygame.Surface | None = None,
) -> None:
    mode = state["mode"]

    if mode == MENU:
        draw_menu(screen, title_font, font, menu_bg)
        pygame.display.flip()
        return

    draw_playfield(screen, state)
    score_surf = font.render(f"Score: {state['score']}", True, COLOR_TEXT)
    screen.blit(score_surf, (8, 6))

    if mode == PAUSED:
        draw_overlay_message(
            screen,
            title_font,
            font,
            "Paused",
            ["P / Esc / Space — Resume", "M — Menu", "Q — Quit"],
        )
    elif mode == GAME_OVER:
        draw_overlay_message(
            screen,
            title_font,
            font,
            "Game Over",
            [f"Score: {state['score']}", "R — Restart", "M — Menu"],
        )

    pygame.display.flip()


def main() -> None:
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Snake")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("consolas", 22)
    title_font = pygame.font.SysFont("consolas", 48, bold=True)
    menu_bg = load_menu_background() if MENU_BG_PATH.is_file() else None

    state = new_app_state()
    running = True

    while running:
        for event in pygame.event.get():
            if not handle_input(state, event):
                running = False
                break

        update(state)
        draw(screen, font, title_font, state, menu_bg)
        clock.tick(FPS)

    pygame.quit()
    sys.exit(0)


if __name__ == "__main__":
    main()
