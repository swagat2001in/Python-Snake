[app]
title = Python Snake
package.name = pythonsnake
package.domain = in.swagat2001
source.dir = .
source.include_exts = py,png,jpg,jpeg,wav,ogg,txt
source.exclude_dirs = .git,.venv,venv,__pycache__,Arch,.buildozer,bin,store,tools,scripts,android
source.exclude_patterns = README.md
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
# Least privilege: no INTERNET / storage. WAKE_LOCK matches android.wakelock.
# Never put android.keystore_passwd or android.keyalias_passwd in this file.
android.permissions = WAKE_LOCK
android.wakelock = True
presplash.filename = %(source.dir)s/assets/presplash.png
icon.filename = %(source.dir)s/assets/icon.png
android.presplash_color = #18241C
android.release_artifact = aab
android.allow_backup = False
android.manifest.launch_mode = singleTop
android.extra_manifest_application_arguments = ./android/extra_manifest_application_arguments.xml

[buildozer]
log_level = 2
warn_on_root = 1
