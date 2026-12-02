# astar.py
# خوارزمية A* على بيئة ship_env.py
# الخلايا هنا (col, row) مش (row, col)

import heapq

from ship_env import Environment, SearchResult


# ---------- 1) الهيورستك ----------
def heuristic(env: Environment, cell, goal) -> int:
    """
    مسافة مانهاتن بين الخلية والهدف.
    مقبولة (admissible) لأن أقل تكلفة لأي خطوة = 1،
    يعني عمرها ما بتكبّر من التكلفة الحقيقية.
    """
    return env.manhattan(cell, goal)


# ---------- 2) رجوع المسار ----------
def reconstruct_path(came_from, current):
    path = []
    while current is not None:
        path.append(current)
        current = came_from[current]
    path.reverse()
    return path


# ---------- 3) A* ----------
def astar(env: Environment) -> SearchResult:
    """
    بترجّع SearchResult(path, explored, expanded)
    f(n) = g(n) + h(n)
    لو مفيش مسار: path = None
    """
    start, goal = env.start, env.goal

    open_heap = [(heuristic(env, start, goal), 0, start)]   # (f, g, cell)
    came_from = {start: None}
    g_cost = {start: 0}
    closed = set()
    explored = []   # ترتيب التوسيع (الـ UI بيستخدمه في الأنيميشن)

    while open_heap:
        f, g, current = heapq.heappop(open_heap)

        if current in closed:      # نسخة قديمة من خلية اتوسعت بتكلفة أحسن
            continue
        closed.add(current)
        explored.append(current)

        if current == goal:
            return SearchResult(path=reconstruct_path(came_from, current),
                                explored=explored, expanded=len(explored))

        for neighbor in env.neighbors(current):
            new_g = g + env.step_cost(neighbor)
            if neighbor not in g_cost or new_g < g_cost[neighbor]:
                g_cost[neighbor] = new_g
                came_from[neighbor] = current
                heapq.heappush(open_heap,
                               (new_g + heuristic(env, neighbor, goal), new_g, neighbor))

    return SearchResult(path=reconstruct_path(came_from, current),
                    explored=explored, expanded=len(explored) - 1)


# عشان تسجّليها في algorithms.py:  from astar import ALGORITHMS
ALGORITHMS = {"A*": astar}


# ---------- 4) تجربة سريعة من غير UI ----------
if __name__ == "__main__":
    env = Environment(seed=1)
    result = astar(env)
    print(env.to_ascii(), "\n")
    if result.path is None:
        print("مفيش مسار للميناء!")
    else:
        print("Path length (steps):", len(result.path) - 1)
        print("Total cost:", env.path_cost(result.path))
        print("Nodes expanded:", result.expanded)
        print("Valid path:", env.is_valid_path(result.path))
