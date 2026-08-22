# Google Play listing (copy/paste)

Use this after you have a signed AAB from `scripts/android_release.sh`.

## App identity

- **Name:** Python Snake
- **Package:** `in.swagat2001.pythonsnake` (must never change after first upload)
- **Short description (80 chars):** Arcade Snake with wrap-around walls, neon fruit, swipe controls.
- **Full description:**

```
Python Snake is a classic arcade Snake for phones.

Swipe to steer. Walls wrap to the other side — you only lose if you bite yourself. Eat a different fruit each time, chase a session best score, and pause with one tap.

Features
• Landscape playfield
• Smooth sliding snake
• Touch buttons for start, pause, mute, restart
• Optional keyboard on desktop / emulator

No ads. No account. No internet required.
```

## Content rating

IARC questionnaire: typically **Everyone / PEGI 3** (no violence, no chat, no in-app purchases). Do **not** check “Designed for children” unless you complete Families policy.

## Data safety

- Data collected: **No**
- Security practices: data is not encrypted in transit (no network)
- Data is not shared with third parties

## Graphics (minimum)

| Asset | Size |
|--------|------|
| App icon | 512 × 512 PNG (`assets/icon.png`) |
| Feature graphic | 1024 × 500 |
| Phone screenshots | at least 2, landscape |

## Tracks

1. Create the app in Play Console (Games → Arcade).
2. Complete Data safety, content rating, target audience, countries.
3. Upload AAB to **Internal testing**. Install from the opt-in link on a real phone.
4. Promote to Production when swipe/audio/pause work.

## You must do in the browser

Play Console cannot be completed from this repo: $25 developer fee, identity check, and the upload itself require your Google account.
