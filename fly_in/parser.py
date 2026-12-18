"""Reads a map file and turns it into a validated Graph object."""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from fly_in.graph import Graph
from fly_in.models import VALID_ZONE_TYPES, Connection, Zone


class ParseError(Exception):
    """Raised when the map file does not respect the expected format."""

    def __init__(self, line: int, message: str) -> None:
        """Store the faulty line number and a readable message."""
        super().__init__(f"line {line}: {message}")
        self.line = line
        self.message = message


class Parser:
    """Parse a Fly-in map file into a Graph."""

    def __init__(self) -> None:
        """Prepare an empty parser state."""
        self._graph: Optional[Graph] = None
        self._start_seen = False
        self._end_seen = False

    def parse_file(self, path: str) -> Graph:
        """Read a map file from disk and return the built Graph."""
        try:
            with open(path, "r", encoding="utf-8") as handle:
                lines = handle.readlines()
        except OSError as error:
            raise ParseError(0, f"cannot open file: {error}") from error
        return self.parse_lines(lines)

    def parse_lines(self, lines: List[str]) -> Graph:
        """Parse the raw lines of a map and return the built Graph."""
        for number, raw in enumerate(lines, start=1):
            line = raw.split("#", 1)[0].strip()
            if not line:
                continue
            self._parse_line(number, line)
        return self._finish()

    def _parse_line(self, number: int, line: str) -> None:
        """Dispatch a single clean line to the right handler."""
        if self._graph is None:
            self._parse_nb_drones(number, line)
        elif line.startswith("connection:"):
            self._parse_connection(number, line)
        elif ":" in line:
            self._parse_zone(number, line)
        else:
            raise ParseError(number, f"unknown instruction: {line}")

    def _parse_nb_drones(self, number: int, line: str) -> None:
        """Parse the mandatory first line 'nb_drones: <n>'."""
        if not line.startswith("nb_drones:"):
            raise ParseError(number, "file must start with 'nb_drones:'")
        value = line.split(":", 1)[1].strip()
        if not value.isdigit() or int(value) <= 0:
            raise ParseError(number, "nb_drones must be a positive integer")
        self._graph = Graph(int(value))

    def _parse_zone(self, number: int, line: str) -> None:
        """Parse a start_hub/end_hub/hub line and add it to the graph."""
        assert self._graph is not None
        prefix, rest = line.split(":", 1)
        flags = {"start_hub": (True, False),
                 "end_hub": (False, True),
                 "hub": (False, False)}
        if prefix not in flags:
            raise ParseError(number, f"unknown zone prefix: {prefix}")
        is_start, is_end = flags[prefix]

        parts = rest.split("[", 1)
        head = parts[0].split()
        if len(head) != 3:
            raise ParseError(number, "zone needs a name and two coordinates")
        name, x_text, y_text = head
        self._check_name(number, name)
        if name in self._graph.zones:
            raise ParseError(number, f"duplicate zone name: {name}")
        x, y = self._parse_coords(number, x_text, y_text)

        meta = self._parse_meta(number, parts[1]) if len(parts) == 2 else {}
        zone = self._build_zone(number, name, x, y, is_start, is_end, meta)

        if is_start:
            if self._start_seen:
                raise ParseError(number, "more than one start_hub")
            self._start_seen = True
        if is_end:
            if self._end_seen:
                raise ParseError(number, "more than one end_hub")
            self._end_seen = True
        self._graph.add_zone(zone)

    def _build_zone(self, number: int, name: str, x: int, y: int,
                    is_start: bool, is_end: bool,
                    meta: Dict[str, str]) -> Zone:
        """Create a Zone from parsed fields and validated metadata."""
        zone_type = meta.get("zone", "normal")
        if zone_type not in VALID_ZONE_TYPES:
            raise ParseError(number, f"invalid zone type: {zone_type}")
        max_drones = self._parse_capacity(number, meta.get("max_drones", "1"))
        return Zone(
            name=name,
            x=x,
            y=y,
            zone_type=zone_type,
            color=meta.get("color"),
            max_drones=max_drones,
            is_start=is_start,
            is_end=is_end,
        )

    def _parse_connection(self, number: int, line: str) -> None:
        """Parse a 'connection: a-b [meta]' line and add it to the graph."""
        assert self._graph is not None
        rest = line.split(":", 1)[1].strip()
        parts = rest.split("[", 1)
        endpoints = parts[0].strip().split("-")
        if len(endpoints) != 2:
            raise ParseError(number, "connection must be 'zone1-zone2'")
        a, b = endpoints[0], endpoints[1]
        if not a or not b:
            raise ParseError(number, "connection is missing a zone name")

        # Both zones must already be defined earlier in the file.
        for name in (a, b):
            if name not in self._graph.zones:
                raise ParseError(number, f"connection to unknown zone: {name}")
        if a == b:
            raise ParseError(number, f"connection links a zone to itself: {a}")

        meta = self._parse_meta(number, parts[1]) if len(parts) == 2 else {}
        capacity = self._parse_capacity(
            number, meta.get("max_link_capacity", "1"))
        conn = Connection(a, b, capacity)
        if conn.key in self._graph.connections:
            raise ParseError(number, f"duplicate connection: {a}-{b}")
        self._graph.add_connection(conn)

    def _parse_meta(self, number: int, text: str) -> Dict[str, str]:
        """Parse the '[key=value ...]' metadata block of a line."""
        if "]" not in text:
            raise ParseError(number, "metadata block is not closed with ']'")
        inside = text.split("]", 1)[0].strip()
        meta: Dict[str, str] = {}
        for token in inside.split():
            if "=" not in token:
                raise ParseError(number, f"invalid metadata: {token}")
            key, value = token.split("=", 1)
            if not key or not value:
                raise ParseError(number, f"invalid metadata: {token}")
            meta[key] = value
        return meta

    def _parse_coords(self, number: int, x_text: str,
                      y_text: str) -> Tuple[int, int]:
        """Validate and convert the x/y coordinates to integers."""
        try:
            return int(x_text), int(y_text)
        except ValueError as error:
            raise ParseError(number, "coordinates must be integers") from error

    def _parse_capacity(self, number: int, text: str) -> int:
        """Validate and convert a capacity value to a positive integer."""
        if not text.isdigit() or int(text) <= 0:
            raise ParseError(number, f"capacity must be positive: {text}")
        return int(text)

    def _check_name(self, number: int, name: str) -> None:
        """Make sure a zone name has no dash and no space."""
        if "-" in name or not name:
            raise ParseError(number, f"invalid zone name: {name}")

    def _finish(self) -> Graph:
        """Run the final global validations and return the Graph."""
        if self._graph is None:
            raise ParseError(0, "missing 'nb_drones:' line")
        if not self._start_seen or not self._end_seen:
            raise ParseError(0, "a start_hub and an end_hub are required")
        return self._graph
