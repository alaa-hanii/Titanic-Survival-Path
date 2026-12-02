# greedy.py
# Greedy Best-First Search — شغّال على ship_env.py
#
# بيختار دايمًا الخلية اللي شكلها أقرب للميناء (Manhattan distance)
# ومبيهتمش بتكلفة المياه اللي عدّى عليها.

import heapq

from ship_env import Environment, SearchResult


def greedy(env: Environment) -> SearchResult:
    """
    Greedy Best-First Search.
    الخلايا (col, row). بترجّع SearchResult(path, explored, expanded).
    path = None لو مفيش مسار.
    """
    start, goal = env.start, env.goal

    counter = 0  # لكسر التعادل بشكل ثابت (الأقدم الأول)
    frontier = [(env.manhattan(start, goal), counter, start)]
    came_from = {start: None}
    visited = set()
    explored = []  # الخلايا بترتيب ما اتفحصت (للأنيميشن)

    while frontier:
        _, _, current = heapq.heappop(frontier)

        if current in visited:
            continue
        visited.add(current)
        explored.append(current)

        if current == goal:
            break

        for nxt in env.neighbors(current):
            if nxt not in came_from:
                came_from[nxt] = current
                counter += 1
                heapq.heappush(frontier, (env.manhattan(nxt, goal), counter, nxt))

    if goal not in came_from:
        return SearchResult(path=None, explored=explored, expanded=len(explored))

    path = []
    node = goal
    while node is not None:
        path.append(node)
        node = came_from[node]
    path.reverse()

    return SearchResult(path=path, explored=explored, expanded=len(explored) - 1)
