"""Multi-ship mode. Put next to ship_env.py and run:  python multi_ship.py

Pick a ship (1-4), pick its algorithm, left-click = start, right-click = port.
Set sail : every captain plans alone with the chosen algorithm (crashes possible).
Safe plan: the ships coordinate (time-aware search, ships may wait).
"""
import copy
import heapq
import itertools
import math
import os

import pygame

from ship_env import (ALGORITHM_NAMES, ALGORITHMS, CELL, GRID_H, GRID_W, GRID_X,
                      GRID_Y, SIDE_W, SIDE_X, STEP_COST, App, Button, Color, Terrain)

def load_font(filename, size):
    """Load the Windows font file directly (SysFont may pick a thin variant)."""
    path = os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts", filename)
    if os.path.exists(path):
        return pygame.font.Font(path, size)
    return pygame.font.SysFont("arial", size, bold=filename != "segoeui.ttf")


TICKS = {Terrain.CALM: 1, Terrain.ROUGH: 2, Terrain.DANGEROUS: 3}  # time per move
TICKS_PER_SEC = 4
SHIP_COLORS = [(46, 190, 90), (235, 80, 170), (250, 220, 60), (150, 100, 240)]
DEFAULTS = [((1, 18), (13, 1), "A*"), ((13, 18), (1, 1), "UCS"),
            ((1, 1), (13, 18), "BFS"), ((1, 10), (13, 10), "Greedy")]


def at(line, k):
    """Cell of a ship at tick k (it stays anchored after its last move)."""
    return line[min(k, len(line) - 1)]


def timeline(env, path):
    line = [path[0]]
    for cell in path[1:]:
        line += [cell] * TICKS[env.terrain_at(cell)]
    return line


def first_crash(lines):
    """(tick, ship_a, ship_b, cell) of the first collision, or None."""
    for k in range(max(map(len, lines))):
        for i, j in itertools.combinations(range(len(lines)), 2):
            a, b = lines[i], lines[j]
            swapped = k and at(a, k) == at(b, k - 1) and at(b, k) == at(a, k - 1)
            if at(a, k) == at(b, k) or swapped:
                return k, i, j, at(a, k)
    return None


def plan_around(env, start, goal, others):
    """Cheapest (cost, time, steps) path through space-time that avoids `others`."""
    horizon = max([len(o) for o in others], default=0)
    limit = horizon + env.cols * env.rows
    queue = [(0, 0, 0, start, [start], [start])]
    seen = set()
    while queue:
        cost, t, steps, cell, path, line = heapq.heappop(queue)
        if cell == goal and all(at(o, k) != goal for o in others
                                for k in range(t, len(o) + 1)):
            return path, line
        key = (cell, min(t, horizon))
        if key in seen or t > limit:
            continue
        seen.add(key)
        for nxt in env.neighbors(cell) + [cell]:
            moving = nxt != cell
            d = TICKS[env.terrain_at(nxt)] if moving else 1
            hit = any(at(o, k) == nxt for o in others for k in range(t + 1, t + d + 1))
            swap = any(at(o, t + 1) == cell and at(o, t) == nxt for o in others)
            if hit or (moving and swap):
                continue
            heapq.heappush(queue, (
                cost + (STEP_COST[env.terrain_at(nxt)] if moving else 0), t + d,
                steps + moving, nxt, path + [nxt] if moving else path, line + [nxt] * d))
    return None


