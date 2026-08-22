#!/usr/bin/env python3
"""Create icon.png and presplash.png with pygame (no extra deps)."""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
STORE = ROOT / "store"


def main() -> None:
    pygame.init()
    ASSETS.mkdir(exist_ok=True)
    STORE.mkdir(exist_ok=True)

    icon = pygame.Surface((512, 512))
    icon.fill((24, 36, 28))
    pygame.draw.circle(icon, (0, 220, 255), (256, 256), 230, 8)
    pygame.draw.circle(icon, (62, 168, 78), (256, 270), 140)
    pygame.draw.circle(icon, (120, 255, 160), (310, 210), 48)
    pygame.draw.circle(icon, (245, 245, 245), (328, 198), 12)
    pygame.draw.circle(icon, (20, 20, 20), (332, 196), 6)
    pygame.image.save(icon, str(ASSETS / "icon.png"))

    splash = pygame.Surface((1280, 720))
    splash.fill((24, 36, 28))
    pygame.draw.rect(splash, (0, 220, 255), splash.get_rect().inflate(-80, -80), 4)
    font = pygame.font.SysFont("consolas", 72, bold=True)
    title = font.render("PYTHON SNAKE", True, (120, 220, 140))
    splash.blit(title, title.get_rect(center=(640, 360)))
    pygame.image.save(splash, str(ASSETS / "presplash.png"))

    feature = pygame.Surface((1024, 500))
    feature.fill((18, 12, 40))
    pygame.draw.rect(feature, (0, 220, 255), feature.get_rect().inflate(-24, -24), 3)
    fnt = pygame.font.SysFont("consolas", 56, bold=True)
    t = fnt.render("PYTHON SNAKE", True, (120, 220, 140))
    feature.blit(t, t.get_rect(center=(512, 250)))
    pygame.image.save(feature, str(STORE / "feature_graphic.png"))

    pygame.quit()
    print("Wrote", ASSETS / "icon.png", ASSETS / "presplash.png", STORE / "feature_graphic.png")


if __name__ == "__main__":
    sys.exit(main() or 0)
