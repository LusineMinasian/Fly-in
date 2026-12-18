"""Turn-by-turn simulation that routes every drone to the end zone."""
from __future__ import annotations

from typing import Dict, List, Optional, Set, Tuple

from fly_in.graph import Graph
from fly_in.models import Drone, Flight

# One line of the simulation: the (drone id, destination token) moves.
TurnMoves = List[Tuple[int, str]]


class Unsolvable(Exception):
    """Raised when the drones can never all reach the end zone."""


class _LandingConflict(Exception):
    """Internal: a drone would land in a full restricted zone."""

    def __init__(self, zone: str, turn: int) -> None:
        """Remember which zone was full on which landing turn."""
        super().__init__(f"{zone} full on turn {turn}")
        self.zone = zone
        self.turn = turn


class Simulator:
    """Greedy scheduler: every turn each drone steps closer to the goal.

    The strategy stays simple. Each turn drones are served closest to the
    goal first, so a column of drones can advance by one step on the same
    turn (a freed zone is reused immediately). Every drone moves along a
    connection that reduces its remaining distance, and the zone and
    connection capacities naturally spread the fleet over several paths.
    """

    def __init__(self, graph: Graph) -> None:
        """Set up the fleet, the distances and the occupancy counters."""
        assert graph.start is not None and graph.end is not None
        self.graph = graph
        self.start = graph.start
        self.end = graph.end
        self.dist: Dict[str, int] = graph.distances()
        if self.start not in self.dist:
            raise Unsolvable("no path connects the start to the end zone")

        # Landings (zone, turn) where pipelining failed on an earlier try:
        # for those, the zone must really be free before a drone takes off.
        self.strict: Set[Tuple[str, int]] = set()
        self._reset()

    def _reset(self) -> None:
        """Put every drone back on the start zone and clear the counters."""
        self.drones: List[Drone] = [
            Drone(id=i + 1, node=self.start)
            for i in range(self.graph.nb_drones)
        ]
        # Drones currently resting in each zone.
        self.occupancy: Dict[str, int] = {
            name: 0 for name in self.graph.zones}
        self.occupancy[self.start] = self.graph.nb_drones
        # Drones committed to arrive in a restricted zone on a future turn.
        self.arriving: Dict[Tuple[str, int], int] = {}

    def run(self, max_turns: int = 100_000) -> List[TurnMoves]:
        """Run the simulation, replaying it if a landing would overflow.

        Restricted zones are pipelined: a drone may take off towards a
        zone that is still occupied, betting that the occupant leaves
        next turn. If that bet fails, the landing is marked strict and
        the whole simulation is replayed. Bets only ever get stricter,
        so this always finishes.
        """
        while True:
            self._reset()
            try:
                return self._simulate(max_turns)
            except _LandingConflict as conflict:
                self.strict.add((conflict.zone, conflict.turn))

    def _simulate(self, max_turns: int) -> List[TurnMoves]:
        """Play turns until every drone is delivered."""
        turns: List[TurnMoves] = []
        turn = 0
        while not self._all_delivered():
            turn += 1
            if turn > max_turns:
                raise Unsolvable("simulation did not finish in time")
            moves = self._play_turn(turn)
            if not moves:
                raise Unsolvable("drones are stuck and cannot progress")
            turns.append(sorted(moves))
        return turns

    def _all_delivered(self) -> bool:
        """Return True once every drone has reached the end zone."""
        return all(drone.delivered for drone in self.drones)

    def _play_turn(self, turn: int) -> TurnMoves:
        """Resolve one full simulation turn and return its moves."""
        moves: TurnMoves = []
        edge_used: Dict[frozenset[str], int] = {}

        for drone in self._ordered_actions(turn):
            if drone.flight is not None:
                self._land(drone, moves)
            else:
                self._advance(drone, turn, edge_used, moves)
        return moves

    def _ordered_actions(self, turn: int) -> List[Drone]:
        """Return the drones to handle this turn, closest to goal first.

        Resting drones are handled before arrivals that target the same
        distance, so a zone is freed before another drone moves into it.
        """
        actions: List[Tuple[int, int, int, Drone]] = []
        for drone in self.drones:
            if drone.delivered:
                continue
            if drone.flight is not None:
                if drone.flight.arrive_turn == turn:
                    key = self.dist[drone.flight.dest]
                    actions.append((key, 1, drone.id, drone))
            else:
                key = self.dist[str(drone.node)]
                actions.append((key, 0, drone.id, drone))
        actions.sort()
        return [item[3] for item in actions]

    def _land(self, drone: Drone, moves: TurnMoves) -> None:
        """Place a drone that finishes crossing a restricted connection."""
        assert drone.flight is not None
        dest = drone.flight.dest
        if dest != self.end:
            capacity = self.graph.zones[dest].capacity
            if self.occupancy[dest] >= capacity:
                raise _LandingConflict(dest, drone.flight.arrive_turn)
        drone.node = dest
        drone.flight = None
        moves.append((drone.id, dest))
        if dest == self.end:
            drone.delivered = True
        else:
            self.occupancy[dest] += 1

    def _advance(self, drone: Drone, turn: int,
                 edge_used: Dict[frozenset[str], int],
                 moves: TurnMoves) -> None:
        """Try to move one resting drone a single step towards the goal."""
        node = str(drone.node)
        target = self._pick_target(node, turn, edge_used)
        if target is None:
            return

        zone = self.graph.zones[target]
        key = frozenset((node, target))
        edge_used[key] = edge_used.get(key, 0) + 1
        self.occupancy[node] -= 1

        if zone.cost == 2:
            # Restricted zone: spend this turn on the connection, land next.
            token = f"{node}-{target}"
            self.arriving[(target, turn + 1)] = \
                self.arriving.get((target, turn + 1), 0) + 1
            drone.node = None
            drone.flight = Flight(target, turn + 1, token)
            moves.append((drone.id, token))
        else:
            drone.node = target
            moves.append((drone.id, target))
            if target == self.end:
                drone.delivered = True
            else:
                self.occupancy[target] += 1

    def _pick_target(self, node: str, turn: int,
                     edge_used: Dict[frozenset[str], int]) -> Optional[str]:
        """Pick the best reachable neighbour that gets closer to the goal."""
        best: Optional[str] = None
        best_rank: Optional[Tuple[int, int]] = None
        for other in self.graph.neighbors[node]:
            if not self._can_enter(node, other, turn, edge_used):
                continue
            zone = self.graph.zones[other]
            # Prefer the shortest remaining path, then priority zones.
            rank = (self.dist[other] + zone.cost, 0 if zone.priority else 1)
            if best_rank is None or rank < best_rank:
                best_rank = rank
                best = other
        return best

    def _can_enter(self, node: str, other: str, turn: int,
                   edge_used: Dict[frozenset[str], int]) -> bool:
        """Check distance, zone capacity and connection capacity."""
        zone = self.graph.zones[other]
        if zone.blocked or other not in self.dist:
            return False
        if self.dist[other] >= self.dist[node]:
            return False
        key = frozenset((node, other))
        if edge_used.get(key, 0) >= self.graph.link_capacity(node, other):
            return False
        if zone.cost == 2:
            # Restricted: reserve a slot for the turn the drone will land.
            reserved = self.arriving.get((other, turn + 1), 0)
            if (other, turn + 1) in self.strict:
                reserved += self.occupancy[other]
            return reserved < zone.capacity
        return self.occupancy[other] < zone.capacity
