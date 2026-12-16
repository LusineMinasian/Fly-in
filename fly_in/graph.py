"""The zone network and the pathfinding helpers built on top of it."""
from __future__ import annotations

import heapq
from typing import Dict, FrozenSet, List, Optional

from fly_in.models import Connection, Zone


class Graph:
    """Holds every zone and connection and answers routing questions."""

    def __init__(self, nb_drones: int) -> None:
        """Create an empty graph for the given number of drones."""
        self.nb_drones: int = nb_drones
        self.zones: Dict[str, Zone] = {}
        self.neighbors: Dict[str, List[str]] = {}
        self.connections: Dict[FrozenSet[str], Connection] = {}
        self.start: Optional[str] = None
        self.end: Optional[str] = None

    def add_zone(self, zone: Zone) -> None:
        """Register a new zone and remember the start/end zones."""
        self.zones[zone.name] = zone
        self.neighbors[zone.name] = []
        if zone.is_start:
            self.start = zone.name
        if zone.is_end:
            self.end = zone.name

    def add_connection(self, conn: Connection) -> None:
        """Register a bidirectional connection between two zones."""
        self.connections[conn.key] = conn
        self.neighbors[conn.a].append(conn.b)
        self.neighbors[conn.b].append(conn.a)

    def link_capacity(self, u: str, v: str) -> int:
        """Return how many drones may cross the u-v connection per turn."""
        return self.connections[frozenset((u, v))].max_link_capacity

    def distances(self) -> Dict[str, int]:
        """Return the cheapest turn cost from every zone to the end zone.

        Uses Dijkstra's algorithm because entering a restricted zone
        costs 2 turns instead of 1. Blocked zones are never entered.
        Zones that cannot reach the end are simply left out of the result.
        """
        assert self.end is not None
        dist: Dict[str, int] = {self.end: 0}
        queue: List[tuple[int, str]] = [(0, self.end)]
        while queue:
            current_cost, node = heapq.heappop(queue)
            if current_cost > dist[node]:
                continue
            for other in self.neighbors[node]:
                zone = self.zones[other]
                if zone.blocked:
                    continue
                # Moving from "other" to "node" costs node's entry price.
                step = self.zones[node].cost
                new_cost = current_cost + step
                if other not in dist or new_cost < dist[other]:
                    dist[other] = new_cost
                    heapq.heappush(queue, (new_cost, other))
        return dist
