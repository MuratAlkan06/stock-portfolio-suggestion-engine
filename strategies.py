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
    # Also returns the skipped stocks as (ticker, sector, the sector that already had two picks).
    picks, skipped, per_sector = [], [], {}
    for label, row in _by_return(pool).iterrows():
        count = per_sector.get(row["sector"], 0)
        if count == MAX_PER_SECTOR or (count == 1 and MAX_PER_SECTOR in per_sector.values()):
            full = next(sector for sector, n in per_sector.items() if n == MAX_PER_SECTOR)
            skipped.append((row["ticker"], row["sector"], full))
            continue
        picks.append(label)
        per_sector[row["sector"]] = count + 1
        if len(picks) == PICKS:
            break
    return pool.loc[picks], skipped


def _ordinal(n):
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def _join(items):
    items = list(items)
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


@dataclass(frozen=True)
class Selection:
    """The four picks in weight order, their weights, and the stocks added by widening (if any)."""
    profile: str
    tickers: tuple
    weights: tuple
    widened_with: tuple


class Strategy(ABC):
    """Common interface: pick four stocks from the profile's band, order them for its weights, explain why."""
    profile = None
    weights = ()
    weight_basis = ()  # (direction, measure) the weights are assigned by, e.g. ("lowest", "volatility")

    def select(self, table):
        """Return the Selection from a metrics table with ticker, sector, return, volatility and band columns."""
        ranked = _by_volatility(table).reset_index(drop=True)
        start = int((ranked["band"].map(BANDS.index) < BANDS.index(self.profile)).sum())
        end = start + int((ranked["band"] == self.profile).sum())
        members = list(range(start, end))
        # Widening order: nearest lower volatility rank first, higher ranks only when none is left.
        nearest = list(range(start - 1, -1, -1)) + list(range(end, len(ranked)))
        widened = []
        picks, _ = _walk(ranked.loc[members])
        while len(picks) < PICKS:
            if not nearest:
                raise ValueError("The universe cannot provide four stocks from at least three sectors.")
            members.append(nearest.pop(0))
            widened.append(ranked.at[members[-1], "ticker"])
            picks, _ = _walk(ranked.loc[members])
        ordered = self.weight_order(picks)
        return Selection(self.profile, tuple(ordered["ticker"]), self.weights, tuple(widened))

    def explain(self, table, selection):
        """Template text for a Selection made from table: (one reason per pick in weight order, profile summary)."""
        rows = table.set_index("ticker")
        band = table[table["band"] == self.profile]
        pool = table[(table["band"] == self.profile) | table["ticker"].isin(selection.widened_with)]
        pool_order = list(_by_return(pool)["ticker"])
        _, skipped = _walk(pool)
        direction, measure = self.weight_basis
        pool_name = f"{'widened ' if selection.widened_with else ''}{self.profile} pool"

        reasons = []
        for position, (ticker, weight) in enumerate(zip(selection.tickers, selection.weights)):
            row = rows.loc[ticker]
            origin = f"the {row['band']} band"
            if row["band"] != self.profile:
                origin += f", outside the {self.profile} band, and was added to the pool by widening"
            rank = f"{_ordinal(position + 1)}-" if position else ""
            reasons.append(
                f"{ticker} ({row['sector']}) is in {origin}. Its volatility is {row['volatility']:.2%}. "
                f"Its historical return of {row['return']:.2%} ranks {_ordinal(pool_order.index(ticker) + 1)} "
                f"of {len(pool_order)} in the {pool_name}, and the sector rule allowed it. "
                f"It gets {weight:.2%} because {self.profile} weights are assigned {direction} {measure} first "
                f"and it has the {rank}{direction} {measure} of the four picks.")

        level = {CONSERVATIVE: "lowest", BALANCED: "middle", GROWTH: "highest"}[self.profile]
        summary = [
            f"The {self.profile} profile starts from the {self.profile} band: the {len(band)} {level}-volatility "
            f"stocks of the {len(table)} in the universe "
            f"(volatility {band['volatility'].min():.2%} to {band['volatility'].max():.2%})."]
        if selection.widened_with:
            added = [f"{t} ({rows.at[t, 'band']} band)" for t in selection.widened_with]
            outside = [t for t in selection.tickers if rows.at[t, "band"] != self.profile]
            summary.append(
                f"That band alone could not give four stocks under the sector rule, so the pool was widened "
                f"one stock at a time with the nearest stock by volatility rank, lower volatility first and "
                f"higher only when none was left: {_join(added)} {'was' if len(added) == 1 else 'were'} "
                f"added to the pool, and the whole widened pool was walked again by return.")
            if outside:
                summary.append(f"Picked from outside the {self.profile} band: {_join(outside)}.")
        summary.append(
            "Stocks in the pool are taken by historical return, highest first, under a sector rule: at most "
            "two stocks from one sector, and a second stock from a sector only while no other sector has two, "
            "so the four picks come from at least three sectors.")
        if skipped:
            notes = [f"{t} ({s}, return {rows.at[t, 'return']:.2%}): "
                     + (f"{s} already had two picks" if full == s
                        else f"{s} already had one pick and {full} already had two")
                     for t, s, full in skipped]
            summary.append(f"Higher-return stocks skipped because of the sector rule: {'; '.join(notes)}.")
        else:
            summary.append("No higher-return stock was skipped because of the sector rule.")
        weights = "/".join(f"{w * 100:.0f}" for w in self.weights)
        summary.append(f"The weights {weights} are then assigned {direction} {measure} first.")
        sectors = [rows.at[t, "sector"] for t in selection.tickers]
        shared = next((s for s in sectors if sectors.count(s) > 1), None)
        if shared is not None:
            combined = sum(w for s, w in zip(sectors, selection.weights) if s == shared)
            if len(set(pool["sector"])) == 3:
                where = pool_name if selection.widened_with else f"{self.profile} risk band"
                lead = f"The {where} contains only three sectors, so two of the four stocks must share one"
            else:
                lead = "Two of the four stocks share a sector"
            summary.append(f"{lead}: the two {shared} stocks together make up {combined:.2%} of the portfolio.")
        return reasons, " ".join(summary)

    @abstractmethod
    def weight_order(self, picks):
        """Return the picks in the order the profile's weights are assigned."""


class ConservativeStrategy(Strategy):
    profile = CONSERVATIVE
    weights = (Decimal("0.30"), Decimal("0.25"), Decimal("0.25"), Decimal("0.20"))
    weight_basis = ("lowest", "volatility")

    def weight_order(self, picks):
        """Lowest volatility first."""
        return _by_volatility(picks)


class BalancedStrategy(Strategy):
    profile = BALANCED
    weights = (Decimal("0.35"), Decimal("0.30"), Decimal("0.20"), Decimal("0.15"))
    weight_basis = ("highest", "historical return")

    def weight_order(self, picks):
        """Highest return first."""
        return _by_return(picks)


class GrowthStrategy(Strategy):
    profile = GROWTH
    weights = (Decimal("0.40"), Decimal("0.30"), Decimal("0.20"), Decimal("0.10"))
    weight_basis = ("highest", "historical return")

    def weight_order(self, picks):
        """Highest return first."""
        return _by_return(picks)


def get_strategy(profile):
    """Return the strategy for a risk profile name."""
    strategies = {CONSERVATIVE: ConservativeStrategy, BALANCED: BalancedStrategy, GROWTH: GrowthStrategy}
    if profile not in strategies:
        raise ValueError(f"Unknown risk profile: {profile!r}")
    return strategies[profile]()
