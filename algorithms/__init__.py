ALGORITHMS = {}

def _load(name, module, func):
    try:
        mod = __import__(f"algorithms.{module}", fromlist=[func])
        ALGORITHMS[name] = getattr(mod, func)
    except Exception as e:
        print(f"[skipped] {name}: {e}")

_load("BFS", "bfs", "bfs")
_load("DFS", "dfs", "dfs")
_load("DLS", "dls", "dls")
_load("UCS", "ucs", "ucs")
_load("A*", "astar", "astar")
_load("Greedy", "greedy", "greedy")