# Monthly long-short momentum, rebuilt in QuantConnect's open-source LEAN engine as an independent check.
# Same rules as tradelab (top 100 coins by 30-day volume, long the 10% that rose most over 56 days, short the 10% that
# fell most, scaled by how many of Bitcoin's 20/50/100/150/200-day averages it is above), but LEAN does the order,
# fill, fee and cash accounting. Fees: 0.05% per trade plus slippage by liquidity rank; funding paid or received daily.
from AlgorithmImports import *
from datetime import datetime, timedelta
import os

DATA = "/Data/custom"
FEE = 0.0005
GRID = (20, 50, 100, 150, 200)
TOP_N, Q, LOOKBACK = 100, 0.10, 56


def slip_bps(rank):
    return 3 if rank <= 10 else 8 if rank <= 30 else 15 if rank <= 60 else 25


class Coin(PythonData):
    def GetSource(self, config, date, isLive):
        return SubscriptionDataSource(f"{DATA}/{config.Symbol.Value.lower()}.csv", SubscriptionTransportMedium.LocalFile)

    def Reader(self, config, line, date, isLive):
        if not line or not line[0].isdigit():
            return None
        t, close, qvol, funding = line.split(",")
        c = Coin()
        c.Symbol = config.Symbol
        c.Time = datetime.strptime(t, "%Y-%m-%d")
        c.EndTime = c.Time + timedelta(days=1)
        c.Value = float(close)
        c["qvol"] = float(qvol or 0)
        c["funding"] = float(funding or 0)
        return c


class PctFee(FeeModel):
    def GetOrderFee(self, parameters):
        o = parameters.Order
        value = abs(o.AbsoluteQuantity * parameters.Security.Price)
        return OrderFee(CashAmount(value * FEE, "USD"))


class RankSlippage:
    def __init__(self, algo):
        self.algo = algo

    def GetSlippageApproximation(self, asset, order):
        return asset.Price * slip_bps(self.algo.ranks.get(asset.Symbol.Value, 999)) / 1e4


class MomentumLongShort(QCAlgorithm):
    def Initialize(self):
        self.SetStartDate(2021, 1, 1)
        self.SetEndDate(int(os.environ.get("LEAN_END_Y", "2026")), int(os.environ.get("LEAN_END_M", "12")), 31)
        self.SetCash(100000)
        self.SetTimeZone(TimeZones.Utc)  # data dates are UTC days; without this, New York time shifts every date by one
        self.closes, self.qvols, self.funding, self.ranks = {}, {}, {}, {}
        slippage = RankSlippage(self)
        props = SymbolProperties("coin", "USD", 1, 1e-8, 1e-8, "")
        for f in sorted(os.listdir(DATA)):
            if not f.endswith(".csv"):
                continue
            tic = f[:-4].upper()
            sec = self.AddData(Coin, tic, props, SecurityExchangeHours.AlwaysOpen(TimeZones.Utc), Resolution.Daily)
            sec.SetFeeModel(PctFee())
            sec.SetSlippageModel(slippage)
            sec.SetLeverage(4)
            self.closes[tic], self.qvols[tic] = [], []
        self.last_month = None
        self.SetWarmUp(0)

    def OnData(self, data):
        for sym, bar in data.items() if hasattr(data, "items") else []:
            pass
        for kv in data:
            sym, bar = kv.Key, kv.Value
            tic = sym.Value
            if tic in self.closes and bar is not None:
                self.closes[tic].append(bar.Value)
                self.qvols[tic].append(bar.GetProperty("qvol"))
                self.funding[tic] = bar.GetProperty("funding")
        # funding: longs pay positive funding, shorts receive it (daily sum of the 8-hourly rates)
        cost = 0.0
        for tic, f in self.funding.items():
            h = self.Portfolio[tic] if self.Securities.ContainsKey(tic) else None
            if h is not None and h.Invested:
                cost += h.HoldingsValue * f
        if cost:
            self.Portfolio.CashBook["USD"].AddAmount(-cost)
        self.funding = {}
        # equity log for the comparison script
        self.Log(f"EQ,{(self.Time - timedelta(days=1)).strftime('%Y-%m-%d')},{self.Portfolio.TotalPortfolioValue:.4f}")
        if self.Time.day == 1 and self.last_month != (self.Time.year, self.Time.month):
            self.last_month = (self.Time.year, self.Time.month)
            self.Rebalance()

    def _btc_scale(self):
        c = self.closes.get("BTCUSDT", [])
        on = [1.0 for n in GRID if len(c) >= n and c[-1] > sum(c[-n:]) / n]
        return sum(on) / len(GRID)

    def Rebalance(self):
        live = {}
        for tic, c in self.closes.items():
            q = self.qvols[tic]
            if len(c) >= 60 and len(q) >= 20 and self.Securities[tic].Price > 0 and len(c) > LOOKBACK + 1:
                live[tic] = sum(q[-30:]) / len(q[-30:])
        uni = sorted(live, key=live.get, reverse=True)[:TOP_N]
        if len(uni) < 30:
            return
        self.ranks = {t: i + 1 for i, t in enumerate(uni)}
        mom = {t: self.closes[t][-2] / self.closes[t][-2 - LOOKBACK] - 1 for t in uni}
        order = sorted(uni, key=lambda t: mom[t])
        k = max(int(len(uni) * Q), 1)
        scale = self._btc_scale()
        target = {t: 0.0 for t in self.closes}
        for t in order[-k:]:
            target[t] = 0.5 / k * scale
        for t in order[:k]:
            target[t] = -0.5 / k * scale
        for t, w in target.items():
            if w == 0 and not self.Portfolio[t].Invested:
                continue
            self.SetHoldings(t, w)
