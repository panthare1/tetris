import pygame
import sqlite3
import os
import sys

SCREEN_W, SCREEN_H = 300, 600
# When packaged as an .exe, keep the DB in %LOCALAPPDATA%/Tetris (the exe unpacks to a temp dir)
if getattr(sys, "frozen", False):
    _BASE_DIR = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "Tetris")
    os.makedirs(_BASE_DIR, exist_ok=True)
else:
    _BASE_DIR = os.path.dirname(__file__)
DB_FILE = os.path.join(_BASE_DIR, "tetris.db")

# Colours (shared with menu.py)
C_BG        = (20,  20,  20)
C_WHITE     = (220, 220, 220)
C_DIM       = (120, 120, 120)
C_ACCENT    = (245, 245, 245)
C_DANGER    = (255, 255, 255)
C_HIGHLIGHT = (40,  40,  40)
C_WAITING   = (255, 255, 255)   # bright white — shown while waiting for a key press

# ── Default bindings ─────────────────────────────────────────────────────────
# Maps action name → default pygame key constant (int)
DEFAULT_BINDINGS: dict[str, int] = {
    "Move Left":  pygame.K_LEFT,
    "Move Right": pygame.K_RIGHT,
    "Soft Drop":  pygame.K_DOWN,
    "Rotate":     pygame.K_UP,
    "Pause":      pygame.K_ESCAPE,
    "Hard Drop":  pygame.K_SPACE,  # ← missing from your file
}

# ── Bot difficulty ───────────────────────────────────────────────────────────
# Ordered list shown in the settings menu (cycle order).
BOT_DIFFICULTIES = ["Easy", "Medium", "Hard"]
DEFAULT_DIFFICULTY = "Medium"

# Per-difficulty bot parameters (read by versus.py / bot.py):
#   randomness → probability it plays a random placement instead of the best
# Note: the bot's fall speed always matches the player's, regardless of
# difficulty — only its decision quality changes here.
BOT_PARAMS: dict[str, dict] = {
    "Easy":   {"randomness": 0.45},
    "Medium": {"randomness": 0.12},
    "Hard":   {"randomness": 0.0},
}


# ── DB helpers ───────────────────────────────────────────────────────────────

