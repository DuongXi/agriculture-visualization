"""Reference calculations for explicitly versioned, bounded harvest inputs."""
from dataclasses import dataclass
from datetime import date, timedelta
from math import isfinite


def normalize(area, area_unit, production, production_unit):
    ha = area * {"ha": 1, "kha": 1000}[area_unit]
    tonnes = production * {"t": 1, "kt": 1000}[production_unit]
    if not (isfinite(ha) and ha > 0 and isfinite(tonnes) and tonnes >= 0 and isfinite(10 * (tonnes / ha))):
        raise ValueError("invalid rice measurement")
    return dict(area_ha=ha, production_t=tonnes, yield_t_ha=tonnes / ha, yield_quintals_ha=10 * (tonnes / ha))


@dataclass(frozen=True)
class Harvest:
    province: str
    boundary: str
    region: str
    calendar: str
    season: str
    year: int
    start: date
    end: date
    area_ha: float
    production_t: float


def compare(release, harvests, rain):
    """Rain keyed by dated geography and date, in verified daily mm."""
    facts = {}
    regional = {}
    for h in harvests:
        key = (h.province, h.season, h.year)
        if key in facts or h.end.year != h.year or h.start > h.end:
            raise ValueError("duplicate or invalid harvest")
        row = normalize(h.area_ha, "ha", h.production_t, "t")
        expected = (h.end - h.start).days + 1
        values = [rain.get((h.boundary, h.start + timedelta(days=i))) for i in range(expected)]
        valid = [v for v in values if v is not None and isfinite(v) and v >= 0]
        row.update(
            release=release,
            province=h.province,
            year=h.year,
            season=h.season,
            rainfall_mm=sum(valid) if valid else None,
            valid_days=len(valid),
            expected_days=expected,
            coverage="complete" if len(valid) == expected else "partial" if valid else "missing",
        )
        facts[key] = (h, row)
        group = (h.region, h.calendar, h.season, h.year)
        area, production = regional.get(group, (0, 0))
        regional[group] = (area + h.area_ha, production + h.production_t)
    for h, row in facts.values():
        prior = facts.get((h.province, h.season, h.year - 1))
        status = "missing_prior"
        previous = None
        if prior:
            p, old = prior
            status = "incomparable"
            if (p.boundary, p.calendar, p.region) == (h.boundary, h.calendar, h.region):
                status = "comparable"
                previous = old["yield_t_ha"]
        delta = None if previous is None else row["yield_t_ha"] - previous
        row.update(status=status, prior_yield=previous, difference=delta, decline=None if delta is None else delta < 0)
    return [row for _, row in facts.values()], {k: t / a for k, (a, t) in regional.items()}
