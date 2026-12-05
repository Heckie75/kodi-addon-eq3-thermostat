import sys

from resources.lib.scanner import discover
from resources.lib.eq3 import Eq3


if __name__ == "__main__":
    args = sys.argv
    if len(args) == 2 and args[1] in ("discover", "scan"):
        discover()
    else:
        Eq3().play()
