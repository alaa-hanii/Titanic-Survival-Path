# algorithms/dls.py
from ship_env import SearchResult


def dls(env):
    start, goal = env.start, env.goal      # بدل ما كانوا جايين كمدخلات
    limit = env.depth_limit                # بدل DEPTH_LIMIT = 50

    explored = []
    nodes_expanded = 0
    best_depth = {start: 0}

    def recurse(cell, depth, path):
        nonlocal nodes_expanded
        explored.append(cell)

        if cell == goal:
            return path
        if depth == limit:
            return None

        nodes_expanded += 1
        for nxt in env.neighbors(cell):    # بدل get_neighbors(grid, cell)
            nd = depth + 1
            if nxt in best_depth and best_depth[nxt] <= nd:
                continue
            best_depth[nxt] = nd
            result = recurse(nxt, nd, path + [nxt])
            if result is not None:
                return result
        return None

    path = recurse(start, 0, [start])

    # مفيش حساب تكلفة: الـ UI بيحسبها لوحده
    return SearchResult(path=path, explored=explored, expanded=nodes_expanded)
