"""Round 23's paper account: selling, marking, ending and the coin position, on made-up markets."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pandas as pd

from tradelab import paper_book as B


class Book(unittest.TestCase):
    def setUp(self):
        self.now = pd.Timestamp.now(tz="UTC")
        end = self.now + pd.Timedelta(days=60)
        self.c = {"KXBTCMAXY-A": {"cur": "BTC", "up": True, "K": 60000.0, "end": end, "bid": 0.40, "ask": 0.42}, "KXBTCMAXY-B": {"cur": "BTC", "up": True, "K": 80000.0, "end": end, "bid": 0.05, "ask": 0.07}}
        self.opt = {"BTC": (50000.0, None), "ETH": (1500.0, None)}
        days = pd.date_range(end=self.now.normalize() - pd.Timedelta(days=1), periods=5, freq="D")
        self.px = {"BTC-USD": pd.DataFrame({"close": 50000.0}, index=days), "ETH-USD": pd.DataFrame({"close": 1500.0}, index=days)}
        self.result = "no"

    def run_once(self, folder):
        get = lambda path, **k: {"funding_rates": []} if "funding" in path else {"market": {"result": self.result}}  # noqa: E731
        with mock.patch.object(B, "contracts", lambda now: dict(self.c)), mock.patch.object(B, "options", lambda c: self.opt[c]), mock.patch.object(B, "say", lambda df, S, K, end, now: (0.30 if K < 70000 else 0.04, 0.5)), \
                mock.patch.object(B, "resting", lambda t, n: (0.40, n)), mock.patch.object(B.CB, "candles", lambda s, a, b: self.px[s]), mock.patch.object(B.R10, "grid_average", lambda x, short: pd.Series([0.0])), mock.patch.object(B.P, "get", get):
            B.look(folder)
        return json.loads((folder / "book_state.json").read_text())

    def test_sells_then_keeps_the_money(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d)
            s = self.run_once(f)
            z = s["accounts"]["book"]
            n = 100  # 4% of 1,500 over the 60 cents each could lose
            self.assertEqual(z["have"]["KXBTCMAXY-A"]["n"], n)
            self.assertNotIn("KXBTCMAXY-B", z["have"])  # too little above what options say
            self.assertGreater(z["coins"]["BTC"], 0)    # coins bought against the sold contract
            self.assertEqual(s["accounts"]["trend"]["have"], {})
            self.assertEqual(self.run_once(f), s)       # once a day only
            s["day"] = "earlier"
            (f / "book_state.json").write_text(json.dumps(s))
            del self.c["KXBTCMAXY-A"]                   # it ended and did not happen
            e = self.run_once(f)["accounts"]["book"]
            self.assertEqual(e["have"], {})
            self.assertAlmostEqual(e["money"] - z["money"], n * 0.42, delta=0.5)   # the mark falls from the 42 cents it would have cost to buy back to nothing
            self.assertIn("ended no", (f / "book_trades.csv").read_text())

    def test_loses_when_it_happens(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d)
            s = self.run_once(f)
            s["day"], self.result = "earlier", "yes"
            (f / "book_state.json").write_text(json.dumps(s))
            del self.c["KXBTCMAXY-A"]
            e = self.run_once(f)["accounts"]["book"]
            self.assertAlmostEqual(e["money"] - s["accounts"]["book"]["money"], -100 * 0.58, delta=0.5)


if __name__ == "__main__":
    unittest.main()
