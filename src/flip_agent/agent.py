"""The evaluation engine: listing + comps -> profit math -> BUY / WATCH / PASS."""

from __future__ import annotations

from .config import Settings
from .fees import get_fee_schedule
from .models import Comp, Evaluation, Listing
from .pricing import estimate_price, match_comps

_CONFIDENCE_WEIGHT = {"high": 1.0, "medium": 0.8, "low": 0.55, "none": 0.0}


def evaluate(
    listing: Listing,
    comps: list[Comp],
    settings: Settings | None = None,
    platform: str | None = None,
) -> Evaluation:
    s = settings or Settings()
    platform = (platform or s.sell_platform).lower()
    fee_schedule = get_fee_schedule(platform, s.fees)

    matched = match_comps(listing, comps, s.min_similarity, s.max_comp_age_days)
    est = estimate_price(matched)

    sale_price = est.value
    sale_fees = fee_schedule.fee_for(sale_price)
    shipping_out = 0.0 if platform in ("facebook", "local") else s.shipping_for(listing.category)
    net = round(sale_price - sale_fees - shipping_out, 2)
    cost = listing.total_cost
    profit = round(net - cost, 2)
    roi = round(profit / cost, 4) if cost > 0 else 0.0

    reasons: list[str] = []
    if est.confidence == "none":
        decision = "PASS"
        reasons.append("No matching sold comps found")
    else:
        reasons.append(
            f"{est.comp_count} comps, median ${est.value:,.2f} "
            f"(range ${est.low:,.2f}-${est.high:,.2f}), {est.confidence} confidence"
        )
        if est.basis == "asking":
            reasons[-1] = (
                f"{est.comp_count} current listings, estimate ${est.value:,.2f} (low end of "
                f"${est.low:,.2f}-${est.high:,.2f} asking prices), {est.confidence} confidence"
            )
            reasons.append("No sold prices available, so this assumes you undercut current listings")
        if profit >= s.min_profit and roi >= s.min_roi:
            decision = "BUY"
            reasons.append(f"Profit ${profit:,.2f} and ROI {roi:.0%} clear your targets")
        elif profit > 0 and roi >= s.watch_roi:
            decision = "WATCH"
            reasons.append(f"Profitable (${profit:,.2f}, {roi:.0%}) but below your targets; try negotiating")
        else:
            decision = "PASS"
            reasons.append(f"Profit ${profit:,.2f} / ROI {roi:.0%} is too thin")

        if decision == "BUY" and est.confidence == "low":
            decision = "WATCH"
            reasons.append("Downgraded: too few comps to trust the estimate")
        if est.low and (est.low - sale_fees - shipping_out - cost) < 0 and decision == "BUY":
            reasons.append("Note: you'd lose money if it sells at the low end of the range")

    # Score 0-100: ROI drives it, scaled by confidence, with a small bonus for dollar profit.
    roi_part = max(0.0, min(roi, 1.5)) / 1.5 * 80
    profit_part = max(0.0, min(profit, 200.0)) / 200.0 * 20
    score = round((roi_part + profit_part) * _CONFIDENCE_WEIGHT[est.confidence], 1)

    return Evaluation(
        listing=listing,
        estimate=est,
        platform=platform,
        sale_fees=sale_fees,
        shipping_out=shipping_out,
        net_proceeds=net,
        profit=profit,
        roi=roi,
        score=score,
        decision=decision,
        reasons=reasons,
    )


def max_buy_price(
    listing: Listing,
    comps: list[Comp],
    settings: Settings | None = None,
    platform: str | None = None,
) -> float:
    """The highest price you could pay and still hit both profit and ROI targets."""
    s = settings or Settings()
    platform = (platform or s.sell_platform).lower()
    fee_schedule = get_fee_schedule(platform, s.fees)
    est = estimate_price(match_comps(listing, comps, s.min_similarity, s.max_comp_age_days))
    if est.confidence == "none":
        return 0.0
    shipping_out = 0.0 if platform in ("facebook", "local") else s.shipping_for(listing.category)
    net = est.value - fee_schedule.fee_for(est.value) - shipping_out
    # cost must satisfy: net - cost >= min_profit  and  (net - cost) / cost >= min_roi
    by_profit = net - s.min_profit
    by_roi = net / (1 + s.min_roi)
    max_total = min(by_profit, by_roi) - listing.shipping_in
    return round(max(0.0, max_total), 2)


def scan(
    listings: list[Listing],
    comps: list[Comp],
    settings: Settings | None = None,
    platform: str | None = None,
) -> list[Evaluation]:
    """Evaluate every listing and sort best-first."""
    results = [evaluate(l, comps, settings, platform) for l in listings]
    order = {"BUY": 0, "WATCH": 1, "PASS": 2}
    results.sort(key=lambda e: (order[e.decision], -e.score))
    return results
