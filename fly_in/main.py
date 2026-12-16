"""Command line entry point for the Fly-in drone simulation."""
from __future__ import annotations

import sys
from typing import List

from fly_in.parser import Parser, ParseError
from fly_in.renderer import Renderer
from fly_in.simulator import Simulator, Unsolvable

USAGE = "usage: python -m fly_in <map_file> [--visual] [--quiet]"


def main(argv: List[str]) -> int:
    """Parse arguments, run the simulation and print the result."""
    args = argv[1:]
    visual = "--visual" in args
    quiet = "--quiet" in args
    files = [arg for arg in args if not arg.startswith("--")]
    if len(files) != 1:
        print(USAGE, file=sys.stderr)
        return 1

    try:
        graph = Parser().parse_file(files[0])
        simulator = Simulator(graph)
        turns = simulator.run()
    except (ParseError, Unsolvable) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    renderer = Renderer(graph, enabled=visual)
    if visual:
        renderer.render(turns)
    else:
        for moves in turns:
            line = " ".join(f"D{did}-{token}" for did, token in moves)
            print(line)
    if not quiet:
        renderer.summary(turns)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
