"""Allow running the package with 'python -m fly_in'."""
import sys

from fly_in.main import main

if __name__ == "__main__":
    sys.exit(main(sys.argv))
