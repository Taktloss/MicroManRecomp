"""mmtrack: read, check and pack Micro Maniacs circuits (MANIACS/TRACK/*.GT).

Standard library only. Reads from the user's own disc; never ships game data."""
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(_HERE)                                   # tools/ (mung.py, mm_model.py)
FRAMEWORK_TOOLS = os.path.join(os.path.dirname(TOOLS), "psxrecomp", "tools")
for _p in (TOOLS, FRAMEWORK_TOOLS):
    if _p not in sys.path:
        sys.path.insert(0, _p)
