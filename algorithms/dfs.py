"""
dfs.py - Depth-First Search for the ship routing environment
============================================================

DFS always follows one route as deep as it can before backing up and trying
the next one. In this game that means:

  * it finds a path quickly and explores few cells,
  * but the path is usually long and costly: DFS ignores both the number of
    steps and the water cost (rough = 3, dangerous = 8),
  * so it is neither shortest nor cheapest. BFS gives the fewest steps, UCS
    and A* give the lowest cost.

How this version works
----------------------
  * An explicit stack replaces recursion, so a 300-cell grid can never hit
    Python's recursion limit.
  * A cell is "closed" the first time it is expanded and never expanded again.
  * Neighbours are pushed in reverse so they are tried in the order
    up, right, down, left (the order env.neighbors() returns them in).
  * parent[cell] remembers who pushed the cell last. Since the cell that gets
    popped is always the most recent push, following parent[] from the goal
    gives the exact route DFS walked.

It only uses the environment API: env.start, env.goal, env.neighbors(cell).

Use it
------
  Standalone demo (no pygame needed):   python dfs.py --seed 7
  In code:                              from dfs import dfs;  result = dfs(env)

`dfs(env)` returns the same SearchResult as the other algorithms in compare.py
(path, explored, expanded), so it can be registered there like any other:

    from dfs import dfs
    ALGORITHMS["DFS"] = dfs
"""

from __future__ import annotations

import argparse
from typing import Dict, List, Optional, Set, Tuple

from ship_env import SearchResult

Cell = Tuple[int, int]  # (col, row)


def dfs(env) -> SearchResult:
    """Depth-first search from env.start to env.goal.

    Returns a SearchResult:
      path      list of cells from start to goal, or None if the port is unreachable
      explored  cells in the order they were expanded (the UI paints these purple)
      expanded  how many nodes were expanded
    """
    start, goal = env.start, env.goal

    stack: List[Cell] = [start]                 # cells waiting to be expanded (LIFO)
    parent: Dict[Cell, Optional[Cell]] = {start: None}
    closed: Set[Cell] = set()                   # cells already expanded
    explored: List[Cell] = []

    while stack:
        cell = stack.pop()                      # take the most recently pushed cell
        if cell in closed:                      # it was pushed twice, already handled
            continue

        closed.add(cell)
        explored.append(cell)

        if cell == goal:
            return SearchResult(_rebuild_path(parent, goal), explored, len(explored))

        # Reversed, so the first neighbour (up) ends up on top of the stack
        # and is explored first.
        for neighbour in reversed(env.neighbors(cell)):
            if neighbour not in closed:
                parent[neighbour] = cell
                stack.append(neighbour)

    return SearchResult(None, explored, len(explored))   # stack ran dry: no path


def _rebuild_path(parent: Dict[Cell, Optional[Cell]], goal: Cell) -> List[Cell]:
    """Walk parent links from the goal back to the start, then flip the list."""
    path: List[Cell] = []
    cell: Optional[Cell] = goal
    while cell is not None:
        path.append(cell)
        cell = parent[cell]
    path.reverse()
    return path


# --------------------------------------------------------------------------- #
# Terminal demo
# --------------------------------------------------------------------------- #

def main(argv: Optional[List[str]] = None) -> None:
    parser = argparse.ArgumentParser(description="Run DFS on one map and print the result.")
    parser.add_argument("--seed", type=int, default=None, help="map seed (default: random)")
    args = parser.parse_args(argv)

    from environment import Environment  # imported here so importing dfs stays light

    env = Environment(seed=args.seed)
    result = dfs(env)

    rows = env.to_ascii().split("\n")
    if result.path:
        for col, row in result.path[1:-1]:      # keep S and G visible
            rows[row] = rows[row][:col] + "*" + rows[row][col + 1:]

    print(f"Map seed {env.seed}\n")
    print("\n".join(rows))
    print("\n(. calm  ~ rough  ! dangerous  # iceberg  ^ island  S start  G port  * DFS path)\n")
    if result.path:
        print(f"Path length    : {len(result.path) - 1} steps")
        print(f"Total cost     : {env.path_cost(result.path):g}")
    else:
        print("No path found.")
    print(f"Nodes explored : {result.expanded}")


if __name__ == "__main__":
    main()