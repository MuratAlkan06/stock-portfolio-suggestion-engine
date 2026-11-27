"""Risk bands and one selection strategy per risk profile."""
import math
from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal

CONSERVATIVE, BALANCED, GROWTH = "Conservative", "Balanced", "Growth"
BANDS = (CONSERVATIVE, BALANCED, GROWTH)  # lowest to highest volatility
PICKS = 4
MAX_PER_SECTOR = 2


def assign_bands(volatility):
    """Map ticker -> band: lowest ceil(N/3) volatilities Conservative, highest ceil(N/3) Growth, rest Balanced.

    Equal volatilities are ordered by ticker A-Z.
    """
    ranked = sorted(volatility.items(), key=lambda item: (item[1], item[0]))
    size = math.ceil(len(ranked) / 3)
    bands = {}
    for rank, (ticker, _) in enumerate(ranked):
        if rank < size:
            bands[ticker] = CONSERVATIVE
        elif rank >= len(ranked) - size:
            bands[ticker] = GROWTH
        else:
            bands[ticker] = BALANCED
    return bands


def _by_volatility(rows):
    return rows.sort_values(["volatility", "ticker"], kind="mergesort")


def _by_return(rows):
    return rows.sort_values(["return", "volatility", "ticker"], ascending=[False, True, True], kind="mergesort")


def _walk(pool):
    # Highest return first; skip a stock if its sector has two picks, or has one while another sector has two.
    picks, per_sector = [], {}
    for label, row in _by_return(pool).iterrows():
        count = per_sector.get(row["sector"], 0)
        if count == MAX_PER_SECTOR or (count == 1 and MAX_PER_SECTOR in per_sector.values()):
            continue
        picks.append(label)
        per_sector[row["sector"]] = count + 1
        if len(picks) == PICKS:
            break
    return pool.loc[picks]


@dataclass(frozen=True)
class Selection:
    """The four picks in weight order, their weights, and the stocks added by widening (if any)."""
    profile: str
    tickers: tuple
    weights: tuple
    widened_with: tuple


class Strategy(ABC):
    """Common interface: pick four stocks from the profile's band and order them for its weights."""
    profile = None
    weights = ()

    def select(self, table):
        """Return the Selection from a metrics table with ticker, sector, return, volatility and band columns."""
        ranked = _by_volatility(table).reset_index(drop=True)
        start = int((ranked["band"].map(BANDS.index) < BANDS.index(self.profile)).sum())
        end = start + int((ranked["band"] == self.profile).sum())
        members = list(range(start, end))
        # Widening order: nearest lower volatility rank first, higher ranks only when none is left.
        nearest = list(range(start - 1, -1, -1)) + list(range(end, len(ranked)))
        widened = []
        picks = _walk(ranked.loc[members])
        while len(picks) < PICKS:
            if not nearest:
                raise ValueError("The universe cannot provide four stocks from at least three sectors.")
            members.append(nearest.pop(0))
            widened.append(ranked.at[members[-1], "ticker"])
            picks = _walk(ranked.loc[members])
        ordered = self.weight_order(picks)
        return Selection(self.profile, tuple(ordered["ticker"]), self.weights, tuple(widened))

    @abstractmethod
    def weight_order(self, picks):
        """Return the picks in the order the profile's weights are assigned."""


class ConservativeStrategy(Strategy):
    profile = CONSERVATIVE
    weights = (Decimal("0.30"), Decimal("0.25"), Decimal("0.25"), Decimal("0.20"))

    def weight_order(self, picks):
        """Lowest volatility first."""
        return _by_volatility(picks)


class BalancedStrategy(Strategy):
    profile = BALANCED
    weights = (Decimal("0.35"), Decimal("0.30"), Decimal("0.20"), Decimal("0.15"))

    def weight_order(self, picks):
        """Highest return first."""
        return _by_return(picks)


class GrowthStrategy(Strategy):
    profile = GROWTH
    weights = (Decimal("0.40"), Decimal("0.30"), Decimal("0.20"), Decimal("0.10"))

    def weight_order(self, picks):
        """Highest return first."""
        return _by_return(picks)


def get_strategy(profile):
    """Return the strategy for a risk profile name."""
    strategies = {CONSERVATIVE: ConservativeStrategy, BALANCED: BalancedStrategy, GROWTH: GrowthStrategy}
    if profile not in strategies:
        raise ValueError(f"Unknown risk profile: {profile!r}")
    return strategies[profile]()
