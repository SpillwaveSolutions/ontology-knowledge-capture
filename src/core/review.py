"""applyReview(trusted event, steward roster) -> decision.

The event comes from a trusted review source (the test-only replay adapter in the
offline pilot). Nothing an ontology file or a caller says can stand in for it:
there is no parameter here that means "approved". A replay counts only in a state
folder made for tests. Real approvals are signed: see core/signed.py.
"""
from __future__ import annotations


class ReviewSource:
    """Trusted pull request history: authors, heads and the snapshot digest each head holds."""

    def __init__(self, replay: dict):
        if replay.get("adapter") != "rel001-test-replay":
            raise ValueError("unknown review adapter")
        self.adapter = replay["adapter"]
        self.repository = replay["repository"]
        self.prs = {p["number"]: p for p in replay["pull_requests"]}
        self.events = {e["event_id"]: e for e in replay["events"]}


def decide(event: dict, source: ReviewSource, roster: dict, local_digest: str | None,
           blocked: bool = False) -> dict:
    """Return a decision receipt for one review event.

    `local_digest` is the digest this core computed for the snapshot at the reviewed
    head. The event's digest, the review source's digest for that head and the
    local digest must all agree.
    """
    principals = roster["principals"]
    pr = source.prs.get(event["pr"])
    who = event["principal"]

    def out(outcome: str, reason: str) -> dict:
        return {
            "envelope": "onkc.decision/1", "adapter": source.adapter, "event_id": event["event_id"],
            "repository": event["repository"], "pr": event["pr"], "reviewed_head": event["reviewed_head"],
            "snapshot_digest": event["snapshot_digest"], "principal": who, "review_id": event["review_id"],
            "outcome": outcome, "reason": reason,
        }

    if pr is None or event["repository"] != source.repository:
        return out("refused:unknown-pr", "the review source has no such pull request")
    if who not in principals:
        return out("refused:unknown-principal", "the reviewer is not a known principal")
    if principals[who]["kind"] != "human":
        return out("refused:bot", "a machine cannot approve")
    if who == pr["author"]:
        return out("refused:self-review", "the author cannot review their own revision")
    if who not in roster["stewards"]:
        return out("refused:not-steward", "the reviewer is not a steward for this domain")
    if event["state"] != "active":
        return out("refused:dismissed", "the review was dismissed")
    if event["reviewed_head"] != pr["current_head"]:
        return out("refused:stale-head", "the review is for an older head")
    expected = pr["digest_by_head"].get(event["reviewed_head"])
    if event["snapshot_digest"] != expected or local_digest is None or local_digest != expected:
        return out("refused:digest-mismatch", "the reviewed digest does not match the snapshot at this head")
    decision = event["decision"]
    if decision == "APPROVED" and blocked:
        return out("refused:blocked-conflict", "the snapshot has a conflict with no disposition")
    if decision == "APPROVED":
        return out("approved", "steward approved this exact head and digest")
    if decision == "CHANGES_REQUESTED":
        return out("returned", "steward returned the revision for changes")
    if decision == "REJECTED":
        return out("rejected", "steward rejected the revision")
    return out("refused:unknown-decision", "unrecognized review decision")
