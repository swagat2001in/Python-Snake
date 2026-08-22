[app]
title = Python Snake
package.name = pythonsnake
package.domain = in.swagat2001
source.dir = .
source.include_exts = py,png,jpg,jpeg,wav,ogg,txt,md
source.exclude_dirs = .git,.venv,venv,__pycache__,Arch,.buildozer,bin,store
version = 0.1.0
# python-for-android pygame recipe (not pygame-ce). First debug build will confirm.
requirements = python3,pygame==2.6.1
orientation = landscape
fullscreen = 1
android.archs = arm64-v8a
android.api = 34
android.minapi = 24
android.ndk = 25b
android.accept_sdk_license = True
# android.permissions =
android.wakelock = True
presplash.filename = %(source.dir)s/assets/presplash.png
icon.filename = %(source.dir)s/assets/icon.png
android.presplash_color = #18241C
android.release_artifact = aab
android.allow_backup = False

[buildozer]
log_level = 2
warn_on_root = 1
