[app]

title = Tetris
package.name = tetris
package.domain = org.panthare1

# Game code lives in the repo root; only .py files go into the APK
source.dir = .
source.include_exts = py
source.exclude_dirs = .venv, __pycache__, .github, bin, .buildozer
source.exclude_patterns = test_*.py

version = 1.0

# sqlite3 is a separate python-for-android recipe; without it scores can't be saved
requirements = python3,pygame,sqlite3

orientation = portrait
fullscreen = 1

# pygame runs on the SDL2 bootstrap
p4a.bootstrap = sdl2

android.api = 34
# Buildozer always tries to install the newest build-tools listed, which can be
# an "rc" preview that sdkmanager can't fetch ("Aidl not found"). The CI
# workflow installs platform-tools, build-tools 34.0.0 and android-34 itself,
# so tell buildozer not to touch the SDK. (Building locally: install those first.)
android.skip_update = True
android.minapi = 24
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True
android.allow_backup = True

[buildozer]
log_level = 2
warn_on_root = 1
