"""Unit tests: parsing errors and full-rule validation of the output."""
from __future__ import annotations

import os
from typing import Dict, List, Tuple, Union

import pytest

from fly_in.graph import Graph
from fly_in.parser import ParseError, Parser
from fly_in.simulator import Simulator, Unsolvable

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAPS = os.path.join(ROOT, "maps")

# Reference optima from the subject (easy, medium, hard, challenger).
OPTIMA = {
    "easy/01_linear_path.txt": 4,
    "easy/02_simple_fork.txt": 4,
    "easy/03_basic_capacity.txt": 4,
    "medium/01_dead_end_trap.txt": 8,
    "medium/02_circular_loop.txt": 10,
    "medium/03_priority_puzzle.txt": 6,
    "hard/01_maze_nightmare.txt": 13,
    "hard/02_capacity_hell.txt": 16,
    "hard/03_ultimate_challenge.txt": 26,
    "challenger/01_the_impossible_dream.txt": 43,
}

Position = Union[str, Tuple[str, str, int]]


def replay(graph: Graph, turns: List[List[Tuple[int, str]]]) -> None:
    """Replay the simulation output and assert every rule is respected."""
    start, end = graph.start, graph.end
    assert start is not None and end is not None
    pos: Dict[int, Position] = {
        i + 1: start for i in range(graph.nb_drones)}

    for turn, moves in enumerate(turns, start=1):
        edge_used: Dict[frozenset[str], int] = {}
        for drone_id, token in moves:
            cur = pos[drone_id]
            if "-" in token:
                u, v = token.split("-", 1)
                assert cur == u
                assert frozenset((u, v)) in graph.connections
                assert graph.zones[v].cost == 2
                key = frozenset((u, v))
                edge_used[key] = edge_used.get(key, 0) + 1
                pos[drone_id] = ("fly", v, turn)
            elif isinstance(cur, tuple):
                assert token == cur[1] and turn == cur[2] + 1
                pos[drone_id] = token
            else:
                assert frozenset((cur, token)) in graph.connections
                assert graph.zones[token].cost == 1
                key = frozenset((cur, token))
                edge_used[key] = edge_used.get(key, 0) + 1
                pos[drone_id] = token

        for key, used in edge_used.items():
            assert used <= graph.connections[key].max_link_capacity

        counts: Dict[str, int] = {}
        for place in pos.values():
            if isinstance(place, str) and place not in (start, end):
                counts[place] = counts.get(place, 0) + 1
        for name, count in counts.items():
            assert count <= graph.zones[name].capacity

    for place in pos.values():
        assert place == end


@pytest.mark.parametrize("name,optimum", list(OPTIMA.items()))
def test_maps_are_valid_and_fast(name: str, optimum: int) -> None:
    """Every shipped map is solved correctly and within 25% of optimum."""
    graph = Parser().parse_file(os.path.join(MAPS, name))
    turns = Simulator(graph).run()
    replay(graph, turns)
    assert len(turns) <= optimum * 1.25


def test_missing_nb_drones() -> None:
    """A map without the nb_drones line is rejected."""
    with pytest.raises(ParseError):
        Parser().parse_lines(["start_hub: a 0 0\n", "end_hub: b 1 0\n"])


def test_invalid_zone_type() -> None:
    """An unknown zone type raises a parsing error."""
    lines = ["nb_drones: 1\n", "start_hub: a 0 0\n",
             "hub: m 1 0 [zone=flying]\n", "end_hub: b 2 0\n"]
    with pytest.raises(ParseError):
        Parser().parse_lines(lines)


def test_duplicate_connection() -> None:
    """The same connection written twice is rejected."""
    lines = ["nb_drones: 1\n", "start_hub: a 0 0\n", "end_hub: b 1 0\n",
             "connection: a-b\n", "connection: b-a\n"]
    with pytest.raises(ParseError):
        Parser().parse_lines(lines)


def test_unsolvable_map() -> None:
    """A disconnected map is detected instead of looping forever."""
    lines = ["nb_drones: 1\n", "start_hub: a 0 0\n", "end_hub: b 1 0\n"]
    graph = Parser().parse_lines(lines)
    with pytest.raises(Unsolvable):
        Simulator(graph).run()


def test_restricted_zone_never_overflows() -> None:
    """A drone stuck in a restricted zone must not get a lander on top."""
    lines = ["nb_drones: 6\n", "start_hub: z0 0 0\n", "end_hub: z2 9 9\n",
             "hub: z1 1 0 [zone=restricted max_drones=2]\n",
             "connection: z2-z1 [max_link_capacity=1]\n",
             "connection: z1-z0 [max_link_capacity=2]\n"]
    graph = Parser().parse_lines(lines)
    replay(graph, Simulator(graph).run())
