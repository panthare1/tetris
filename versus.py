"""
versus.py — Player vs Bot timed Tetris mode.

Call VersusMode(screen, settings, menus).run() to start a match.
Returns "main_menu" or "quit" when the match ends.
"""

import pygame
import time
from logic import Board, LINE_SCORES
from factory import ShapeFactory
from bot import TetrisBot
from render import draw_board_bg, draw_board_cells, draw_piece, draw_ghost

# ── Layout ───────────────────────────────────────────────────────────────────
CELL        = 26          # px per cell
COLS        = 10
ROWS        = 20
BOARD_W     = COLS * CELL   # 260
BOARD_H     = ROWS * CELL   # 520
GAP         = 20            # gap between the two boards
PANEL_W     = 80            # side panel width (score / level)
SCREEN_W    = PANEL_W + BOARD_W + GAP + BOARD_W + PANEL_W
SCREEN_H    = BOARD_H + 80  # 80 px header (timer + labels)
HEADER_H    = 60
BOARD_Y     = HEADER_H + 10

# Player board starts after left panel
PLAYER_X    = PANEL_W
BOT_X       = PANEL_W + BOARD_W + GAP

DEFAULT_TIME = 120   # seconds

# ── Colours ──────────────────────────────────────────────────────────────────
C_BG        = (15,  15,  15)
C_GRID      = (32,  32,  32)
C_WHITE     = (220, 220, 220)
C_DIM       = (110, 110, 110)
C_ACCENT    = (245, 245, 245)
C_BOT       = (150, 150, 150)
C_DANGER    = (255, 255, 255)
C_GOLD      = (190, 190, 190)
C_PLAYER_HL = (230, 230, 230)
C_PANEL_BG  = (22,  22,  22)
C_BORDER    = (60,  60,  60)


