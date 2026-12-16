"""Colored terminal output for the drone simulation."""
from __future__ import annotations

from typing import Dict, List, Tuple

from fly_in.graph import Graph

TurnMoves = List[Tuple[int, str]]

# Map the map's color names to ANSI terminal colors.
COLORS: Dict[str, str] = {
    "red": "\033[31m",
    "green": "\033[32m",
    "yellow": "\033[33m",
    "blue": "\033[34m",
    "magenta": "\033[35m",
    "cyan": "\033[36m",
    "gray": "\033[90m",
    "grey": "\033[90m",
    "orange": "\033[33m",
    "purple": "\033[35m",
}
RESET = "\033[0m"
BOLD = "\033[1m"


class Renderer:
    """Print the simulation turn by turn with colors for each zone."""

    def __init__(self, graph: Graph, enabled: bool = True) -> None:
        """Store the graph and whether colored output is wanted."""
        self.graph = graph
        self.enabled = enabled

    def _color(self, zone_name: str, text: str) -> str:
        """Wrap text with the ANSI color of the given zone, if any."""
        if not self.enabled:
            return text
        color = self.graph.zones[zone_name].color
        code = COLORS.get(color or "", "")
        return f"{code}{text}{RESET}" if code else text

    def render(self, turns: List[TurnMoves]) -> None:
        """Print a colored summary of every simulation turn."""
        for index, moves in enumerate(turns, start=1):
            parts = []
            for drone_id, token in moves:
                zone = token.split("-")[-1]
                parts.append(f"D{drone_id}-{self._color(zone, token)}")
            header = f"{BOLD}Turn {index:>3}{RESET}" if self.enabled \
                else f"Turn {index}"
            print(f"{header}: {' '.join(parts)}")

    def summary(self, turns: List[TurnMoves]) -> None:
        """Print the total number of turns used."""
        total = len(turns)
        if self.enabled:
            print(f"\n{BOLD}Delivered all drones in {total} turns.{RESET}")
        else:
            print(f"Delivered all drones in {total} turns.")
