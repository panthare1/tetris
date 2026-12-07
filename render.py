"""
render.py — Shared board / block drawing used by every game mode,
so solo and versus look identical. Only the cell size differs.
"""

import copy
import pygame
from logic import cell as to_cell

C_GRID     = (32,  32,  32)
C_BOARD_BG = (22,  22,  22)
C_BORDER   = (60,  60,  60)


def draw_board_bg(surface, bx, by, cols, rows, cell):
    """Dark grid background with a border for one board."""
    rect = pygame.Rect(bx, by, cols * cell, rows * cell)
    pygame.draw.rect(surface, C_BOARD_BG, rect)
    for row in range(rows + 1):
        y = by + row * cell
        pygame.draw.line(surface, C_GRID, (bx, y), (bx + cols * cell, y))
    for col in range(cols + 1):
        x = bx + col * cell
        pygame.draw.line(surface, C_GRID, (x, by), (x, by + rows * cell))
    pygame.draw.rect(surface, C_BORDER, rect, 2)


def draw_block(surface, color, x, y, cell, ghost=False):
    """One block at pixel position (x, y) of the cell's top-left corner."""
    r = pygame.Rect(x + 1, y + 1, cell - 2, cell - 2)
    if ghost:
        s = pygame.Surface((cell - 2, cell - 2), pygame.SRCALPHA)
        s.fill((*color, 55))
        surface.blit(s, r)
        pygame.draw.rect(surface, color, r, 1, border_radius=3)
    else:
        pygame.draw.rect(surface, color, r, border_radius=3)


def draw_board_cells(surface, board, bx, by, cell):
    for y, row in enumerate(board.grid):
        for x, color in enumerate(row):
            if color != (0, 0, 0):
                draw_block(surface, color, bx + x * cell, by + y * cell, cell)


def draw_piece(surface, piece, bx, by, cell, ghost=False):
    for px, py in piece.get_image():
        draw_block(surface, piece.color,
                   bx + to_cell(piece.x + px) * cell,
                   by + to_cell(piece.y + py) * cell,
                   cell, ghost=ghost)


def draw_ghost(surface, board, piece, bx, by, cell):
    """Translucent preview of where the piece will land."""
    ghost = copy.copy(piece)
    while board.is_valid_pos(ghost, adj_y=1):
        ghost.y += 1
    draw_piece(surface, ghost, bx, by, cell, ghost=True)
