"""
bot.py — Simple Tetris AI for versus mode.

The bot evaluates every possible (column, rotation) placement and picks
the one with the best heuristic score.  It moves one step per tick so the
player can see it "thinking".
"""

import copy
import random
from logic import Board, cell


# ── Heuristic weights ────────────────────────────────────────────────────────
W_AGGREGATE_HEIGHT = -0.510066
W_COMPLETE_LINES   =  0.760666
W_HOLES            = -0.35663
W_BUMPINESS        = -0.184483


def _column_heights(grid, width):
    heights = []
    for x in range(width):
        h = 0
        for y in range(len(grid)):
            if grid[y][x] != (0, 0, 0):
                h = len(grid) - y
                break
        heights.append(h)
    return heights


def _count_holes(grid, width):
    holes = 0
    for x in range(width):
        block_found = False
        for y in range(len(grid)):
            if grid[y][x] != (0, 0, 0):
                block_found = True
            elif block_found:
                holes += 1
    return holes


def _score_board(grid, width):
    heights    = _column_heights(grid, width)
    aggregate  = sum(heights)
    bumpiness  = sum(abs(heights[i] - heights[i+1]) for i in range(len(heights)-1))
    holes      = _count_holes(grid, width)

    # Count complete lines
    complete = sum(1 for row in grid if (0, 0, 0) not in row)

    return (W_AGGREGATE_HEIGHT * aggregate +
            W_COMPLETE_LINES   * complete   +
            W_HOLES            * holes      +
            W_BUMPINESS        * bumpiness)


def _simulate_drop(board: Board, piece, rotation: int, target_x: int):
    """Return the grid state after dropping piece at target_x with given rotation."""
    sim_piece = copy.deepcopy(piece)
    sim_piece.rotation = rotation
    sim_piece.x = target_x

    # Drop to the lowest valid y
    sim_piece.y = 0
    while board.is_valid_pos(sim_piece, adj_y=1):
        sim_piece.y += 1

    if not board.is_valid_pos(sim_piece):
        return None  # invalid placement

    # Copy grid and lock
    sim_grid = [row[:] for row in board.grid]
    for px, py in sim_piece.get_image():
        ny = cell(sim_piece.y + py)
        nx = cell(sim_piece.x + px)
        if 0 <= ny < board.height and 0 <= nx < board.width:
            sim_grid[ny][nx] = sim_piece.color

    return sim_grid


class TetrisBot:
    """
    Picks the best (rotation, x) for the current piece and executes it
    incrementally (one move per call to tick()) so the animation is visible.
    """

    def __init__(self, board: Board, piece, randomness: float = 0.0):
        self.board = board
        self.randomness = randomness   # 0.0 = always optimal, higher = more mistakes
        self.target_x        = piece.x
        self.target_rotation = piece.rotation
        self._plan(piece)

    def _plan(self, piece):
        best_score   = float("-inf")
        best_x       = piece.x
        best_rot     = piece.rotation
        num_rots     = len(piece._matrix)
        valid        = []   # all legal (rotation, x) placements

        for rot in range(num_rots):
            for tx in range(self.board.width):
                grid = _simulate_drop(self.board, piece, rot, tx)
                if grid is None:
                    continue
                valid.append((rot, tx))
                s = _score_board(grid, self.board.width)
                if s > best_score:
                    best_score   = s
                    best_x       = tx
                    best_rot     = rot

        # On easier difficulties, sometimes throw the move away and play random
        if valid and random.random() < self.randomness:
            best_rot, best_x = random.choice(valid)

        self.target_x        = best_x
        self.target_rotation = best_rot

    def aligned(self, piece) -> bool:
        """True when the piece has reached its planned rotation and column."""
        return (piece.rotation == self.target_rotation and
                piece.x == self.target_x)

    def step_align(self, piece) -> bool:
        """
        Advance the piece one step toward its planned rotation/column.
        Does NOT move the piece downward — falling is driven by gravity in
        versus.py so the bot descends at the same speed as the player.
        Returns True once the piece is aligned (or can slide no further).
        """
        # 1. Rotate first
        if piece.rotation != self.target_rotation:
            piece.rotation = self.target_rotation
            return False

        # 2. Slide one column toward the target
        if piece.x < self.target_x:
            if self.board.is_valid_pos(piece, adj_x=1):
                piece.x += 1
            else:
                return True   # blocked — settle here
        elif piece.x > self.target_x:
            if self.board.is_valid_pos(piece, adj_x=-1):
                piece.x -= 1
            else:
                return True   # blocked — settle here

        return piece.x == self.target_x

    def new_piece(self, piece):
        """Call whenever the bot receives a new piece."""
        self._plan(piece)