# rota.py

Write `rota.py` (standard library only, Python 3.10) with `next_fire(rule: str, after: datetime) -> datetime | None`: the first firing strictly later than the instant `after` (an aware datetime in any zone), as an aware datetime in the rule's zone, or None when there is none.

    every [N] day|week|month [on LIST] at HH:MM[,HH:MM...] in ZONE from DATE [until DATE] [except DATE[,DATE...]]

- Clauses come in this order. Keywords and weekday names ignore case, `days`/`weeks`/`months` are accepted, spaces may repeat and may follow a comma. ZONE is an IANA name. DATE is YYYY-MM-DD. N defaults to 1. Anything else raises ValueError: N of 0, an unknown zone, 24:00, `until` earlier than `from`, a missing clause.
- No firing is before the `from` date or after the `until` date; both days are included, as local dates in ZONE.
- day: every N days counted from `from`. `on` is not allowed.
- week: weeks run Monday to Sunday; week 0 is the one that contains `from`, and every Nth week counts. LIST is `mon`..`sun`; without it, the weekday of `from`.
- month: every N months counted from the month of `from`. LIST holds day numbers 1..31 or `last`; without it, the day of `from`. A month without that day skips it (it is never moved to another day).
- `except` drops those local dates. It does not change the counting.
- A local time skipped by a clock change fires at the first instant after the gap (02:30 in a 02:00-03:00 gap fires at 03:00). Firings at the same instant are one firing. A local time that happens twice fires once, at the first.
- Any call returns within 2 seconds, however far `after` is from `from`, and when the rule can never fire. Years go up to 9999.
