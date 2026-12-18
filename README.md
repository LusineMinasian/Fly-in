*This project has been created as part of the 42 curriculum by lminasia.*

# Fly-in

## Description

Fly-in is a drone routing simulation. Given a network of connected
**zones** and a fleet of **drones** that all start in one zone, the goal is
to move every drone to the end zone in the **fewest possible simulation
turns**, while respecting movement costs and capacity constraints.

The project is written in pure Python with no external graph libraries:
the graph structure, the pathfinding and the turn scheduling are all
implemented by hand. The design is fully object-oriented and type-safe
(`flake8` and `mypy --strict` clean).

Key features of the simulated world:

- Zones have a **type** that changes the cost to enter them: `normal` and
  `priority` cost 1 turn, `restricted` costs 2 turns (the drone spends one
  turn on the connection), and `blocked` zones can never be entered.
- Zones have a capacity (`max_drones`) and connections have a capacity
  (`max_link_capacity`). The start and end zones are unlimited.
- Drones move simultaneously each turn, and a zone freed on a given turn can
  be reused by another drone on that same turn (single-file columns advance
  one step per turn).

## Instructions

Requires **Python 3.10+**. No runtime dependencies; the packages in
`requirements.txt` are only for linting and testing.

```bash
make install        # install flake8, mypy and pytest
make run            # run the default map with the colored visualisation
make test           # run the test suite
make lint           # flake8 . and mypy . (type checking)
make clean          # remove caches
```

Run any map directly:

```bash
python3 -m fly_in maps/medium/02_circular_loop.txt            # official output
python3 -m fly_in maps/medium/02_circular_loop.txt --visual   # colored view
python3 -m fly_in maps/medium/02_circular_loop.txt --quiet    # no summary line
```

`make run MAP=maps/hard/01_maze_nightmare.txt` runs a different map.

## Features

- A **parser** that validates the map format and reports the faulty line.
- A hand-written **graph** with a Dijkstra distance computation.
- A **simulation engine** that respects every movement and capacity rule.
- A **greedy scheduler** that reaches the optimal number of turns on every
  map shipped with the subject (see below).
- A **colored terminal** visualisation.
- Clear detection of unsolvable (disconnected) maps instead of looping.

## Algorithm explanation

### Data model (`fly_in/models.py`, `fly_in/graph.py`)

Each `Zone` knows its entry `cost` (2 for restricted, else 1), whether it is
`blocked`, and its `capacity`. A `Connection` is a bidirectional edge with a
link capacity. The `Graph` stores zones, an adjacency list and the
connections, keyed by an order-independent `frozenset` so that `a-b` and
`b-a` are the same edge.

### Pathfinding

`Graph.distances()` runs **Dijkstra from the end zone** to get, for every
zone, the cheapest number of turns needed to reach the goal. Dijkstra is
used instead of a plain BFS because entering a restricted zone costs 2 turns,
so edges are weighted. Blocked zones are skipped, which means dead ends and
blocked zones simply never appear in the distance map and are automatically
avoided. If the start zone has no distance, the map is unsolvable.

### Scheduling strategy (`fly_in/simulator.py`)

The scheduler is intentionally simple: **every turn, each drone takes one
step that strictly reduces its distance to the goal.** Three ideas make this
reach the optimum:

1. **Closest-to-goal first.** Drones nearer the end are moved first. When the
   drone in front leaves a zone, that zone is freed immediately, so the drone
   behind can move into it on the same turn. This is what lets a single-file
   column advance by one step per turn.
2. **Capacity spreads the fleet.** A drone picks the neighbour on the
   shortest remaining path; if that zone or connection is full, it falls back
   to another neighbour that still gets it closer. So the fleet naturally
   splits across parallel paths without any special "disjoint paths" code.
   Priority zones are preferred on ties.
3. **Restricted zones are pipelined.** Moving into a restricted zone takes two
   turns: the drone spends one turn "in flight" on the connection and lands
   the next turn. Instead of locking the destination for the whole crossing,
   the scheduler only reserves the single landing turn (`arriving`). This lets
   a drone start crossing a connection on the same turn the previous drone
   leaves the restricted zone, so the bottleneck runs at one drone per turn.
   If that bet ever fails (the drone in the zone cannot leave, so the
   landing would overflow it), the simulator marks that landing as
   strict and replays the simulation from turn 1; a strict landing only
   allows take-off when the zone is really free. Strict marks only ever
   get added, so the replay always terminates.

Because a drone only ever moves closer to the goal and the end zone is
unlimited, at least one drone progresses every turn, so the simulation always
terminates (there is also a safety cap).

**Complexity.** Distances are computed once in `O(E log V)`. Each turn costs
`O(V + D·deg)` where `D` is the number of drones, and the number of turns is
bounded by the makespan. Memory is `O(V + E + D)`. Paths are not recomputed
every turn; only the static distance map is cached.

### Visual representation (`fly_in/renderer.py`)

With `--visual`, each turn is printed with the destination zone colored
using the zone's `color` attribute (mapped to ANSI codes), plus a bold turn
counter and a final summary. This makes it easy to follow which drones move,
where, and how the fleet spreads over the map — far more readable than the
plain movement lines.

## Performance

The scheduler reaches the **exact optimum** on all nine easy/medium/hard maps
(the subject only requires staying within 25%), and solves the optional
challenger map in 43 turns:

| Map                         | Optimum | Result |
|-----------------------------|:------:|:------:|
| easy / linear_path          | 4  | 4  |
| easy / simple_fork          | 4  | 4  |
| easy / basic_capacity       | 4  | 4  |
| medium / dead_end_trap      | 8  | 8  |
| medium / circular_loop      | 10 | 10 |
| medium / priority_puzzle    | 6  | 6  |
| hard / maze_nightmare       | 13 | 13 |
| hard / capacity_hell        | 16 | 16 |
| hard / ultimate_challenge   | 26 | 26 |
| challenger / impossible_dream | 43 | 43 |

## Example

Input (`maps/easy/02_simple_fork.txt`):

```
nb_drones: 4
start_hub: start 0 0 [color=green]
hub: junction 1 0 [color=yellow max_drones=2]
hub: path_a 2 1 [color=blue]
hub: path_b 2 -1 [color=blue]
end_hub: goal 3 0 [color=red]
connection: start-junction [max_link_capacity=2]
connection: junction-path_a
connection: junction-path_b
connection: path_a-goal
connection: path_b-goal
```

Output (`python3 -m fly_in maps/easy/02_simple_fork.txt --quiet`):

```
D1-junction D2-junction
D1-path_a D2-path_b D3-junction D4-junction
D1-goal D2-goal D3-path_a D4-path_b
D3-goal D4-goal
```

Drones still crossing toward a restricted zone are shown as
`D<id>-<origin>-<destination>` on the turn they start the crossing.

## Resources

- Dijkstra's shortest path algorithm.
- The classic 42 *lem-in* project, which inspired the ant/path scheduling
  idea (here extended with zone/connection capacities and weighted zones).
- Python `typing` module and `mypy` documentation for the type hints.

### How AI was used

AI was used as a helper, not as an author:

- To restate and double-check the subject's rules (restricted 2-turn
  movement, the "freed zone is reusable the same turn" rule, capacity on both
  zones and connections).
- To review the scheduling logic and discuss why a simple
  closest-first greedy, with per-turn capacity checks, is enough to reach the
  optimum on these maps instead of a heavier max-flow approach.
