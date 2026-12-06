# Hand-off: Tetris → Android APK

_Written 2026-12-06. Nothing below has been implemented yet; this is the plan._

## Goal
Get the pygame Tetris onto an Android phone as an installable `.apk`, **without** installing
Linux/WSL locally. The APK is built in the cloud by **GitHub Actions** (repo: `github.com/panthare1/tetris`).

## Chosen approach: GitHub Actions + Buildozer
1. Push code to GitHub.
2. A workflow spins up a Linux runner, installs Buildozer + Android SDK/NDK, runs
   `buildozer android debug`.
3. The `.apk` is uploaded as a workflow **artifact** (`tetris-apk`).
4. Download it from the repo's **Actions** tab, then copy it to the phone and install it
   (allow "install unknown apps").

First build takes about 30–60 min (downloads the Android toolchain). Cache `~/.buildozer` and
`.buildozer/` so later builds take about 10 min. A manual trigger (`workflow_dispatch`) may be
better than building on every push.

### Alternatives considered (not chosen)
- **Local Buildozer via WSL**: heavy setup, 3–5 GB download.
- **Google Colab + Buildozer**: works, but manual, and sessions can time out.
- **pygbag web build + PWABuilder APK wrapper**: also gives an iPhone/browser version; needs hosting.
- **Pydroid 3**: quickest way to test on the phone, but it isn't a real app.

## Work to do

### A. Code changes for mobile (needed for any phone route)
- **Touch controls in solo gameplay** (`main.py`, input loop ~line 108). Currently keyboard only
  (`pygame.KEYDOWN` + `settings[...]`). Proposed mapping:
  - tap → rotate
  - swipe left/right → move (one cell per ~30 px of drag)
  - swipe down (short) → soft drop; fast flick down → hard drop
  - on-screen pause button (top-right), because phones have no Esc key
  - Use `MOUSEBUTTONDOWN/MOUSEMOTION/MOUSEBUTTONUP` (SDL sends taps as mouse events too), or `FINGERDOWN/FINGERUP`.
- **Menus** (`menu.py`, `settings.py`) already handle `MOUSEBUTTONDOWN`, so taps should work. Check this on a device.
- **Screen scaling**: the game is a fixed 300×600 (`main.py:20`, `menu.py:6`, `settings.py:6`).
  Render to an off-screen 300×600 surface, then scale and letterbox it to the phone's display size, and
  convert touch coordinates back to game coordinates. Lock to portrait.
- **Settings / key rebinding screen**: meaningless on a phone. Hide it on Android or replace it with touch options.
- **Versus mode** (`versus.py`): two players on one keyboard, in a wide window (`set_mode((VS_W, VS_H))`).
  Probably hide it on Android.
- **Database path** (`menu.py:9-14`, `settings.py:8-13`): currently uses `LOCALAPPDATA` when frozen,
  otherwise the script dir. On Android, use a writable app dir instead (e.g. `ANDROID_PRIVATE` env var,
  or `android.storage.app_storage_path()`). The path logic is duplicated in both files; move it into one helper.
- Detect Android with `"ANDROID_ARGUMENT" in os.environ` (set by python-for-android).
- Keep `test_tetris.py` passing.

### B. New build files
- `buildozer.spec`: title `Tetris`, package `org.<name>.tetris`, `source.dir = .`,
  `source.include_exts = py,png`, `requirements = python3,pygame`, `orientation = portrait`,
  `fullscreen = 1`, `android.archs = arm64-v8a, armeabi-v7a`, and exclude `Tetris.exe`, `.venv`, tests.
  The pygame bootstrap is `p4a.bootstrap = sdl2`.
- `.github/workflows/android.yml`: ubuntu-latest, setup-python, apt deps (openjdk-17, autoconf,
  libtool, pkg-config, zlib1g-dev, libncurses-dev, cmake, libffi-dev, libssl-dev), `pip install
  buildozer cython`, cache, `yes | buildozer android debug`, upload `bin/*.apk` with
  `actions/upload-artifact`.

### C. Verify
- Play on PC with the mouse, which simulates touch.
- Push, then watch the run (`gh run watch`). If it fails, read the log with `gh run view --log-failed`.
- Install on the phone and check: controls, scaling, scores persisting after restarting the app.

## Suggested order
A (touch + scaling + DB path) → test on PC → B → push → C.
