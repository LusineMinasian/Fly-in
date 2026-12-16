"""Basic building blocks of the network: zones, connections and drones."""
from __future__ import annotations

from dataclasses import dataclass
from typing import FrozenSet, Optional

# Zone types and how many turns it costs to enter them.
VALID_ZONE_TYPES = {"normal", "blocked", "restricted", "priority"}

# A big number used as "no limit" for the start and end zones.
NO_LIMIT = 10 ** 9


@dataclass
class Zone:
    """A single zone (node) of the network."""

    name: str
    x: int
    y: int
    zone_type: str = "normal"
    color: Optional[str] = None
    max_drones: int = 1
    is_start: bool = False
    is_end: bool = False

    @property
    def cost(self) -> int:
        """Return how many turns it takes to move into this zone."""
        if self.zone_type == "restricted":
            return 2
        return 1

    @property
    def blocked(self) -> bool:
        """Return True when drones are not allowed to enter the zone."""
        return self.zone_type == "blocked"

    @property
    def priority(self) -> bool:
        """Return True when the zone should be preferred in pathfinding."""
        return self.zone_type == "priority"

    @property
    def capacity(self) -> int:
        """Return the maximum number of drones allowed at the same time."""
        if self.is_start or self.is_end:
            return NO_LIMIT
        return self.max_drones


@dataclass
class Connection:
    """A bidirectional link between two zones."""

    a: str
    b: str
    max_link_capacity: int = 1

    @property
    def key(self) -> FrozenSet[str]:
        """Return an order-independent identifier for the connection."""
        return frozenset((self.a, self.b))


@dataclass
class Flight:
    """State of a drone currently crossing a connection (restricted zone)."""

    dest: str
    arrive_turn: int
    token: str


@dataclass
class Drone:
    """A drone moving from the start zone to the end zone."""

    id: int
    node: Optional[str]
    flight: Optional[Flight] = None
    delivered: bool = False
