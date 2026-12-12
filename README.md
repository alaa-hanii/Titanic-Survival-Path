# 🚢 Titanic-Survival-Path

### AI-Based Ship Navigation Using Search Algorithms

*Finding the safest path beyond the icebergs.*

## Overview

Titanic Pathfinder is an Artificial Intelligence course project (Faculty of Computers and Information, Tanta University). A ship has to sail across a 15 x 20 sea to reach a port, avoiding icebergs and islands. Some water is calm, some is rough, and some is dangerous, so the shortest route is not always the cheapest or the safest one.

The project runs classic search algorithms on the same map, animates how each one explores the sea, and compares them side by side.

## Features

- Interactive Pygame interface with animated search and a sailing ship
- 6 search algorithms behind one common interface
- Random maps generated from a seed (the same seed always gives the same map)
- **Compare all** table: path length, total cost, nodes explored, and time
- Adjustable depth limit for DLS
- Manual mode: sail the ship yourself with the arrow keys or WASD
  
<p align="center">
  <img width="32%" alt="image" src="https://github.com/user-attachments/assets/cb007144-21c7-4ca5-bce9-4a9d65d9a19f" />
  <img width="32%" alt="image" src="https://github.com/user-attachments/assets/f37e67ed-87a1-4ba4-a1d5-f0e12098ea08" />
  <img width="32%" alt="image" src="https://github.com/user-attachments/assets/921f5fd0-5c77-4cfd-896e-19ac8b32afcf" />
</p>
<img width="400" alt="image" src="https://github.com/user-attachments/assets/cb007144-21c7-4ca5-bce9-4a9d65d9a19f" />
<img width="400" alt="image" src="https://github.com/user-attachments/assets/f37e67ed-87a1-4ba4-a1d5-f0e12098ea08" />
<img width="400" alt="image" src="https://github.com/user-attachments/assets/921f5fd0-5c77-4cfd-896e-19ac8b32afcf" />

## Search Algorithms

| Algorithm | Type | Finds fewest steps? | Finds cheapest route? |
|---|---|---|---|
| Breadth-First Search (BFS) | Uninformed | Yes | No |
| Depth-First Search (DFS) | Uninformed | No | No |
| Depth-Limited Search (DLS) | Uninformed | No | No |
| Uniform Cost Search (UCS) | Uninformed | No | **Yes** |
| Greedy Best-First Search | Informed | No | No |
| A* Search | Informed | No | **Yes** |

Greedy and A* use the Manhattan distance to the port as their heuristic.

## Simulation Environment

| Cell | Meaning | Cost |
|---|---|---|
| Calm water | Free to sail | 1 |
| Rough water | Free to sail | 3 |
| Dangerous water | Free to sail | 8 |
| Iceberg | Blocked | - |
| Island | Blocked | - |

- **Ship:** the start cell (green)
- **Port:** the goal (golden)
- Movement is 4-directional: up, right, down, left
- The cost of a move is the cost of the cell being entered, and the start cell is free
- Each generated map is checked to make sure the port is reachable

## Results (seed 1)

| Algorithm | Path length | Total cost | Nodes expanded |
|---|---|---|---|
| BFS | 29 | 33 | 283 |
| DFS | 65 | 180 | 67 |
| DLS (limit 40) | 39 | 73 | 53 |
| UCS | 29 | **29** | 263 |
| Greedy | 29 | 33 | **29** |
| A* | 29 | **29** | 122 |

What the table shows:
- **UCS and A\*** both find the cheapest route, and A* expands about half as many cells thanks to its heuristic.
- **BFS** finds the fewest steps but ignores water cost.
- **Greedy** is the fastest but can pay a high price (seed 7: cost 59 versus 31 for UCS).
- **DFS and DLS** find a path quickly, but it is long and expensive.
- **DLS** fails when the depth limit is smaller than the route (seed 1: limit 20 finds nothing, limit 40 works).

## How to Run

Requires Python 3.8+ and Pygame.

```bash
pip install pygame
python main.py
```

### Controls

| Key / Button | Action |
|---|---|
| **Run** or `R` | Run the selected algorithm |
| **Compare all** or `C` | Run every algorithm and show the table |
| **New map** or `N` | Generate a new random map |
| Arrow keys / `WASD` | Sail the ship by hand |
| `Esc` | Close the comparison table |
| `Q` | Quit |

## Project Structure

```
Titanic-Survival-Path/
├── main.py            # starts the program
├── ship_env.py        # map, rules, costs, and the Pygame interface
└── algorithms/
    ├── __init__.py    # registers the algorithms for the interface
    ├── bfs.py
    ├── dfs.py
    ├── dls.py
    ├── ucs.py
    ├── astar.py
    └── greedy.py
```

## Adding an Algorithm

Every algorithm is one function that takes the environment and returns a `SearchResult`:

```python
from ship_env import SearchResult

def my_algorithm(env):
    # env.start, env.goal, env.neighbors(cell), env.step_cost(cell)
    return SearchResult(path=[...],       # cells from start to goal, or None
                        explored=[...],   # cells in the order they were expanded
                        expanded=123)     # number of nodes expanded
```

Cells are `(col, row)` tuples. The interface calculates the cost and the running time by itself.

## Meet Our Team

| Member | Contribution |
|---|---|
| Rana Saeed | Environment, map generator, and UI (`ship_env.py`) |
| Alaa Hany | BFS |
| Seif Ghazy | DFS |
| Seif Ghazy | DLS |
| Mohamed Ibrahim | UCS |
| Fouad Mohamed | Greedy |
| Ahmed Khaled | A* |

*Finding the safest path beyond the icebergs.* 🚢
