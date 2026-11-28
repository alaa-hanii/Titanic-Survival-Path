"""
ship_env.py - Ship routing environment + Pygame UI (no search algorithms)
=========================================================================

A 15 x 20 sea grid with different water types, icebergs and islands. One ship
has to get from the start to the port. This file contains ONLY the environment
and the UI. The search algorithms are plugged in separately (see below).

Run
---
    pip install pygame
    python ship_env.py

Without any algorithm registered you can already sail the ship by hand with the
arrow keys / WASD to check the costs and obstacles.

Grid codes and costs
--------------------
    0  calm water       cost 1      light blue
    1  rough water      cost 3      dark blue-gray
    2  dangerous water  cost 8      orange-red
    3  iceberg          blocked     white
    4  island           blocked     gray rock + tree
    ship = green, port (goal) = golden. Moving into a cell costs that cell's
    cost. Movement is 4-directional (up, right, down, left).

Adding the algorithms
---------------------
Create `algorithms.py` next to this file. Every algorithm is a function that
takes the Environment and returns a SearchResult:

    from ship_env import Environment, SearchResult

    def bfs(env: Environment) -> SearchResult:
        ...
        return SearchResult(path=[(1, 18), ..., (13, 1)],  # cells, start -> goal
                            explored=[...],                # cells in the order they were expanded
                            expanded=123)                  # number of nodes expanded

    ALGORITHMS = {"BFS": bfs}      # names: BFS DFS DLS UCS A* Greedy IDS

Useful Environment helpers: env.start, env.goal, env.neighbors(cell),
env.step_cost(cell), env.manhattan(a, b), env.depth_limit (for DLS).
Return path=None when no path exists. The UI times each algorithm, validates
the path, animates the search and the ship, and fills the comparison table.

Requires Python 3.8+ and pygame 2.
"""

from __future__ import annotations

import math
import random
import time
from collections import deque
from dataclasses import dataclass, field
from enum import IntEnum
from typing import Callable, Dict, List, Optional, Tuple

import pygame

Cell = Tuple[int, int]  # (col, row)

# --------------------------------------------------------------------------- #
# 1. Configuration
# --------------------------------------------------------------------------- #

GRID_COLS = 15
GRID_ROWS = 20
START: Cell = (1, 18)
GOAL: Cell = (13, 1)
DEFAULT_DEPTH_LIMIT = 40

DANGER_SHARE = 0.08   # share of cells that are dangerous water
ROUGH_SHARE = 0.20    # share of cells that are rough water

CELL = 30
GRID_X, GRID_Y = 20, 20
GRID_W, GRID_H = GRID_COLS * CELL, GRID_ROWS * CELL
SIDE_X = GRID_X + GRID_W + 20
SIDE_W = 300
WIN_W = SIDE_X + SIDE_W + 20
WIN_H = GRID_Y + GRID_H + 70

SHIP_SPEED = 3.4        # cells per second in calm water
EXPLORE_RATE = 160      # explored cells revealed per second


# --------------------------------------------------------------------------- #
# 2. Terrain
# --------------------------------------------------------------------------- #

class Terrain(IntEnum):
    CALM = 0
    ROUGH = 1
    DANGEROUS = 2
    ICEBERG = 3
    ISLAND = 4


STEP_COST: Dict[Terrain, float] = {
    Terrain.CALM: 1,
    Terrain.ROUGH: 3,
    Terrain.DANGEROUS: 8,
    Terrain.ICEBERG: math.inf,
    Terrain.ISLAND: math.inf,
}
BLOCKED = (Terrain.ICEBERG, Terrain.ISLAND)


# --------------------------------------------------------------------------- #
# 3. Environment (the "world": grid, terrain, costs, rules)
# --------------------------------------------------------------------------- #