def _get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_FILE)
    # Scores table (kept here so either module can bootstrap the DB)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS scores (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            score     INTEGER NOT NULL,
            played_at TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
        )
    """)
    # Key bindings table: one row per action
    conn.execute("""
        CREATE TABLE IF NOT EXISTS keybindings (
            action  TEXT PRIMARY KEY,
            keycode INTEGER NOT NULL
        )
    """)
    # General config table (key → value), used for bot difficulty etc.
    conn.execute("""
        CREATE TABLE IF NOT EXISTS config (
            key   TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
    """)
    conn.commit()
    return conn


def load_bindings() -> dict[str, int]:
    """
    Load bindings from the DB, falling back to defaults for any missing action.
    Always returns a complete dict with every action present.
    """
    bindings = dict(DEFAULT_BINDINGS)   # start with defaults
    try:
        with _get_connection() as conn:
            rows = conn.execute("SELECT action, keycode FROM keybindings").fetchall()
            for action, keycode in rows:
                if action in bindings:  # ignore unknown actions from old DB rows
                    bindings[action] = keycode
    except sqlite3.Error:
        pass
    return bindings


def save_bindings(bindings: dict[str, int]) -> None:
    """Upsert all bindings into the DB."""
    try:
        with _get_connection() as conn:
            conn.executemany(
                "INSERT INTO keybindings (action, keycode) VALUES (?, ?)"
                " ON CONFLICT(action) DO UPDATE SET keycode = excluded.keycode",
                bindings.items(),
            )
            conn.commit()
    except sqlite3.Error:
        pass


def load_difficulty() -> str:
    """Load bot difficulty from the DB, falling back to the default."""
    try:
        with _get_connection() as conn:
            row = conn.execute(
                "SELECT value FROM config WHERE key = 'bot_difficulty'"
            ).fetchone()
            if row and row[0] in BOT_DIFFICULTIES:
                return row[0]
    except sqlite3.Error:
        pass
    return DEFAULT_DIFFICULTY


def save_difficulty(difficulty: str) -> None:
    """Persist the chosen bot difficulty."""
    if difficulty not in BOT_DIFFICULTIES:
        return
    try:
        with _get_connection() as conn:
            conn.execute(
                "INSERT INTO config (key, value) VALUES ('bot_difficulty', ?)"
                " ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (difficulty,),
            )
            conn.commit()
    except sqlite3.Error:
        pass


# ── Settings class ───────────────────────────────────────────────────────────

class Settings:
    """
    Thin wrapper around the bindings dict.
    Import this in main.py and use settings[action] to get the key constant.

    Usage:
        settings = Settings()
        if event.key == settings["Move Left"]:
            ...
    """

    def __init__(self):
        self._bindings = load_bindings()
        self.difficulty = load_difficulty()

    def __getitem__(self, action: str) -> int:
        return self._bindings.get(action, DEFAULT_BINDINGS[action])  # ← yours uses [action]

    @property
    def bot_params(self) -> dict:
        """Bot tuning parameters for the current difficulty."""
        return BOT_PARAMS[self.difficulty]

    def reload(self):
        """Re-read bindings and difficulty from DB (call after SettingsMenu closes)."""
        self._bindings  = load_bindings()
        self.difficulty = load_difficulty()


# ── SettingsMenu ─────────────────────────────────────────────────────────────

class SettingsMenu:
    """
    Interactive key-rebinding screen.

    show() runs its own event loop and returns "back" when the player is done.
    """

    def __init__(self, screen: pygame.Surface):
        self.screen   = screen
        self.clock    = pygame.time.Clock()
        self.fm       = pygame.font.SysFont(None, 32)
        self.fs       = pygame.font.SysFont(None, 24)
        self.bindings = load_bindings()
        self.actions  = list(DEFAULT_BINDINGS.keys())   # fixed display order
        self.difficulty = load_difficulty()

    # ── helpers ──────────────────────────────────────────────────────────────

    def _cycle_difficulty(self, step: int):
        """Move difficulty one step forward/back and persist it."""
        idx = BOT_DIFFICULTIES.index(self.difficulty)
        self.difficulty = BOT_DIFFICULTIES[(idx + step) % len(BOT_DIFFICULTIES)]
        save_difficulty(self.difficulty)

    def _key_name(self, keycode: int) -> str:
        """Human-readable key name, e.g. 'Left', 'Space', 'A'."""
        name = pygame.key.name(keycode)
        return name.replace("[", "").replace("]", "").title()

    def _is_duplicate(self, action: str, keycode: int) -> bool:
        """Return True if keycode is already used by a *different* action."""
        for a, k in self.bindings.items():
            if a != action and k == keycode:
                return True
        return False

    def _draw(self, selected: int, waiting: bool, conflict: str | None):
        self.screen.fill(C_BG)
        for x in range(0, SCREEN_W, 30):
            pygame.draw.line(self.screen, (30, 30, 30), (x, 0), (x, SCREEN_H))
        for y in range(0, SCREEN_H, 30):
            pygame.draw.line(self.screen, (30, 30, 30), (0, y), (SCREEN_W, y))

        # Title
        title = self.fm.render("SETTINGS", True, C_ACCENT)
        self.screen.blit(title, title.get_rect(centerx=SCREEN_W // 2, centery=34))
        pygame.draw.line(self.screen, C_ACCENT, (30, 54), (SCREEN_W - 30, 54), 1)

        ROW_TOP    = 78
        ROW_STRIDE = 58
        ROW_H      = 48
        row_rects  = []
        n_actions  = len(self.actions)

        # ── key-binding rows ─────────────────────────────────────────────────
        for i, action in enumerate(self.actions):
            row_y     = ROW_TOP + i * ROW_STRIDE
            is_sel    = (i == selected)
            is_wait   = is_sel and waiting
            row_color = C_WAITING if is_wait else (C_ACCENT if is_sel else C_WHITE)
            bg_color  = (60, 60, 60) if is_wait else (C_HIGHLIGHT if is_sel else None)

            row_rect = pygame.Rect(20, row_y, SCREEN_W - 40, ROW_H)
            row_rects.append(row_rect)

            if bg_color:
                pygame.draw.rect(self.screen, bg_color, row_rect, border_radius=8)
            if is_sel:
                border_col = C_WAITING if is_wait else C_ACCENT
                pygame.draw.rect(self.screen, border_col, row_rect,
                                 width=1, border_radius=8)

            label = self.fs.render(action, True, C_DIM if not is_sel else row_color)
            self.screen.blit(label, label.get_rect(left=34, centery=row_rect.centery))

            key_text = "press a key…" if is_wait else self._key_name(self.bindings[action])
            key_surf = self.fs.render(key_text, True, row_color)
            self.screen.blit(key_surf,
                             key_surf.get_rect(right=SCREEN_W - 34,
                                               centery=row_rect.centery))

        # ── bot-difficulty row ───────────────────────────────────────────────
        diff_idx  = n_actions
        row_y     = ROW_TOP + diff_idx * ROW_STRIDE
        is_sel    = (selected == diff_idx)
        row_color = C_ACCENT if is_sel else C_WHITE
        bg_color  = C_HIGHLIGHT if is_sel else None

        row_rect = pygame.Rect(20, row_y, SCREEN_W - 40, ROW_H)
        row_rects.append(row_rect)
        if bg_color:
            pygame.draw.rect(self.screen, bg_color, row_rect, border_radius=8)
        if is_sel:
            pygame.draw.rect(self.screen, C_ACCENT, row_rect, width=1, border_radius=8)

        label = self.fs.render("Bot Difficulty", True,
                               C_DIM if not is_sel else row_color)
        self.screen.blit(label, label.get_rect(left=34, centery=row_rect.centery))

        diff_colors = {"Easy":   (140, 140, 140),
                       "Medium": (195, 195, 195),
                       "Hard":   (255, 255, 255)}
        diff_text = f"< {self.difficulty} >" if is_sel else self.difficulty
        diff_surf = self.fs.render(diff_text, True, diff_colors[self.difficulty])
        self.screen.blit(diff_surf,
                         diff_surf.get_rect(right=SCREEN_W - 34,
                                            centery=row_rect.centery))

        # Conflict warning
        if conflict:
            warn = self.fs.render(f"⚠ used by {conflict}", True, C_DANGER)
            self.screen.blit(warn, warn.get_rect(centerx=SCREEN_W // 2,
                                                 centery=SCREEN_H - 78))

        # Footer hints
        hints = [
            "^v navigate   <> change",
            "ENTER rebind / change",
            "R reset keys   ESC back",
        ]
        for j, h in enumerate(hints):
            s = self.fs.render(h, True, C_DIM)
            self.screen.blit(s, s.get_rect(centerx=SCREEN_W // 2,
                                            centery=SCREEN_H - 54 + j * 18))

        pygame.display.flip()
        return row_rects

    # ── public ───────────────────────────────────────────────────────────────

    def show(self) -> str:
        """Run the settings screen. Returns 'back' when the player exits."""
        selected  = 0
        waiting   = False   # True when listening for the next key press
        conflict  = None    # name of conflicting action, if any
        n_actions = len(self.actions)
        total     = n_actions + 1   # +1 for the difficulty row

        while True:
            row_rects = self._draw(selected, waiting, conflict)
            self.clock.tick(30)

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    save_bindings(self.bindings)
                    return "back"

                if event.type == pygame.MOUSEMOTION:
                    if not waiting:
                        for i, rect in enumerate(row_rects):
                            if rect.collidepoint(event.pos):
                                selected = i

                if event.type == pygame.MOUSEBUTTONDOWN:
                    if not waiting:
                        for i, rect in enumerate(row_rects):
                            if rect.collidepoint(event.pos):
                                selected = i
                                if i == n_actions:        # difficulty row
                                    self._cycle_difficulty(1)
                                else:
                                    waiting  = True
                                    conflict = None

                if event.type == pygame.KEYDOWN:
                    conflict = None   # clear any old warning

                    if waiting:
                        # ── capture the new key ──────────────────────────
                        if event.key == pygame.K_ESCAPE:
                            waiting = False   # ESC cancels rebinding
                        else:
                            action = self.actions[selected]
                            if self._is_duplicate(action, event.key):
                                conflict = next(
                                    a for a, k in self.bindings.items()
                                    if k == event.key and a != action
                                )
                            else:
                                self.bindings[action] = event.key
                                save_bindings(self.bindings)
                            waiting = False
                    else:
                        # ── normal navigation ────────────────────────────
                        if event.key == pygame.K_ESCAPE:
                            save_bindings(self.bindings)
                            return "back"
                        if event.key in (pygame.K_UP, pygame.K_w):
                            selected = (selected - 1) % total
                        if event.key in (pygame.K_DOWN, pygame.K_s):
                            selected = (selected + 1) % total

                        if selected == n_actions:
                            # ── difficulty row: cycle with < > / ENTER ────
                            if event.key in (pygame.K_LEFT, pygame.K_a):
                                self._cycle_difficulty(-1)
                            if event.key in (pygame.K_RIGHT, pygame.K_d):
                                self._cycle_difficulty(1)
                            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                                self._cycle_difficulty(1)
                        else:
                            # ── key-binding row: ENTER starts rebinding ───
                            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                                waiting = True

                        if event.key == pygame.K_r:
                            # Reset all key bindings to defaults
                            self.bindings = dict(DEFAULT_BINDINGS)
                            save_bindings(self.bindings)