"""Deterministic bus feasibility and consent-scoped cab proposal planning."""

from functools import lru_cache
from itertools import combinations

MINUTE = 60
MEETING_SLOT = 5 * MINUTE
PROPOSAL_HORIZON = 150 * MINUTE
EXACT_LIMIT = 12


def bus_plan(trip, rows, now):
    original_ready = trip["eta"] + trip["buffer"] * MINUTE
    ready = max(now, original_ready)
    latest = original_ready + trip["wait"] * MINUTE
    result = dict(ready=ready, latest=latest, bus=None, margin=None, cutoff=None)
    if now > latest:
        return dict(result, state="expired", reason="Your waiting window has ended.")

    candidates = []
    later = []
    for row in rows:
        if (
            row["stop_id"] != trip["stop"]
            or row["campus_id"] != trip.get("campus_id", "CAMPUS")
            or row["status"] != "active"
            or row["capacity_state"] == "full"
            or row["run_id"] in trip.get("skipped", [])
        ):
            continue
        cutoff = row["departure"] - row["cutoff_min"] * MINUTE
        if ready <= cutoff:
            if row["departure"] > latest:
                later.append(row)
            else:
                candidates.append((row, cutoff))
    if not candidates:
        if later:
            next_bus = min(later, key=lambda row: (row["departure"], row["run_id"]))
            return dict(result, state="waiting", nextBus=next_bus,
                        reason="The next reachable bus departs after your waiting window.")
        return dict(result, state="waiting", reason="No bus fits your pickup and waiting window.")

    def rank(candidate):
        row, cutoff = candidate
        return (
            row["run_id"] != trip.get("chosen"),
            cutoff - ready < 10 * MINUTE,
            row["departure"],
            row["run_id"],
        )

    row, cutoff = min(candidates, key=rank)
    margin = (cutoff - ready) // MINUTE
    if margin < 10 and row["run_id"] != trip.get("chosen"):
        return dict(result, state="tight", bus=row, cutoff=cutoff, margin=margin,
                    reason="Boarding is tight. Choose this bus explicitly to use the plan.")
    return dict(result, state="bus", bus=row, cutoff=cutoff, margin=margin,
                reason="This bus fits your pickup and waiting window. Seats are unverified.")


def _places(trip):
    return trip.get("places", {trip["stop"]: 0})


def _candidate(group, now, existing):
    if len(group) + sum(trip.get("large", False) for trip in group) > 3:
        return None
    members = [trip["id"] for trip in group]
    if any(set(members).intersection(trip.get("blocked", ())) for trip in group):
        return None
    transfers = [_places(trip) for trip in group]
    common = set.intersection(*(set(places) for places in transfers))
    latest = min(trip["latest"] for trip in group)
    options = []
    for stop in common:
        walks = [places[stop] for places in transfers]
        ready = max(trip["ready"] + walk * MINUTE for trip, walk in zip(group, walks))
        meet = ((max(ready, now + 1) + MEETING_SLOT - 1) // MEETING_SLOT) * MEETING_SLOT
        if now < meet <= min(latest, now + PROPOSAL_HORIZON):
            options.append((max(walks), sum(walks), meet, stop))
    if not options:
        return None
    member_set = frozenset(members)
    options.sort(key=lambda option: (*option[:3], (member_set, option[3], option[2]) not in existing,
                                     option[3]))
    worst, travel, meet, stop = options[0]
    proposal = dict(members=members, stop=stop, meet=meet,
                    options=[dict(stop=option[3], meet=option[2]) for option in options])
    wait = sum(meet - trip["ready"] for trip in group) - travel * MINUTE
    return (len(group), -wait, -worst, -travel, int((member_set, stop, meet) in existing)), proposal


def _components(trips):
    """Group trips that share a campus and are connected by approved stops."""
    by_place = {}
    for index, trip in enumerate(trips):
        for stop in _places(trip):
            by_place.setdefault((trip.get("campus_id", "CAMPUS"), stop), []).append(index)
    unseen = set(range(len(trips)))
    while unseen:
        first = min(unseen)
        unseen.remove(first)
        queue = [first]
        for index in queue:
            trip = trips[index]
            for stop in _places(trip):
                for peer in by_place.pop((trip.get("campus_id", "CAMPUS"), stop), []):
                    if peer in unseen:
                        unseen.remove(peer)
                        queue.append(peer)
        yield [trips[index] for index in sorted(queue)]


def _exact(trips, now, existing, excluded=None):
    by_member = [[] for _ in trips]
    for size in (2, 3):
        for indexes in combinations(range(len(trips)), size):
            candidate = _candidate([trips[index] for index in indexes], now, existing)
            if candidate and frozenset(candidate[1]["members"]) != excluded:
                mask = sum(1 << index for index in indexes)
                by_member[indexes[0]].append((mask, indexes, *candidate))

    @lru_cache(maxsize=None)
    def solve(available):
        if not available:
            return (0, 0, 0, 0, 0), (), ()
        pivot = (available & -available).bit_length() - 1
        best = solve(available ^ (1 << pivot))
        for mask, indexes, score, proposal in by_member[pivot]:
            if available & mask != mask:
                continue
            tail_score, tail_order, tail_proposals = solve(available ^ mask)
            total = tuple(left + right for left, right in zip(score, tail_score))
            order = (indexes, *tail_order)
            if total > best[0] or (total == best[0] and order < best[1]):
                best = total, order, (proposal, *tail_proposals)
        return best

    return solve((1 << len(trips)) - 1)[2]


def _greedy(trips, now, existing):
    remaining = sorted(trips, key=lambda trip: (trip["latest"], trip.get("requested", 0), trip["id"]))
    while len(remaining) >= 2:
        first = remaining.pop(0)
        peers = [trip for trip in remaining if _places(first).keys() & _places(trip).keys()][:24]
        best = None
        for size in (1, 2):
            for others in combinations(peers, size):
                candidate = _candidate([first, *others], now, existing)
                if candidate and (best is None or candidate[0] > best[0]):
                    best = candidate
        if best:
            proposal = best[1]
            remaining = [trip for trip in remaining if trip["id"] not in proposal["members"]]
            yield proposal


def match(trips, now, existing, alternatives=None):
    """Group eligible trips. Callers own eligibility, assignment locks and consent."""
    ordered = sorted(trips, key=lambda trip: (trip.get("requested", 0), trip["id"]))
    previous = {(frozenset(group["members"]), group["stop"], group["meet"])
                for group in existing}
    proposals = []
    replaceable = []
    for component in _components(ordered):
        approximate = len(component) > EXACT_LIMIT
        solver = _greedy if approximate else _exact
        start = len(proposals)
        for proposal in solver(component, now, previous):
            proposals.append(dict(proposal, approximate=approximate))
        if len(component) <= 8 and start < len(proposals):
            replaceable.append((component, start, len(proposals)))
    if alternatives is not None and not any(group["approximate"] for group in proposals):
        for component, start, end in replaceable:
            count = sum(len(group["members"]) for group in proposals[start:end])
            for omitted in proposals[start:end]:
                substitute = [dict(group, approximate=False) for group in
                              _exact(component, now, previous, frozenset(omitted["members"]))]
                alternative = proposals[:start] + substitute + proposals[end:]
                if sum(len(group["members"]) for group in substitute) == count and alternative not in alternatives:
                    alternatives.append(alternative)
                    if len(alternatives) >= 4:
                        return proposals
    return proposals

