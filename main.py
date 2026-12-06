import pygame
from appenv import IS_TOUCH, set_display
from factory import ShapeFactory
from logic import Board, LINE_SCORES
from menu import MenuManager
from settings import Settings, SettingsMenu
from versus import VersusMode, SCREEN_W as VS_W, SCREEN_H as VS_H
from render import draw_board_bg, draw_board_cells, draw_piece, draw_ghost
from touch import TouchControls

CELL = 30  # px per cell in solo mode (10 x 20 board fills the 300 x 600 window)

# On-screen pause button (top-right). Phones have no Esc key.
PAUSE_RECT = pygame.Rect(300 - 38, 6, 32, 32)
PAUSE_HIT  = PAUSE_RECT.inflate(16, 16)   # bigger target for fingers


def draw_pause_button(surface):
    pygame.draw.rect(surface, (40, 40, 40), PAUSE_RECT, border_radius=6)
    pygame.draw.rect(surface, (120, 120, 120), PAUSE_RECT, width=1, border_radius=6)
    for bx in (PAUSE_RECT.x + 10, PAUSE_RECT.x + 18):
        pygame.draw.rect(surface, (200, 200, 200), (bx, PAUSE_RECT.y + 9, 4, 14))


def rotate_with_kick(board, piece):
    """Rotate, nudging right then left if the rotated piece doesn't fit."""
    piece.rotation += 1
    if not board.is_valid_pos(piece):
        piece.x += 1
        if not board.is_valid_pos(piece):
            piece.x -= 2
            if not board.is_valid_pos(piece):
                piece.x += 1
                piece.rotation -= 1


def reset_game():
    board = Board()
    piece = ShapeFactory.get_random_shape()
    return board, piece, 0, 1  # board, piece, score, level


def main():
    pygame.init()
    screen = set_display((300, 600))
    pygame.display.set_caption("Tetris")
    clock    = pygame.time.Clock()
    menus    = MenuManager(screen)
    settings = Settings()
    font     = pygame.font.SysFont(None, 28)
    touch    = TouchControls()

    state         = "start"
    game_snapshot = None
    board, current_piece, score, level = reset_game()

    while True:

        # ── start screen ─────────────────────────────────────────────────────
        if state == "start" or state == "main_menu":
            # Restore solo window size when returning from versus
            if screen.get_size() != (300, 600):
                screen = set_display((300, 600))
                menus.screen = screen

            action = menus.show_start()
            if action == "quit":
                break
            if action == "settings":
                SettingsMenu(screen).show()
                settings.reload()
                continue
            if action == "versus":
                # Resize window for the side-by-side layout
                screen = pygame.display.set_mode((VS_W, VS_H))
                result = VersusMode(screen, settings, menus).run()
                if result == "quit":
                    break
                # Otherwise return to the main menu (window resize handled above)
                state = "start"
                continue
            board, current_piece, score, level = reset_game()
            touch.cancel()
            state = "playing"
            continue

        # ── game over screen ──────────────────────────────────────────────────
        if state == "game_over":
            action = menus.show_game_over(score)
            if action == "quit":
                break
            if action == "settings":
                SettingsMenu(screen).show()
                settings.reload()
                state = "game_over"
                continue
            if action == "main_menu":
                state = "start"
                continue
            if action == "play":
                board, current_piece, score, level = reset_game()
                touch.cancel()
                state = "playing"
                continue

        # ── pause screen ──────────────────────────────────────────────────────
        if state == "paused":
            action = menus.show_pause(game_snapshot)
            if action == "quit":
                break
            if action == "settings":
                SettingsMenu(screen).show()
                settings.reload()
                state = "paused"
                continue
            touch.cancel()   # ignore a drag that was in progress when we paused
            state = "playing"
            continue

        # ── playing ───────────────────────────────────────────────────────────

        # 1. GRAVITY
        if board.is_valid_pos(current_piece, adj_y=1):
            current_piece.y += 0.05 + (level - 1) * 0.02
        else:
            board.lock_shape(current_piece)
            lines = board.clear_lines()
            score += LINE_SCORES.get(lines, 0)
            level = score // 500 + 1  # level up every 500 points
            current_piece = ShapeFactory.get_random_shape()
            if not board.is_valid_pos(current_piece):
                state = "game_over"
                continue

        # 2. INPUT — keyboard and touch both become a list of actions
        actions = []
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                return

            if event.type == pygame.KEYDOWN:
                if event.key in (settings["Pause"], pygame.K_AC_BACK):
                    actions.append("pause")
                elif event.key == settings["Soft Drop"]:
                    actions.append("soft")
                elif event.key == settings["Move Left"]:
                    actions.append("left")
                elif event.key == settings["Move Right"]:
                    actions.append("right")
                elif event.key == settings["Hard Drop"]:
                    actions.append("hard")
                elif event.key == settings["Rotate"]:
                    actions.append("rotate")

            # Touch arrives as left-button mouse events (SDL converts fingers),
            # already scaled to game coordinates.
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if PAUSE_HIT.collidepoint(event.pos):
                    actions.append("pause")
                else:
                    touch.press(event.pos, pygame.time.get_ticks())
            elif event.type == pygame.MOUSEMOTION:
                actions += touch.move(event.pos)
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                actions += touch.release(event.pos, pygame.time.get_ticks())

            # App sent to the background (home button, phone call...)
            elif IS_TOUCH and event.type in (pygame.WINDOWFOCUSLOST,
                                             pygame.APP_WILLENTERBACKGROUND):
                actions.append("pause")

        for act in actions:
            if act == "pause":
                game_snapshot = screen.copy()  # capture frame before pausing
                state = "paused"
                break

            elif act == "soft":
                if board.is_valid_pos(current_piece, adj_y=1):
                    current_piece.y += 1

            elif act == "left":
                if board.is_valid_pos(current_piece, adj_x=-1):
                    current_piece.x -= 1

            elif act == "right":
                if board.is_valid_pos(current_piece, adj_x=1):
                    current_piece.x += 1

            elif act == "rotate":
                rotate_with_kick(board, current_piece)

            elif act == "hard":
                while board.is_valid_pos(current_piece, adj_y=1):
                    current_piece.y += 1
                board.lock_shape(current_piece)
                lines = board.clear_lines()
                score += LINE_SCORES.get(lines, 0)
                level = score // 500 + 1
                current_piece = ShapeFactory.get_random_shape()
                touch.cancel()   # the rest of this swipe shouldn't steer the new piece
                if not board.is_valid_pos(current_piece):
                    state = "game_over"
                break

        if state != "playing":
            continue

        # 3. DRAW (the screen still holds last frame until here, so a pause snapshot shows the game)
        screen.fill((20, 20, 20))
        draw_board_bg(screen, 0, 0, board.width, board.height, CELL)
        draw_board_cells(screen, board, 0, 0, CELL)
        draw_ghost(screen, board, current_piece, 0, 0, CELL)
        draw_piece(screen, current_piece, 0, 0, CELL)

        screen.blit(font.render(f"Score: {score}", True, (200, 200, 200)), (8, 8))
        screen.blit(font.render(f"Level: {level}", True, (200, 200, 200)), (8, 28))
        draw_pause_button(screen)

        pygame.display.flip()
        clock.tick(60)

    pygame.quit()


if __name__ == "__main__":
    main()