class Environment:
    """The sea grid. Cells are (col, row) tuples; row 0 is the top."""

    DIRECTIONS = ((0, -1), (1, 0), (0, 1), (-1, 0))  # up, right, down, left

    def __init__(self, cols: int = GRID_COLS, rows: int = GRID_ROWS,
                 start: Cell = START, goal: Cell = GOAL,
                 seed: Optional[int] = None) -> None:
        self.cols = cols
        self.rows = rows
        self.start = start
        self.goal = goal
        self.depth_limit = DEFAULT_DEPTH_LIMIT
        self.seed = 0
        self.grid: List[List[Terrain]] = []
        self.generate(seed)

    # ---- queries used by algorithms and the UI ----------------------------- #

    def in_bounds(self, cell: Cell) -> bool:
        col, row = cell
        return 0 <= col < self.cols and 0 <= row < self.rows

    def terrain_at(self, cell: Cell) -> Terrain:
        col, row = cell
        return self.grid[row][col]

    def is_passable(self, cell: Cell) -> bool:
        return self.in_bounds(cell) and self.terrain_at(cell) not in BLOCKED

    def step_cost(self, cell: Cell) -> float:
        """Cost of moving INTO this cell (math.inf if it is blocked)."""
        return STEP_COST[self.terrain_at(cell)]

    def neighbors(self, cell: Cell) -> List[Cell]:
        """Passable 4-neighbours in the order up, right, down, left."""
        col, row = cell
        result = []
        for d_col, d_row in self.DIRECTIONS:
            nxt = (col + d_col, row + d_row)
            if self.is_passable(nxt):
                result.append(nxt)
        return result

    @staticmethod
    def manhattan(a: Cell, b: Cell) -> int:
        return abs(a[0] - b[0]) + abs(a[1] - b[1])

    def path_cost(self, path: List[Cell]) -> float:
        """Total cost of a path (the start cell itself is free)."""
        return sum(self.step_cost(cell) for cell in path[1:])

    def is_valid_path(self, path: Optional[List[Cell]]) -> bool:
        """Starts at start, ends at goal, one passable 4-neighbour step at a time."""
        if not path or path[0] != self.start or path[-1] != self.goal:
            return False
        for a, b in zip(path, path[1:]):
            if self.manhattan(a, b) != 1 or not self.is_passable(b):
                return False
        return True

    def to_ascii(self) -> str:
        """Debug view: . calm  ~ rough  ! dangerous  # iceberg  ^ island  S start  G goal."""
        symbols = {Terrain.CALM: ".", Terrain.ROUGH: "~", Terrain.DANGEROUS: "!",
                   Terrain.ICEBERG: "#", Terrain.ISLAND: "^"}
        lines = []
        for row in range(self.rows):
            line = ""
            for col in range(self.cols):
                if (col, row) == self.start:
                    line += "S"
                elif (col, row) == self.goal:
                    line += "G"
                else:
                    line += symbols[self.grid[row][col]]
            lines.append(line)
        return "\n".join(lines)

    # ---- map generation ---------------------------------------------------- #

    def generate(self, seed: Optional[int] = None) -> None:
        """Build a new random map. The same seed always gives the same map."""
        base = random.randrange(10 ** 6) if seed is None else seed
        self.seed = base
        for attempt in range(500):
            rng = random.Random(base * 1000 + attempt)
            self._fill(rng)
            if self._goal_reachable():
                return
        raise RuntimeError("Could not generate a solvable map. Try another seed.")

    def _dist_to_ends(self, cell: Cell) -> int:
        return min(self.manhattan(cell, self.start), self.manhattan(cell, self.goal))

    def _blur(self, field_: List[List[float]]) -> List[List[float]]:
        out = []
        for row in range(self.rows):
            out_row = []
            for col in range(self.cols):
                total, count = 0.0, 0
                for d_row in (-1, 0, 1):
                    for d_col in (-1, 0, 1):
                        r, c = row + d_row, col + d_col
                        if 0 <= r < self.rows and 0 <= c < self.cols:
                            total += field_[r][c]
                            count += 1
                out_row.append(total / count)
            out.append(out_row)
        return out

    def _place(self, terrain: Terrain, cell: Cell) -> bool:
        if not self.in_bounds(cell) or self.terrain_at(cell) in BLOCKED:
            return False
        if self._dist_to_ends(cell) <= 2:  # keep the ship and port free
            return False
        self.grid[cell[1]][cell[0]] = terrain
        return True

    def _fill(self, rng: random.Random) -> None:
        cols, rows = self.cols, self.rows

        # Smooth noise -> storm cores (dangerous) with rough rims around them.
        noise = [[rng.random() for _ in range(cols)] for _ in range(rows)]
        for _ in range(3):
            noise = self._blur(noise)
        values = sorted((v for line in noise for v in line), reverse=True)
        total = cols * rows
        danger_cut = values[int(total * DANGER_SHARE)]
        rough_cut = values[int(total * (DANGER_SHARE + ROUGH_SHARE))]

        self.grid = []
        for row in range(rows):
            line = []
            for col in range(cols):
                value = noise[row][col]
                if self._dist_to_ends((col, row)) <= 1:
                    line.append(Terrain.CALM)
                elif value >= danger_cut:
                    line.append(Terrain.DANGEROUS)
                elif value >= rough_cut:
                    line.append(Terrain.ROUGH)
                else:
                    line.append(Terrain.CALM)
            self.grid.append(line)

        # Iceberg clusters mostly in the northern half, plus a few loose ones.
        for _ in range(3):
            col = rng.randrange(cols)
            row = rng.randrange(2, max(3, rows // 2))
            self._place(Terrain.ICEBERG, (col, row))
            for d_col, d_row in self.DIRECTIONS:
                if rng.random() < 0.55:
                    self._place(Terrain.ICEBERG, (col + d_col, row + d_row))
            if rng.random() < 0.4:
                self._place(Terrain.ICEBERG, (col + 1, row + 1))
        for _ in range(3):
            self._place(Terrain.ICEBERG, (rng.randrange(cols), rng.randrange(rows)))

        # Only a couple of small islands.
        for _ in range(2):
            col, row = rng.randrange(cols), rng.randrange(rows)
            if self._place(Terrain.ISLAND, (col, row)):
                for d_col, d_row in self.DIRECTIONS:
                    if rng.random() < 0.45:
                        self._place(Terrain.ISLAND, (col + d_col, row + d_row))

    def _goal_reachable(self) -> bool:
        """Flood fill used only to make sure a generated map is solvable."""
        seen = {self.start}
        queue = deque([self.start])
        while queue:
            cell = queue.popleft()
            if cell == self.goal:
                return True
            for nxt in self.neighbors(cell):
                if nxt not in seen:
                    seen.add(nxt)
                    queue.append(nxt)
        return False


# --------------------------------------------------------------------------- #
# 4. Algorithm plug-in interface
# --------------------------------------------------------------------------- #

@dataclass
class SearchResult:
    """What an algorithm returns to the UI."""
    path: Optional[List[Cell]]                      # start -> goal, or None
    explored: List[Cell] = field(default_factory=list)  # cells in expansion order
    expanded: int = 0                               # total nodes expanded


AlgorithmFn = Callable[[Environment], SearchResult]

ALGORITHM_NAMES = ["BFS", "DFS", "DLS", "UCS", "A*", "Greedy", "IDS"]
ALGORITHMS: Dict[str, AlgorithmFn] = {}

DESCRIPTIONS = {
    "BFS": "BFS finds the fewest steps but ignores water cost.",
    "DFS": "DFS dives deep first. It finds a path quickly, but rarely a good one.",
    "DLS": "DLS is DFS with a depth cap. It fails if the port is farther than the limit.",
    "UCS": "UCS expands the cheapest total cost first, so its path is optimal.",
    "A*": "A* adds a distance estimate to UCS. Optimal cost with fewer nodes explored.",
    "Greedy": "Greedy follows the distance estimate only. Fast, but not always cheapest.",
    "IDS": "IDS repeats DLS with a growing limit. Fewest steps, low memory, many repeats.",
}


def register(name: str) -> Callable[[AlgorithmFn], AlgorithmFn]:
    """Decorator alternative to the ALGORITHMS dict in algorithms.py."""
    def decorator(fn: AlgorithmFn) -> AlgorithmFn:
        ALGORITHMS[name] = fn
        return fn
    return decorator


# --------------------------------------------------------------------------- #
# 5. UI (Pygame)
# --------------------------------------------------------------------------- #

class Color:
    BG = (17, 21, 28)
    PANEL = (28, 34, 45)
    PANEL_EDGE = (52, 60, 76)
    TEXT = (228, 231, 236)
    MUTED = (146, 153, 166)
    WARN = (240, 170, 60)
    GOOD = (80, 200, 120)
    BTN = (44, 52, 68)
    BTN_HOVER = (58, 68, 88)
    BTN_ACTIVE = (46, 120, 220)

    CALM = (133, 183, 235)
    ROUGH = (74, 101, 133)
    DANGER = (216, 90, 48)
    ICE = (255, 255, 255)
    ICE_SHADE = (205, 226, 244)
    ICE_EDGE = (150, 182, 210)
    ROCK = (95, 94, 90)
    TREE = (59, 109, 17)
    SHIP = (46, 158, 79)
    SHIP_LIGHT = (241, 239, 232)
    SHIP_DARK = (68, 68, 65)
    PORT = (227, 168, 28)
    PORT_TOWER = (240, 183, 47)
    PORT_DARK = (133, 79, 11)
    EXPLORED = (127, 119, 221, 115)
    PATH = (57, 211, 83)
    GRID_LINE = (12, 68, 124)


def fmt_ms(value: float) -> str:
    return "<0.01" if value < 0.01 else f"{value:.2f}"


def wrap_text(text: str, font: "pygame.font.Font", width: int) -> List[str]:
    lines, current = [], ""
    for word in text.split():
        trial = word if not current else current + " " + word
        if font.size(trial)[0] <= width:
            current = trial
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


class Button:
    def __init__(self, rect: Tuple[int, int, int, int], label: str,
                 on_click: Callable[[], None]) -> None:
        self.rect = pygame.Rect(rect)
        self.label = label
        self.on_click = on_click

    def draw(self, surface, font, *, active: bool = False, hover: bool = False,
             dim: bool = False) -> None:
        color = Color.BTN_ACTIVE if active else (Color.BTN_HOVER if hover else Color.BTN)
        pygame.draw.rect(surface, color, self.rect, border_radius=6)
        text = font.render(self.label, True, Color.MUTED if dim and not active else Color.TEXT)
        surface.blit(text, text.get_rect(center=self.rect.center))


class App:
    def __init__(self) -> None:
        pygame.init()
        pygame.display.set_caption("Ship Routing - environment")
        self.screen = pygame.display.set_mode((WIN_W, WIN_H))
        self.clock = pygame.time.Clock()
        name = "segoeui,helvetica,arial"
        self.font = pygame.font.SysFont(name, 15)
        self.font_small = pygame.font.SysFont(name, 13)
        self.font_title = pygame.font.SysFont(name, 24, bold=True)
        self.font_big = pygame.font.SysFont(name, 18, bold=True)

        self.env = Environment()
        self.selected = "A*"
        self.show_explored = True
        self.compare_rows: Optional[List[dict]] = None
        self.note = ""
        self.note_warn = False

        self.explored_tile = pygame.Surface((CELL - 2, CELL - 2), pygame.SRCALPHA)
        self.explored_tile.fill(Color.EXPLORED)

        self.build_ui()
        self.build_cache()
        self.reset_run()
        self.set_note(DESCRIPTIONS[self.selected])

    # ---- UI construction ---------------------------------------------------- #

    def build_ui(self) -> None:
        half = (SIDE_W - 8) // 2
        self.algo_buttons: Dict[str, Button] = {}
        for i, name in enumerate(ALGORITHM_NAMES):
            x = SIDE_X + (i % 2) * (half + 8)
            y = 104 + (i // 2) * 36
            self.algo_buttons[name] = Button((x, y, half, 28), name,
                                             lambda n=name: self.select(n))
        self.limit_minus = Button((SIDE_X + 176, 250, 28, 28), "-", lambda: self.change_limit(-5))
        self.limit_plus = Button((SIDE_X + 272, 250, 28, 28), "+", lambda: self.change_limit(5))

        third = (SIDE_W - 18) // 3
        self.action_buttons = [
            Button((SIDE_X, 292, third, 30), "Run", self.run_selected),
            Button((SIDE_X + third + 9, 292, third, 30), "Compare all", self.compare_all),
            Button((SIDE_X + 2 * (third + 9), 292, third, 30), "New map", self.new_map),
        ]
        self.explored_button = Button((SIDE_X, 332, SIDE_W, 28), "Show explored cells",
                                      self.toggle_explored)

    def build_cache(self) -> None:
        """Pre-compute the random look of icebergs and islands for the current map."""
        self.ice_shapes: Dict[Cell, Tuple[list, list]] = {}
        self.island_trees: Dict[Cell, Tuple[float, float]] = {}
        for row in range(self.env.rows):
            for col in range(self.env.cols):
                terrain = self.env.grid[row][col]
                rng = random.Random(self.env.seed * 7919 + col * 131 + row)
                if terrain == Terrain.ICEBERG:
                    points = []
                    for k in range(8):
                        angle = 2 * math.pi * k / 8 + rng.uniform(-0.2, 0.2)
                        radius = rng.uniform(0.28, 0.46)
                        points.append((math.cos(angle) * radius, math.sin(angle) * radius))
                    shade = [(0.0, 0.0)] + points[3:7]
                    self.ice_shapes[(col, row)] = (points, shade)
                elif terrain == Terrain.ISLAND:
                    self.island_trees[(col, row)] = (rng.uniform(-0.15, 0.15),
                                                     rng.uniform(-0.15, 0.15))

    # ---- state -------------------------------------------------------------- #

    def reset_run(self) -> None:
        self.phase = "idle"          # idle | search | sail | done | manual
        self.result: Optional[SearchResult] = None
        self.path: Optional[List[Cell]] = None
        self.explored: List[Cell] = []
        self.shown = 0
        self.phase_t = 0.0
        self.sail_t = 0.0
        self.seg_t = [0.0]
        self.total_t = 0.0
        self.end_status = "No path"
        self.manual_steps = 0
        self.manual_cost = 0
        self.stats = {"len": "-", "cost": "-", "nodes": "-", "ms": "-", "status": "Ready"}
        self.reset_ship()

    def reset_ship(self) -> None:
        col, row = self.env.start
        self.ship_pos = (float(col), float(row))
        self.ship_heading = -math.pi / 2

    def set_note(self, text: str, warn: bool = False) -> None:
        self.note = text
        self.note_warn = warn

    # ---- actions ------------------------------------------------------------ #

    def select(self, name: str) -> None:
        self.selected = name
        self.set_note(DESCRIPTIONS.get(name, ""))

    def change_limit(self, delta: int) -> None:
        self.env.depth_limit = max(1, min(300, self.env.depth_limit + delta))

    def toggle_explored(self) -> None:
        self.show_explored = not self.show_explored

    def new_map(self) -> None:
        self.env.generate()
        self.build_cache()
        self.compare_rows = None
        self.reset_run()
        self.set_note("New map generated. " + DESCRIPTIONS.get(self.selected, ""))

    def execute(self, fn: AlgorithmFn, reps: int = 5) -> Tuple[SearchResult, float]:
        """Run an algorithm once for its result, then time it over a few runs."""
        result = fn(self.env)
        start = time.perf_counter()
        for _ in range(reps):
            fn(self.env)
        elapsed_ms = (time.perf_counter() - start) / reps * 1000
        return result, elapsed_ms

    def run_selected(self) -> None:
        name = self.selected
        fn = ALGORITHMS.get(name)
        self.compare_rows = None
        self.reset_run()
        if fn is None:
            self.stats["status"] = "Not implemented"
            self.set_note(f'No algorithm registered for "{name}". Add it to algorithms.py '
                          "(see the notes at the top of this file). Arrow keys sail by hand.",
                          warn=True)
            return
        try:
            result, ms = self.execute(fn)
        except Exception as exc:  # show the error instead of crashing the UI
            self.stats["status"] = "Error"
            self.set_note(f"{name} raised {type(exc).__name__}: {exc}", warn=True)
            return
        self.apply_result(name, result, ms)

    def apply_result(self, name: str, result: SearchResult, ms: float) -> None:
        env = self.env
        valid = env.is_valid_path(result.path)
        self.result = result
        self.explored = list(result.explored)
        self.path = list(result.path) if valid else None
        self.end_status = "No path"
        if result.path is not None and not valid:
            self.end_status = "Invalid path"

        self.stats.update(nodes=result.expanded, ms=fmt_ms(ms), status="Searching")
        if valid:
            self.stats.update(len=len(result.path) - 1, cost=env.path_cost(result.path))
            self.seg_t = [0.0]
            for cell in result.path[1:]:
                self.seg_t.append(self.seg_t[-1] + math.sqrt(env.step_cost(cell)) / SHIP_SPEED)
            self.total_t = self.seg_t[-1]
            self.set_note(DESCRIPTIONS.get(name, ""))
        elif result.path is None:
            suffix = f" within the depth limit ({env.depth_limit})" if name == "DLS" else ""
            self.set_note(f"{name} found no path{suffix}.", warn=True)
        else:
            self.set_note("The returned path is not valid. It must start at the ship, end at "
                          "the port, and move one passable cell at a time.", warn=True)
        self.phase = "search"

    def compare_all(self) -> None:
        env = self.env
        names = ALGORITHM_NAMES + [n for n in ALGORITHMS if n not in ALGORITHM_NAMES]
        rows: List[dict] = []
        any_implemented = False
        for name in names:
            fn = ALGORITHMS.get(name)
            if fn is None:
                rows.append({"name": name, "impl": False})
                continue
            any_implemented = True
            try:
                result, ms = self.execute(fn)
            except Exception as exc:
                rows.append({"name": name, "impl": True, "ok": False, "error": type(exc).__name__})
                continue
            ok = env.is_valid_path(result.path)
            rows.append({
                "name": name, "impl": True, "ok": ok, "nodes": result.expanded, "ms": ms,
                "len": len(result.path) - 1 if ok else None,
                "cost": env.path_cost(result.path) if ok else None,
            })
        if not any_implemented:
            self.set_note("Nothing to compare yet: no algorithms are registered.", warn=True)
            return
        self.compare_rows = rows

    def manual_move(self, d_col: int, d_row: int) -> None:
        if self.phase not in ("idle", "manual"):
            return
        col, row = round(self.ship_pos[0]), round(self.ship_pos[1])
        nxt = (col + d_col, row + d_row)
        self.ship_heading = math.atan2(d_row, d_col)
        if not self.env.is_passable(nxt):
            self.set_note("Blocked: icebergs, islands and the map edge can't be crossed.", warn=True)
            return
        self.ship_pos = (float(nxt[0]), float(nxt[1]))
        self.phase = "manual"
        self.manual_steps += 1
        self.manual_cost += self.env.step_cost(nxt)
        self.stats.update(len=self.manual_steps, cost=self.manual_cost,
                          nodes="-", ms="-", status="Manual")
        if nxt == self.env.goal:
            self.stats["status"] = "Arrived"
            self.set_note("You reached the port!")
        else:
            self.set_note("Sailing by hand. Press Run to let an algorithm take over.")

    # ---- events and update ---------------------------------------------------- #

    def on_click(self, pos: Tuple[int, int]) -> None:
        if self.compare_rows is not None:
            self.compare_rows = None
            return
        widgets = list(self.algo_buttons.values()) + self.action_buttons + \
            [self.explored_button, self.limit_minus, self.limit_plus]
        for button in widgets:
            if button.rect.collidepoint(pos):
                button.on_click()
                return

    def on_key(self, key: int) -> bool:
        moves = {
            pygame.K_UP: (0, -1), pygame.K_w: (0, -1),
            pygame.K_RIGHT: (1, 0), pygame.K_d: (1, 0),
            pygame.K_DOWN: (0, 1), pygame.K_s: (0, 1),
            pygame.K_LEFT: (-1, 0), pygame.K_a: (-1, 0),
        }
        if key in moves:
            self.manual_move(*moves[key])
        elif key == pygame.K_ESCAPE:
            self.compare_rows = None
        elif key == pygame.K_r:
            self.run_selected()
        elif key == pygame.K_n:
            self.new_map()
        elif key == pygame.K_c:
            self.compare_all()
        elif key == pygame.K_q:
            return False
        return True

    def update(self, dt: float) -> None:
        if self.phase == "search":
            self.phase_t += dt
            self.shown = min(len(self.explored), int(self.phase_t * EXPLORE_RATE))
            if self.shown >= len(self.explored):
                if self.path and len(self.path) > 1:
                    self.phase = "sail"
                    self.stats["status"] = "Sailing"
                else:
                    self.phase = "done"
                    self.stats["status"] = self.end_status if not self.path else "Arrived"
        elif self.phase == "sail":
            self.sail_t = min(self.total_t, self.sail_t + dt)
            i = 1
            while i < len(self.seg_t) - 1 and self.seg_t[i] < self.sail_t:
                i += 1
            a, b = self.path[i - 1], self.path[i]
            span = (self.seg_t[i] - self.seg_t[i - 1]) or 1.0
            f = (self.sail_t - self.seg_t[i - 1]) / span
            self.ship_pos = (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
            target = math.atan2(b[1] - a[1], b[0] - a[0])
            diff = (target - self.ship_heading + math.pi) % (2 * math.pi) - math.pi
            self.ship_heading += diff * min(1.0, dt * 8)
            if self.sail_t >= self.total_t:
                self.phase = "done"
                self.stats["status"] = "Arrived"

    # ---- drawing helpers -------------------------------------------------------- #

    def text(self, value: str, pos: Tuple[int, int], font, color=Color.TEXT,
             anchor: str = "left") -> None:
        surface = font.render(str(value), True, color)
        rect = surface.get_rect()
        if anchor == "right":
            rect.topright = pos
        elif anchor == "center":
            rect.midtop = pos
        else:
            rect.topleft = pos
        self.screen.blit(surface, rect)

    @staticmethod
    def cell_rect(cell: Cell) -> "pygame.Rect":
        return pygame.Rect(GRID_X + cell[0] * CELL, GRID_Y + cell[1] * CELL, CELL, CELL)

    @staticmethod
    def cell_center(col: float, row: float) -> Tuple[float, float]:
        return GRID_X + (col + 0.5) * CELL, GRID_Y + (row + 0.5) * CELL

    @staticmethod
    def transform(points, cx: float, cy: float, angle: float, scale: float = CELL):
        cos_a, sin_a = math.cos(angle), math.sin(angle)
        return [(cx + (x * cos_a - y * sin_a) * scale, cy + (x * sin_a + y * cos_a) * scale)
                for x, y in points]

    # ---- drawing ------------------------------------------------------------------ #

    def draw(self) -> None:
        t = pygame.time.get_ticks() / 1000.0
        self.screen.fill(Color.BG)
        self.draw_grid(t)
        self.draw_sidebar(pygame.mouse.get_pos())
        self.draw_note()
        if self.compare_rows is not None:
            self.draw_compare()

    def draw_grid(self, t: float) -> None:
        env, screen = self.env, self.screen
        for row in range(env.rows):
            for col in range(env.cols):
                terrain = env.grid[row][col]
                rect = self.cell_rect((col, row))
                color = Color.CALM
                if terrain == Terrain.ROUGH:
                    color = Color.ROUGH
                elif terrain == Terrain.DANGEROUS:
                    k = 0.5 + 0.5 * math.sin(t * 3 + col + row)
                    color = tuple(int(a + (b - a) * 0.35 * k)
                                  for a, b in zip(Color.DANGER, (255, 150, 80)))
                pygame.draw.rect(screen, color, rect)
                if terrain in (Terrain.ROUGH, Terrain.DANGEROUS):
                    self.draw_waves(rect, t, col * 0.7 + row * 0.9, terrain)
                pygame.draw.rect(screen, Color.GRID_LINE, rect, 1)

        pygame.draw.rect(screen, Color.SHIP, self.cell_rect(env.start).inflate(-4, -4), 3)
        self.draw_port()

        for row in range(env.rows):
            for col in range(env.cols):
                terrain = env.grid[row][col]
                if terrain == Terrain.ICEBERG:
                    self.draw_iceberg((col, row))
                elif terrain == Terrain.ISLAND:
                    self.draw_island((col, row))

        if self.show_explored:
            for cell in self.explored[:self.shown]:
                rect = self.cell_rect(cell)
                screen.blit(self.explored_tile, (rect.x + 1, rect.y + 1))

        if self.path and self.phase in ("sail", "done"):
            centers = [self.cell_center(*cell) for cell in self.path]
            if len(centers) > 1:
                pygame.draw.lines(screen, Color.PATH, False, centers, 2)
            for center in centers:
                pygame.draw.circle(screen, Color.PATH, center, 3)

        self.draw_ship(t)
        pygame.draw.rect(screen, Color.PANEL_EDGE,
                         pygame.Rect(GRID_X, GRID_Y, GRID_W, GRID_H), 2)

    def draw_waves(self, rect, t: float, phase: float, terrain: Terrain) -> None:
        rough = terrain == Terrain.ROUGH
        amp = 2.0 if rough else 3.2
        color = (120, 150, 185) if rough else (255, 190, 130)
        for i in range(2):
            y = rect.y + CELL * (0.32 + 0.3 * i)
            points = [(x, y + amp * math.sin(t * 2.2 + x * 0.35 + phase + i))
                      for x in range(rect.x + 4, rect.right - 3, 3)]
            pygame.draw.lines(self.screen, color, False, points, 1)

    def draw_iceberg(self, cell: Cell) -> None:
        cx, cy = self.cell_center(*cell)
        points, shade = self.ice_shapes[cell]
        pygame.draw.polygon(self.screen, Color.ICE, self.transform(points, cx, cy, 0))
        pygame.draw.polygon(self.screen, Color.ICE_SHADE, self.transform(shade, cx, cy, 0))
        pygame.draw.polygon(self.screen, Color.ICE_EDGE, self.transform(points, cx, cy, 0), 1)

    def draw_island(self, cell: Cell) -> None:
        rect = self.cell_rect(cell).inflate(-2, -2)
        pygame.draw.rect(self.screen, Color.ROCK, rect, border_radius=6)
        cx, cy = self.cell_center(*cell)
        dx, dy = self.island_trees[cell]
        pygame.draw.circle(self.screen, Color.TREE, (cx + dx * CELL, cy + dy * CELL), 6)

    def draw_port(self) -> None:
        rect = self.cell_rect(self.env.goal).inflate(-6, -6)
        pygame.draw.rect(self.screen, Color.PORT, rect, border_radius=4)
        cx, cy = rect.center
        tower = pygame.Rect(0, 0, 8, 14)
        tower.center = (cx, cy + 1)
        pygame.draw.rect(self.screen, Color.PORT_TOWER, tower)
        pygame.draw.polygon(self.screen, Color.PORT_DARK,
                            [(cx - 6, cy - 6), (cx + 6, cy - 6), (cx, cy - 13)])
        pygame.draw.circle(self.screen, (255, 240, 170), (cx, cy - 3), 2)

    def draw_ship(self, t: float) -> None:
        col, row = self.ship_pos
        terrain = self.env.terrain_at((round(col), round(row)))
        bob = {Terrain.ROUGH: 1.5, Terrain.DANGEROUS: 3.0}.get(terrain, 0.5)
        cx, cy = self.cell_center(col, row)
        cy += math.sin(t * 3.0) * bob
        angle = self.ship_heading

        stern = [(-0.62, -0.2), (-1.15, 0.0), (-0.62, 0.2)]  # little wake
        pygame.draw.lines(self.screen, (232, 242, 255), False,
                          self.transform(stern, cx, cy, angle), 1)
        hull = [(0.78, 0.0), (0.3, 0.27), (-0.6, 0.27), (-0.6, -0.27), (0.3, -0.27)]
        pygame.draw.polygon(self.screen, Color.SHIP, self.transform(hull, cx, cy, angle))
        pygame.draw.polygon(self.screen, (28, 100, 52), self.transform(hull, cx, cy, angle), 1)
        cabin = [(-0.38, 0.15), (0.08, 0.15), (0.08, -0.15), (-0.38, -0.15)]
        pygame.draw.polygon(self.screen, Color.SHIP_LIGHT, self.transform(cabin, cx, cy, angle))
        funnel = self.transform([(-0.15, 0.0)], cx, cy, angle)[0]
        pygame.draw.circle(self.screen, Color.SHIP_DARK, funnel, 3)

    def draw_sidebar(self, mouse: Tuple[int, int]) -> None:
        env = self.env
        self.text("Ship Routing", (SIDE_X, GRID_Y - 2), self.font_title)
        self.text(f"{env.cols} x {env.rows} sea grid  |  seed {env.seed}",
                  (SIDE_X, GRID_Y + 30), self.font_small, Color.MUTED)

        self.text("Algorithm", (SIDE_X, 82), self.font_small, Color.MUTED)
        for name, button in self.algo_buttons.items():
            button.draw(self.screen, self.font, active=name == self.selected,
                        hover=button.rect.collidepoint(mouse), dim=name not in ALGORITHMS)

        self.text("DLS depth limit", (SIDE_X, 256), self.font_small, Color.MUTED)
        for button in (self.limit_minus, self.limit_plus):
            button.draw(self.screen, self.font, hover=button.rect.collidepoint(mouse))
        self.text(env.depth_limit, (SIDE_X + 240, 256), self.font, anchor="center")

        for button in self.action_buttons:
            button.draw(self.screen, self.font, hover=button.rect.collidepoint(mouse))
        self.explored_button.label = ("Hide explored cells" if self.show_explored
                                      else "Show explored cells")
        self.explored_button.draw(self.screen, self.font_small,
                                  hover=self.explored_button.rect.collidepoint(mouse))

        panel = pygame.Rect(SIDE_X, 374, SIDE_W, 140)
        pygame.draw.rect(self.screen, Color.PANEL, panel, border_radius=8)
        pygame.draw.rect(self.screen, Color.PANEL_EDGE, panel, 1, border_radius=8)
        rows = [("Path length", self.stats["len"]), ("Total cost", self.stats["cost"]),
                ("Nodes explored", self.stats["nodes"]), ("Time (ms)", self.stats["ms"]),
                ("Status", self.stats["status"])]
        for i, (label, value) in enumerate(rows):
            y = panel.y + 12 + i * 24
            self.text(label, (panel.x + 14, y), self.font, Color.MUTED)
            self.text(value, (panel.right - 14, y), self.font_big if label != "Status" else self.font,
                      Color.TEXT, anchor="right")

        legend = [
            (Color.CALM, "0  Calm, cost 1"), (Color.ROUGH, "1  Rough, cost 3"),
            (Color.DANGER, "2  Danger, cost 8"), (Color.ICE, "3  Iceberg, blocked"),
            (Color.ROCK, "4  Island, blocked"), (Color.SHIP, "Ship"),
            (Color.PORT, "Port (goal)"), (Color.EXPLORED[:3], "Explored cells"),
        ]
        for i, (color, label) in enumerate(legend):
            x = SIDE_X + (i // 4) * 150
            y = 530 + (i % 4) * 22
            pygame.draw.rect(self.screen, color, pygame.Rect(x, y + 2, 12, 12), border_radius=2)
            self.text(label, (x + 18, y), self.font_small, Color.MUTED)

    def draw_note(self) -> None:
        color = Color.WARN if self.note_warn else Color.MUTED
        lines = wrap_text(self.note, self.font_small, WIN_W - 2 * GRID_X)
        for i, line in enumerate(lines[:3]):
            self.text(line, (GRID_X, GRID_Y + GRID_H + 14 + i * 18), self.font_small, color)

    def draw_compare(self) -> None:
        rows = self.compare_rows or []
        panel = pygame.Rect(GRID_X + 5, GRID_Y + 110, GRID_W - 10, 330)
        pygame.draw.rect(self.screen, Color.PANEL, panel, border_radius=10)
        pygame.draw.rect(self.screen, Color.PANEL_EDGE, panel, 1, border_radius=10)
        self.text("Algorithm comparison", (panel.x + 14, panel.y + 12), self.font_big)

        edges = {"len": panel.x + 168, "cost": panel.x + 244, "nodes": panel.x + 350,
                 "ms": panel.right - 14}
        header_y = panel.y + 46
        self.text("Algorithm", (panel.x + 14, header_y), self.font_small, Color.MUTED)
        for key, label in (("len", "Path length"), ("cost", "Total cost"),
                           ("nodes", "Nodes explored"), ("ms", "Time (ms)")):
            self.text(label, (edges[key], header_y), self.font_small, Color.MUTED, anchor="right")
        pygame.draw.line(self.screen, Color.PANEL_EDGE,
                         (panel.x + 10, header_y + 22), (panel.right - 10, header_y + 22))

        ok_rows = [r for r in rows if r.get("ok")]
        best = {k: min(r[k] for r in ok_rows) for k in ("len", "cost", "nodes", "ms")} \
            if ok_rows else {}
        for i, row in enumerate(rows):
            y = header_y + 30 + i * 28
            self.text(row["name"], (panel.x + 14, y), self.font)
            if not row.get("impl"):
                self.text("not implemented", (panel.right - 14, y), self.font_small,
                          Color.MUTED, anchor="right")
                continue
            if row.get("error"):
                self.text(row["error"], (panel.right - 14, y), self.font_small,
                          Color.WARN, anchor="right")
                continue
            for key in ("len", "cost", "nodes", "ms"):
                value = row.get(key)
                if value is None:
                    shown, color = "-", Color.MUTED
                else:
                    shown = fmt_ms(value) if key == "ms" else (
                        f"{value:g}" if isinstance(value, float) else str(value))
                    color = Color.GOOD if row.get("ok") and value == best.get(key) else Color.TEXT
                self.text(shown, (edges[key], y), self.font, color, anchor="right")
        self.text("Best value per column in green. Click anywhere or press Esc to close.",
                  (panel.x + 14, panel.bottom - 24), self.font_small, Color.MUTED)

    # ---- main loop ---------------------------------------------------------------- #

    def run(self) -> None:
        running = True
        while running:
            dt = self.clock.tick(60) / 1000.0
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    running = self.on_key(event.key) and running
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    self.on_click(event.pos)
            self.update(dt)
            self.draw()
            pygame.display.flip()
        pygame.quit()


# --------------------------------------------------------------------------- #
# 6. Entry point
# --------------------------------------------------------------------------- #

def main() -> None:
    try:
        import algorithms  # optional: your search algorithms live here
    except ModuleNotFoundError as exc:
        if exc.name != "algorithms":
            raise
    else:
        ALGORITHMS.update(getattr(algorithms, "ALGORITHMS", {}))
    App().run()


if __name__ == "__main__":
    main()