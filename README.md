# Classic Snake (Pygame)

Desktop arcade Snake plus an **Android / Play Store** packaging path (Buildozer).

## Desktop

```bash
pip install -r requirements.txt
python snake_game.py
```

Uses **pygame-ce** on Windows (Python 3.14). The Android recipe uses **pygame** via python-for-android.

## Controls

**Desktop:** Enter start · arrows/WASD · P pause · F mute · R restart · Q quit. Drag on the playfield to swipe.

**Phone:** swipe to steer · tap Start / Pause / Mute / Restart / Menu. Android Back pauses, then returns to the menu.

Walls wrap. Game ends only on self-collision.

## Android (WSL Ubuntu)

Buildozer is not a native Windows toolchain. Copy the project onto the **Linux filesystem** (for example `~/PythonGame`), not only `/mnt/d`.

```bash
sudo apt update
sudo apt install -y git unzip openjdk-17-jdk python3-pip python3-venv \
  build-essential libffi-dev libssl-dev autoconf
chmod +x scripts/android_debug.sh scripts/android_release.sh
./scripts/android_debug.sh
```

Then `adb install -r bin/*.apk`. First build downloads the Android NDK/SDK and can take a long time.

Release AAB (Play Console): create an upload keystore, then `./scripts/android_release.sh`. See [store/PLAY_CONSOLE.md](store/PLAY_CONSOLE.md).

Privacy policy text: [store/privacy-policy.md](store/privacy-policy.md). Host it (GitHub Pages or similar) and paste the URL into Play Console.

Store art: `python tools/make_store_art.py` writes `assets/icon.png`, `assets/presplash.png`, and `store/feature_graphic.png`.