class MultiApp(App):
    def __init__(self):
        self.ships = []
        self.current = 0
        super().__init__()
        pygame.display.set_caption("Ship Routing - multi ship")
        self.huge = load_font("seguibl.ttf", 34)
        self.font_title = load_font("segoeuib.ttf", 26)
        self.font_big = load_font("segoeuib.ttf", 16)
        self.font = load_font("seguisb.ttf", 15)
        self.font_small = load_font("segoeui.ttf", 13)
        for _ in range(3):
            self.add_ship()
        self.current = 0
        self.env.start = self.ships[0]["start"]
        self.set_note("Pick a ship, give it an algorithm. Left-click: start. Right-click: port.")

    # ---- setup ---------------------------------------------------------------
    def build_ui(self):
        self.buttons = []
        quarter, half, third = (SIDE_W - 18) // 4, (SIDE_W - 8) // 2, (SIDE_W - 16) // 3

        def add(x, y, w, label, fn, key=None):
            self.buttons.append((Button((SIDE_X + x, y, w, 28), label, fn), key))

        for i in range(4):
            add(i * (quarter + 6), 78, quarter, f"Ship {i + 1}",
                lambda i=i: self.pick(i), ("ship", i))
        add(0, 112, half, "+ Add ship", self.add_ship)
        add(half + 8, 112, half, "- Remove ship", self.remove_ship)
        names = [n for n in ALGORITHM_NAMES if n in ALGORITHMS]
        for i, name in enumerate(names):
            add((i % 2) * (half + 8), 170 + (i // 2) * 34, half, name,
                lambda n=name: self.set_algo(n), ("algo", name))
        self.depth_y = 174 + (len(names) + 1) // 2 * 34
        add(196, self.depth_y, 28, "-", lambda: self.change_limit(-5))
        add(272, self.depth_y, 28, "+", lambda: self.change_limit(5))
        for i, (label, fn) in enumerate((("Set sail", self.sail),
                                         ("Safe plan", self.safe_plan),
                                         ("New map", self.new_map))):
            add(i * (third + 8), self.depth_y + 40, third, label, fn)

    def reset_run(self):
        self.lines, self.paths, self.report = [], [], []
        self.clock_t, self.crash, self.phase = 0.0, None, "idle"
        self.explored, self.shown, self.path, self.safe = [], 0, None, False  # used by App.draw_grid

    def free_cell(self, wanted, taken):
        cells = [(c, r) for r in range(self.env.rows) for c in range(self.env.cols)
                 if self.env.is_passable((c, r)) and (c, r) not in taken]
        return min(cells, key=lambda c: self.env.manhattan(c, wanted))

    def add_ship(self):
        if len(self.ships) == 4:
            return
        start, goal, algo = DEFAULTS[len(self.ships)]
        start = self.free_cell(start, [s["start"] for s in self.ships])
        goal = self.free_cell(goal, [s["goal"] for s in self.ships])
        self.ships.append({"start": start, "goal": goal, "algo": algo})
        self.pick(len(self.ships) - 1)

    def remove_ship(self):
        if len(self.ships) > 2:
            self.ships.pop(self.current)
            self.pick(0)

    def pick(self, i):
        if i < len(self.ships):
            self.current = i
            self.env.start = self.ships[i]["start"]  # outlined on the grid
            self.reset_run()

    def set_algo(self, name):
        self.ships[self.current]["algo"] = name
        self.reset_run()
        self.set_note(f"Ship {self.current + 1} now uses {name}.")

    def new_map(self):
        self.env.start, self.env.goal = DEFAULTS[0][:2]
        self.env.generate()
        self.build_cache()
        taken_s, taken_g = [], []
        for ship in self.ships:
            ship["start"] = self.free_cell(ship["start"], taken_s)
            ship["goal"] = self.free_cell(ship["goal"], taken_g)
            taken_s.append(ship["start"])
            taken_g.append(ship["goal"])
        self.pick(self.current)

    # ---- planning ------------------------------------------------------------
    def view_for(self, ship):
        env = copy.copy(self.env)
        env.start, env.goal = ship["start"], ship["goal"]
        return env

    def sail(self):
        self.reset_run()
        problems = []
        for n, ship in enumerate(self.ships, 1):
            env = self.view_for(ship)
            try:
                path = ALGORITHMS[ship["algo"]](env).path
            except Exception as exc:
                path = None
                problems.append(f"Ship {n}: {ship['algo']} failed ({type(exc).__name__}).")
            if not env.is_valid_path(path):
                path = None
                problems.append(f"Ship {n} found no valid path and stays anchored.")
            self.paths.append(path or [env.start])
            self.report.append(path is not None)
        self.lines = [timeline(self.env, p) for p in self.paths]
        self.crash = first_crash(self.lines)
        self.phase = "run"
        self.set_note(" ".join(problems) or "Sailing...", warn=bool(problems))

    def safe_plan(self):
        """Try every priority order and keep the best crash-free fleet plan."""
        self.reset_run()
        best = None
        for order in itertools.permutations(range(len(self.ships))):
            done = {}
            for i in order:
                # ships not planned yet are not obstacles; the final check covers them
                found = plan_around(self.view_for(self.ships[i]), self.ships[i]["start"],
                                    self.ships[i]["goal"], [d[1] for d in done.values()])
                if not found:
                    break
                done[i] = found
            if len(done) < len(self.ships):
                continue
            paths = [done[i][0] for i in range(len(self.ships))]
            lines = [done[i][1] for i in range(len(self.ships))]
            if first_crash(lines):
                continue
            score = (sum(self.env.path_cost(p) for p in paths), max(map(len, lines)),
                     sum(map(len, paths)))
            if best is None or score < best[0]:
                best = (score, paths, lines)
        if best is None:
            self.set_note("No safe plan found. Move a start or a port.", warn=True)
            return
        _, self.paths, self.lines = best
        self.report, self.safe = [True] * len(self.ships), True
        self.phase = "run"
        self.set_note("Safe plan: the captains are talking to each other.")

    # ---- events --------------------------------------------------------------
    def on_click(self, pos, right=False):
        if self.phase == "jack":
            self.reset_run()
            self.set_note("Change an algorithm, start or port, or press Safe plan.")
            return
        for button, _ in self.buttons:
            if not right and button.rect.collidepoint(pos):
                button.on_click()
                return
        cell = ((pos[0] - GRID_X) // CELL, (pos[1] - GRID_Y) // CELL)
        if not self.env.is_passable(cell):
            return
        key = "goal" if right else "start"
        if any(s[key] == cell for i, s in enumerate(self.ships) if i != self.current):
            self.set_note("Another ship already uses that cell.", warn=True)
            return
        self.ships[self.current][key] = cell
        self.pick(self.current)

    def update(self, dt):
        if self.phase != "run":
            return
        self.clock_t += dt * TICKS_PER_SEC
        if self.crash and self.clock_t >= self.crash[0]:
            self.clock_t, self.phase = self.crash[0], "jack"
        elif self.clock_t >= max(map(len, self.lines)) - 1:
            self.phase = "done"
            if all(self.report):
                self.set_note("All ships reached port. Jack lives!")

    # ---- drawing -------------------------------------------------------------
    def draw_port(self):
        pass  # ports are drawn with the ships

    def draw_ship(self, t):
        k = int(self.clock_t)
        fleet = []
        for i, ship in enumerate(self.ships):
            color = SHIP_COLORS[i]
            if i < len(self.paths) and len(self.paths[i]) > 1:
                shift = (i - 1.5) * 3
                points = [(x + shift, y + shift) for x, y in
                          (self.cell_center(*c) for c in self.paths[i])]
                pygame.draw.lines(self.screen, color, False, points, 2)
            port = self.cell_rect(ship["goal"]).inflate(-4, -4)
            pygame.draw.rect(self.screen, color, port, 3, border_radius=5)
            self.text(i + 1, (port.centerx, port.y + 2), self.font, color, "center")
            col, row, angle = *ship["start"], -math.pi / 2
            if i < len(self.lines):
                line = self.lines[i]
                a, b, f = at(line, k), at(line, k + 1), self.clock_t - k
                col, row = a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f
                for n in range(min(k + 1, len(line) - 1), 0, -1):  # last heading
                    p, q = line[n - 1], line[n]
                    if p != q:
                        angle = math.atan2(q[1] - p[1], q[0] - p[0])
                        break
            fleet.append((row, col, angle, i))
        for row, col, angle, i in sorted(fleet):  # nearer ships are drawn last
            self.ship_3d(col, row, angle, i, t)

    def ship_3d(self, col, row, angle, i, t):
        color = SHIP_COLORS[i]
        dark = tuple(c * 2 // 5 for c in color)
        cx, cy = self.cell_center(col, row)
        cy += 3 + math.sin(t * 3 + i) * 1.2

        def shape(points, lift, fill, width=0, dx=0):
            pygame.draw.polygon(self.screen, fill,
                                self.transform(points, cx + dx, cy - lift, angle), width)

        hull = [(0.8, 0), (0.42, 0.26), (-0.5, 0.27), (-0.66, 0.14),
                (-0.66, -0.14), (-0.5, -0.27), (0.42, -0.26)]
        cabin = [(0.24, 0.15), (-0.45, 0.15), (-0.45, -0.15), (0.24, -0.15)]
        wake = [(-0.7, -0.22), (-1.2, 0), (-0.7, 0.22)]
        pygame.draw.lines(self.screen, (232, 242, 255), False,
                          self.transform(wake, cx, cy, angle), 2)
        shape(hull, -4, (8, 25, 48), dx=4)        # shadow on the water
        for lift in range(8):                     # stacked layers make the sides
            shape(hull, lift, (150, 45, 40) if lift < 3 else dark)
        shape(hull, 8, color)                     # deck
        shape(hull, 8, (240, 244, 250), 1)
        for lift in range(9, 14):
            shape(cabin, lift, (170, 176, 188))
        shape(cabin, 14, (245, 244, 238))
        funnels = self.transform([(-0.28, 0), (0.06, 0)], cx, cy - 14, angle)
        for x, y in sorted(funnels, key=lambda p: p[1]):
            pygame.draw.line(self.screen, (232, 150, 50), (x, y), (x, y - 8), 6)
            pygame.draw.circle(self.screen, (30, 30, 34), (x, y - 8), 3)
        badge = (cx, cy - 34)
        pygame.draw.circle(self.screen, color, badge, 8)
        self.text(i + 1, (badge[0], badge[1] - 9), self.font_small, Color.BG, "center")

    def draw_sidebar(self, mouse):
        self.text("Fleet Routing", (SIDE_X, GRID_Y - 6), self.font_title)
        self.text(f"seed {self.env.seed}  \u00b7  {len(self.ships)} ships",
                  (SIDE_X, GRID_Y + 30), self.font_small, Color.MUTED)
        self.text("ALGORITHM FOR SELECTED SHIP", (SIDE_X, 146), self.font_small, Color.MUTED)
        y = self.depth_y + 5
        self.text("DLS depth limit", (SIDE_X, y), self.font_small, Color.MUTED)
        self.text(self.env.depth_limit, (SIDE_X + 248, y - 1), self.font, anchor="center")
        me = self.ships[self.current]
        for button, key in self.buttons:
            active = key in (("ship", self.current), ("algo", me["algo"]))
            button.draw(self.screen, self.font, active=active,
                        hover=button.rect.collidepoint(mouse))

        top = self.depth_y + 84
        edges = (SIDE_X + 180, SIDE_X + 240, SIDE_X + SIDE_W)
        self.text("SHIP", (SIDE_X, top), self.font_small, Color.MUTED)
        for edge, label in zip(edges, ("COST", "TIME", "STEPS")):
            self.text(label, (edge, top), self.font_small, Color.MUTED, "right")
        for i, ship in enumerate(self.ships):
            y = top + 24 + i * 44
            pygame.draw.line(self.screen, Color.PANEL_EDGE, (SIDE_X, y - 3),
                             (SIDE_X + SIDE_W, y - 3))
            pygame.draw.circle(self.screen, SHIP_COLORS[i], (SIDE_X + 6, y + 12), 6)
            self.text(f"Ship {i + 1}", (SIDE_X + 20, y + 1), self.font_big)
            self.text("Safe plan" if self.safe else ship["algo"], (SIDE_X + 20, y + 21),
                      self.font_small, Color.MUTED)
            values = ("-", "-", "-")
            if i < len(self.paths) and self.report[i]:
                p = self.paths[i]
                values = (f"{self.env.path_cost(p):g}", len(self.lines[i]) - 1, len(p) - 1)
            elif i < len(self.paths):
                values = ("no", "path", "-")
            for edge, value in zip(edges, values):
                self.text(value, (edge, y + 9), self.font_big, anchor="right")

    def draw(self):
        super().draw()
        if self.phase != "jack":
            return
        tick, a, b, cell = self.crash
        pulse = 18 + 4 * math.sin(pygame.time.get_ticks() / 150)
        pygame.draw.circle(self.screen, (255, 70, 60), self.cell_center(*cell), pulse, 3)
        top = GRID_Y + 24 if cell[1] >= 10 else GRID_Y + GRID_H - 174  # keep crash visible
        card = pygame.Rect(GRID_X + 20, top, GRID_W - 40, 150)
        pygame.draw.rect(self.screen, (24, 18, 28), card, border_radius=14)
        pygame.draw.rect(self.screen, (235, 70, 60), card, 2, border_radius=14)
        x = card.centerx
        self.text("YOU KILLED JACK", (x, top + 14), self.huge, (255, 92, 80), "center")
        self.text(f"Ship {a + 1} ({self.ships[a]['algo']}) hit ship {b + 1} "
                  f"({self.ships[b]['algo']})", (x, top + 72), self.font_big, anchor="center")
        self.text(f"Cell {cell}  \u00b7  time {tick}  \u00b7  click to try again",
                  (x, top + 108), self.font_small, Color.MUTED, "center")

    def run(self):
        running = True
        while running:
            dt = self.clock.tick(60) / 1000.0
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button in (1, 3):
                    self.on_click(event.pos, right=event.button == 3)
                elif event.type == pygame.KEYDOWN and event.key == pygame.K_q:
                    running = False
            self.update(dt)
            self.draw()
            pygame.display.flip()
        pygame.quit()


if __name__ == "__main__":
    from algorithms import ALGORITHMS as found
    ALGORITHMS.update(found)
    MultiApp().run()
