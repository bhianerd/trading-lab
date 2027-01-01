"""Round 20 on GitHub: the forward set's rehearsal on past prices (see tradelab/forward_judge.py).

    python -m tradelab.round20 --part rehearse

Checks that every rule runs, trades and stays within its limits, and measures how many would clear 20% in a year by luck alone. No past return is saved."""
import argparse

from . import forward as FW
from . import forward_judge as J

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", required=True, choices=["rehearse"])
    ap.parse_args()
    FW.OUT = FW.ROOT / "results" / "round20"
    J.rehearse()
