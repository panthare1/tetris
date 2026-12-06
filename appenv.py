"""Platform helpers: where to store data, whether we're on a phone, how to open the window.

Set the environment variable TETRIS_TOUCH=1 on a PC to preview the phone build:
touch-only menus, mouse-as-finger controls and a resizable, letterboxed window.
"""
import os
import sys

# python-for-android sets ANDROID_ARGUMENT for every app it packages
IS_ANDROID = "ANDROID_ARGUMENT" in os.environ
IS_TOUCH   = IS_ANDROID or os.environ.get("TETRIS_TOUCH") == "1"


def _data_dir():
    if IS_ANDROID:
        # The app's private files dir. Not the source dir (ANDROID_ARGUMENT), which
        # python-for-android wipes and re-extracts when the app is updated.
        path = os.environ.get("ANDROID_PRIVATE")
        if not path:
            from android.storage import app_storage_path  # provided by python-for-android
            path = app_storage_path()
    elif getattr(sys, "frozen", False):
        # Packaged .exe unpacks to a temp dir, so keep the DB in %LOCALAPPDATA%/Tetris
        path = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "Tetris")
    else:
        path = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(path, exist_ok=True)
    return path


DB_FILE = os.path.join(_data_dir(), "tetris.db")


def set_display(size):
    """Open (or resize) the game window.

    In touch mode the game keeps its fixed logical size and SDL scales and
    letterboxes it to the real screen. Mouse/touch positions come back already
    converted to game coordinates, so no other code needs to know.
    """
    import pygame
    if IS_ANDROID:
        flags = pygame.SCALED | pygame.FULLSCREEN
    elif IS_TOUCH:
        flags = pygame.SCALED | pygame.RESIZABLE
    else:
        flags = 0
    return pygame.display.set_mode(size, flags)
