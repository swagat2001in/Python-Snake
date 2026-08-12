# Classic Snake (Pygame)

## Setup

```bash
pip install -r requirements.txt
```

Uses **pygame-ce** (same `import pygame` API). On Python 3.14+, the classic `pygame` package may not have wheels yet.

## Run

```bash
python snake_game.py
```

## Controls

- **Enter / Space** — start from menu
- **Arrow keys** or **WASD** — move
- **P** or **Esc** — pause / resume
- **M** — back to menu (from pause or game over)
- **R** — restart after game over
- **Q** — quit

Walls wrap to the opposite side. Game ends only on self-collision.
