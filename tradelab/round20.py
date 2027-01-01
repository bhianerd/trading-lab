"""Round 20 on GitHub: the forward set's rehearsal on past prices (see tradelab/forward_judge.py).

    python -m tradelab.round20 --part rehearse      # luck and limits on past prices
    python -m tradelab.round20 --part dryrun        # the daily command on the last days of 2026

Checks that every rule runs, trades and stays within its limits, and measures how many would clear 20% in a year by luck alone. No past return is saved."""
import argparse
import shutil

from . import forward as FW
from . import forward_judge as J

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", required=True, choices=["rehearse", "dryrun"])
    part = ap.parse_args().part
    FW.OUT = FW.ROOT / "results" / "round20"
    if part == "rehearse":
        J.rehearse()
    else:  # the daily command itself, on the last days of 2026, in a folder of its own
        FW.OUT, FW.FIRST = FW.ROOT / "results" / "round20" / "dryrun", "2026-12-21"
        FW.OUT.mkdir(parents=True, exist_ok=True)
        shutil.copy(FW.ROOT / "results" / "forward" / "luck.json", FW.OUT)
        FW.cmd_freeze()
        FW.cmd_day()
