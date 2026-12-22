"""ONKC semantic core (ticket B): ingest, snapshot, review binding, resolve, compare.

Every public function returns plain JSON-compatible data. Envelopes carry
`"envelope": "onkc.<kind>/1"` so tickets C and D can rely on a versioned shape.
"""
__version__ = "0.1.1"
ENVELOPE_VERSION = 1