def _draw_panel(surface, font_m, font_s, x, y, label, score, level, color):
    """Draw a score/level panel on the left or right of a board."""
    panel = pygame.Rect(x, y, PANEL_W - 6, BOARD_H)
    pygame.draw.rect(surface, C_PANEL_BG, panel, border_radius=6)
    pygame.draw.rect(surface, color, panel, 1, border_radius=6)

    lbl = font_s.render(label, True, color)
    surface.blit(lbl, lbl.get_rect(centerx=x + (PANEL_W-6)//2, centery=y + 22))

    surface.blit(font_s.render("SCORE", True, C_DIM),
                 pygame.Rect(x+6, y+54, PANEL_W, 16))
    sc = font_m.render(str(score), True, C_WHITE)
    surface.blit(sc, pygame.Rect(x+6, y+70, PANEL_W, 24))

    surface.blit(font_s.render("LEVEL", True, C_DIM),
                 pygame.Rect(x+6, y+108, PANEL_W, 16))
    lv = font_m.render(str(level), True, C_WHITE)
    surface.blit(lv, pygame.Rect(x+6, y+124, PANEL_W, 24))


def _draw_next(surface, font_s, piece, bx, by, color):
    """Draw the next-piece preview above the score panel."""
    surface.blit(font_s.render("NEXT", True, C_DIM),
                 pygame.Rect(bx+4, by+165, PANEL_W, 16))
    cx = bx + (PANEL_W - 6) // 2
    for px, py in piece.get_image():
        r = pygame.Rect(cx + (px - 1) * 14, by + 185 + py * 14,
                        12, 12)
        pygame.draw.rect(surface, color, r, border_radius=2)


class VersusMode:
    def __init__(self, screen: pygame.Surface, settings, menus,
                 duration: int = DEFAULT_TIME):
        self.screen   = screen
        self.settings = settings
        self.menus    = menus
        self.duration = duration
        self.clock    = pygame.time.Clock()
        self.font_l   = pygame.font.SysFont(None, 52)
        self.font_m   = pygame.font.SysFont(None, 30)
        self.font_s   = pygame.font.SysFont(None, 22)

    # ── helpers ──────────────────────────────────────────────────────────────

    def _reset(self):
        self.p_board  = Board()
        self.b_board  = Board()

        self.p_piece  = ShapeFactory.get_random_shape()
        self.p_next   = ShapeFactory.get_random_shape()
        self.b_piece  = ShapeFactory.get_random_shape()
        self.b_next   = ShapeFactory.get_random_shape()

        self.p_score  = 0
        self.b_score  = 0
        self.p_level  = 1
        self.b_level  = 1

        self.p_dead   = False
        self.b_dead   = False

        # Bot smartness comes from difficulty; its fall speed always matches
        # the player's gravity (see the bot section of the main loop).
        params = self.settings.bot_params
        self.bot = TetrisBot(self.b_board, self.b_piece,
                             randomness=params["randomness"])
        self.bot_align_speed = 3   # positioning steps the bot takes per frame
        self.start_ts = time.time()

        # gravity accumulator (increments each frame, triggers drop when ≥1)
        self.p_grav   = 0.0
        self.b_grav   = 0.0

    def _time_left(self):
        return max(0, self.duration - (time.time() - self.start_ts))

    def _gravity_speed(self, level):
        return 0.04 + (level - 1) * 0.012

    def _lock_player(self):
        self.p_board.lock_shape(self.p_piece)
        lines = self.p_board.clear_lines()
        self.p_score += LINE_SCORES.get(lines, 0)
        self.p_level  = self.p_score // 500 + 1
        self.p_piece  = self.p_next
        self.p_next   = ShapeFactory.get_random_shape()
        if not self.p_board.is_valid_pos(self.p_piece):
            self.p_dead = True

    def _lock_bot(self):
        self.b_board.lock_shape(self.b_piece)
        lines = self.b_board.clear_lines()
        self.b_score += LINE_SCORES.get(lines, 0)
        self.b_level  = self.b_score // 500 + 1
        self.b_piece  = self.b_next
        self.b_next   = ShapeFactory.get_random_shape()
        if not self.b_board.is_valid_pos(self.b_piece):
            self.b_dead = True
        else:
            self.bot.new_piece(self.b_piece)

    # ── drawing ──────────────────────────────────────────────────────────────

    def _draw(self, time_left):
        self.screen.fill(C_BG)

        # ── header ───────────────────────────────────────────────────────────
        # "PLAYER"  label
        pl_lbl = self.font_m.render("YOU", True, C_PLAYER_HL)
        self.screen.blit(pl_lbl,
            pl_lbl.get_rect(centerx=PLAYER_X + BOARD_W//2, centery=HEADER_H//2))

        # "BOT" label
        bt_lbl = self.font_m.render(f"BOT · {self.settings.difficulty}", True, C_BOT)
        self.screen.blit(bt_lbl,
            bt_lbl.get_rect(centerx=BOT_X + BOARD_W//2, centery=HEADER_H//2))

        # Timer (centred between boards)
        secs = int(time_left)
        color = C_DANGER if secs <= 10 else C_GOLD if secs <= 30 else C_ACCENT
        timer_surf = self.font_l.render(f"{secs // 60:02d}:{secs % 60:02d}",
                                        True, color)
        mid_x = PLAYER_X + BOARD_W + GAP // 2
        self.screen.blit(timer_surf,
            timer_surf.get_rect(centerx=mid_x, centery=HEADER_H//2))

        # ── boards ───────────────────────────────────────────────────────────
        draw_board_bg(self.screen, PLAYER_X, BOARD_Y, COLS, ROWS, CELL)
        draw_board_bg(self.screen, BOT_X,    BOARD_Y, COLS, ROWS, CELL)

        draw_board_cells(self.screen, self.p_board, PLAYER_X, BOARD_Y, CELL)
        draw_board_cells(self.screen, self.b_board, BOT_X,    BOARD_Y, CELL)

        if not self.p_dead:
            draw_ghost(self.screen, self.p_board, self.p_piece, PLAYER_X, BOARD_Y, CELL)
            draw_piece(self.screen, self.p_piece, PLAYER_X, BOARD_Y, CELL)

        if not self.b_dead:
            draw_piece(self.screen, self.b_piece, BOT_X, BOARD_Y, CELL)

        # dead overlay
        if self.p_dead:
            self._draw_dead_overlay(PLAYER_X, "TOPPED OUT")
        if self.b_dead:
            self._draw_dead_overlay(BOT_X, "BOT DEAD")

        # ── side panels ──────────────────────────────────────────────────────
        _draw_panel(self.screen, self.font_m, self.font_s,
                    2, BOARD_Y, "YOU",
                    self.p_score, self.p_level, C_PLAYER_HL)
        _draw_panel(self.screen, self.font_m, self.font_s,
                    PANEL_W + BOARD_W + GAP + BOARD_W + 4, BOARD_Y, "BOT",
                    self.b_score, self.b_level, C_BOT)

        # next-piece previews (inside the panels)
        _draw_next(self.screen, self.font_s, self.p_next,
                   2, BOARD_Y, C_PLAYER_HL)
        _draw_next(self.screen, self.font_s, self.b_next,
                   PANEL_W + BOARD_W + GAP + BOARD_W + 4, BOARD_Y, C_BOT)

        pygame.display.flip()

    def _draw_dead_overlay(self, bx, text):
        overlay = pygame.Surface((BOARD_W, BOARD_H), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 160))
        self.screen.blit(overlay, (bx, BOARD_Y))
        lbl = self.font_m.render(text, True, C_DANGER)
        self.screen.blit(lbl,
            lbl.get_rect(centerx=bx + BOARD_W//2,
                         centery=BOARD_Y + BOARD_H//2))

    def _draw_result(self, winner: str):
        """Full-screen result overlay."""
        self.screen.fill(C_BG)

        if winner == "tie":
            headline = "DRAW!"
            col = C_GOLD
        elif winner == "player":
            headline = "YOU WIN!"
            col = C_PLAYER_HL
        else:
            headline = "BOT WINS!"
            col = C_BOT

        title = self.font_l.render(headline, True, col)
        self.screen.blit(title,
            title.get_rect(centerx=SCREEN_W//2, centery=180))

        p_lbl = self.font_m.render(f"Your score:  {self.p_score}", True, C_WHITE)
        b_lbl = self.font_m.render(f"Bot score:   {self.b_score}",  True, C_WHITE)
        self.screen.blit(p_lbl,
            p_lbl.get_rect(centerx=SCREEN_W//2, centery=270))
        self.screen.blit(b_lbl,
            b_lbl.get_rect(centerx=SCREEN_W//2, centery=310))

        hint1 = self.font_s.render("ENTER — play again", True, C_DIM)
        hint2 = self.font_s.render("ESC  — main menu",   True, C_DIM)
        self.screen.blit(hint1,
            hint1.get_rect(centerx=SCREEN_W//2, centery=400))
        self.screen.blit(hint2,
            hint2.get_rect(centerx=SCREEN_W//2, centery=426))

        pygame.display.flip()

    def _draw_countdown(self, n):
        self.screen.fill(C_BG)
        lbl = self.font_l.render(str(n) if n > 0 else "GO!", True, C_ACCENT)
        self.screen.blit(lbl,
            lbl.get_rect(center=(SCREEN_W//2, SCREEN_H//2)))
        pygame.display.flip()
        pygame.time.wait(700)

    # ── main loop ────────────────────────────────────────────────────────────

    def run(self) -> str:
        while True:
            result = self._run_match()
            if result != "play_again":
                return result

    def _run_match(self) -> str:
        # Resize window for versus layout
        pygame.display.set_mode((SCREEN_W, SCREEN_H))
        pygame.display.set_caption("Tetris — Versus Bot")

        self._reset()

        # Countdown
        for n in (3, 2, 1, 0):
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return "quit"
            self._draw_countdown(n)

        while True:
            self.clock.tick(60)
            time_left = self._time_left()

            # ── events ───────────────────────────────────────────────────────
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return "quit"
                if event.type == pygame.KEYDOWN:
                    if event.key == self.settings["Pause"]:
                        result = self._handle_pause(time_left)
                        if result != "resume":
                            return result
                        break  # resumed — redraw a fresh frame

                    if not self.p_dead:
                        if event.key == self.settings["Move Left"]:
                            if self.p_board.is_valid_pos(self.p_piece, adj_x=-1):
                                self.p_piece.x -= 1
                        elif event.key == self.settings["Move Right"]:
                            if self.p_board.is_valid_pos(self.p_piece, adj_x=1):
                                self.p_piece.x += 1
                        elif event.key == self.settings["Rotate"]:
                            self.p_piece.rotation += 1
                            if not self.p_board.is_valid_pos(self.p_piece):
                                self.p_piece.x += 1
                                if not self.p_board.is_valid_pos(self.p_piece):
                                    self.p_piece.x -= 2
                                    if not self.p_board.is_valid_pos(self.p_piece):
                                        self.p_piece.x += 1
                                        self.p_piece.rotation -= 1
                        elif event.key == self.settings["Soft Drop"]:
                            if self.p_board.is_valid_pos(self.p_piece, adj_y=1):
                                self.p_piece.y += 1
                        elif event.key == self.settings["Hard Drop"]:
                            while self.p_board.is_valid_pos(self.p_piece, adj_y=1):
                                self.p_piece.y += 1
                            self._lock_player()

            # ── gravity — player ─────────────────────────────────────────────
            if not self.p_dead:
                self.p_grav += self._gravity_speed(self.p_level)
                if self.p_grav >= 1.0:
                    self.p_grav -= 1.0
                    if self.p_board.is_valid_pos(self.p_piece, adj_y=1):
                        self.p_piece.y += 1
                    else:
                        self._lock_player()

            # ── bot ──────────────────────────────────────────────────────────
            # The bot positions its piece quickly (a fast "player"), but the
            # piece falls at the SAME gravity speed the player experiences.
            if not self.b_dead:
                for _ in range(self.bot_align_speed):
                    if self.bot.step_align(self.b_piece):
                        break

                self.b_grav += self._gravity_speed(self.p_level)
                if self.b_grav >= 1.0:
                    self.b_grav -= 1.0
                    if self.b_board.is_valid_pos(self.b_piece, adj_y=1):
                        self.b_piece.y += 1
                    else:
                        self._lock_bot()

            # ── check end conditions ─────────────────────────────────────────
            match_over = time_left <= 0 or (self.p_dead and self.b_dead)

            if match_over:
                winner = self._determine_winner()
                return self._show_result(winner)

            # If only one side is dead, game keeps going
            self._draw(time_left)

        return "main_menu"

    def _determine_winner(self) -> str:
        if self.b_dead and not self.p_dead:
            return "player"
        if self.p_dead and not self.b_dead:
            return "bot"
        if self.p_score > self.b_score:
            return "player"
        if self.b_score > self.p_score:
            return "bot"
        return "tie"

    def _show_result(self, winner: str) -> str:
        self._draw_result(winner)
        while True:
            self.clock.tick(30)
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return "quit"
                if event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                        return "play_again"
                    if event.key == pygame.K_ESCAPE:
                        return "main_menu"
                if event.type == pygame.MOUSEBUTTONDOWN:
                    return "play_again"

    # ── pause menu ───────────────────────────────────────────────────────────

    def _handle_pause(self, time_left) -> str:
        """
        Freeze the match and show the pause menu.
        Returns 'resume', 'main_menu', or 'quit'.
        Re-anchors the timer so no time is lost while paused.
        """
        elapsed_so_far = self.duration - time_left   # game-time used before pause
        background = self.screen.copy()              # frozen frame behind the menu

        while True:
            choice = self._pause_menu(background)

            if choice == "resume":
                # continue the clock from exactly where it stopped
                self.start_ts = time.time() - elapsed_so_far
                return "resume"
            if choice == "settings":
                self._open_settings()
                continue          # re-show the pause menu afterwards
            if choice in ("main_menu", "quit"):
                return choice

    def _pause_menu(self, background) -> str:
        options = ["Resume", "Settings", "Main Menu", "Quit"]
        actions = ["resume", "settings", "main_menu", "quit"]
        selected = 0
        pygame.event.clear()

        panel_w, panel_h = 240, 290
        px = (SCREEN_W - panel_w) // 2
        py = (SCREEN_H - panel_h) // 2

        while True:
            self.clock.tick(30)

            self.screen.blit(background, (0, 0))
            overlay = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 175))
            self.screen.blit(overlay, (0, 0))

            panel = pygame.Rect(px, py, panel_w, panel_h)
            pygame.draw.rect(self.screen, (28, 28, 28), panel, border_radius=12)
            pygame.draw.rect(self.screen, C_ACCENT, panel, 2, border_radius=12)

            title = self.font_l.render("PAUSED", True, C_ACCENT)
            self.screen.blit(title,
                title.get_rect(centerx=SCREEN_W // 2, centery=py + 46))

            button_rects = []
            for i, opt in enumerate(options):
                cy     = py + 110 + i * 44
                is_sel = (i == selected)
                color  = C_ACCENT if is_sel else C_WHITE
                surf   = self.font_m.render(opt, True, color)
                rect   = surf.get_rect(centerx=SCREEN_W // 2, centery=cy)
                if is_sel:
                    pad = 8
                    pygame.draw.rect(self.screen, (48, 48, 48),
                                     (rect.x - pad, rect.y - pad // 2,
                                      rect.w + pad * 2, rect.h + pad),
                                     border_radius=6)
                self.screen.blit(surf, rect)
                button_rects.append(rect)

            pygame.display.flip()

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return "quit"
                if event.type == pygame.MOUSEMOTION:
                    for i, rect in enumerate(button_rects):
                        if rect.collidepoint(event.pos):
                            selected = i
                if event.type == pygame.MOUSEBUTTONDOWN:
                    for i, rect in enumerate(button_rects):
                        if rect.collidepoint(event.pos):
                            return actions[i]
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE or event.key == self.settings["Pause"]:
                        return "resume"
                    if event.key in (pygame.K_UP, pygame.K_w):
                        selected = (selected - 1) % len(options)
                    if event.key in (pygame.K_DOWN, pygame.K_s):
                        selected = (selected + 1) % len(options)
                    if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                        return actions[selected]

    def _open_settings(self):
        """Open the key-rebinding / difficulty screen, then restore versus view."""
        from settings import SettingsMenu
        # SettingsMenu is laid out for a 300×600 window; switch to it, then back.
        settings_screen = pygame.display.set_mode((300, 600))
        SettingsMenu(settings_screen).show()
        self.settings.reload()
        # restore the wide versus window
        self.screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))