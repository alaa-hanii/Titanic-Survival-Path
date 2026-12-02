# ucs.py
# خوارزمية Uniform Cost Search (UCS) مبنية على ship_env.py
# بتدوّر على أرخص مسار (أقل تكلفة كلية) من env.start لـ env.goal

import heapq
from itertools import count

from ship_env import Environment, SearchResult


def reconstruct_path(came_from, goal):
    """بترجّع المسار من البداية للهدف عن طريق came_from."""
    path = []
    cell = goal
    while cell is not None:
        path.append(cell)
        cell = came_from[cell]
    path.reverse()
    return path


def ucs(env: Environment) -> SearchResult:
    start, goal = env.start, env.goal

    tie = count()
    frontier = [(0, next(tie), start)]
    came_from = {start: None}
    cost_so_far = {start: 0}
    explored = []

    while frontier:
        cost, _, current = heapq.heappop(frontier)

        if cost > cost_so_far[current]:
            continue

        explored.append(current)

        if current == goal:
            return SearchResult(path=reconstruct_path(came_from, goal),
                                explored=explored,
                                expanded=len(explored) - 1)

        for nxt in env.neighbors(current):
            new_cost = cost + env.step_cost(nxt)
            if nxt not in cost_so_far or new_cost < cost_so_far[nxt]:
                cost_so_far[nxt] = new_cost
                came_from[nxt] = current
                heapq.heappush(frontier, (new_cost, next(tie), nxt))

    return SearchResult(path=None, explored=explored, expanded=len(explored))

# الـ UI بيقرا القاموس ده (من algorithms.py)
ALGORITHMS = {"UCS": ucs}
