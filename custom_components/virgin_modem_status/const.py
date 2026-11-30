"""Constants for the Virgin Modem Status integration."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "virgin_modem_status"

DEFAULT_HOST: Final = "192.168.100.1"
DEFAULT_SCAN_INTERVAL: Final = 90  # seconds
MIN_SCAN_INTERVAL: Final = 30  # seconds

ROUTER_STATUS_PATH: Final = "/getRouterStatus"

# DOCSIS event table (docsDevEventTable, RFC 4639): column prefixes, row index appended.
OID_EVENT_TIME: Final = "1.3.6.1.2.1.69.1.5.8.1.2."  # docsDevEvLastTime
OID_EVENT_LEVEL: Final = "1.3.6.1.2.1.69.1.5.8.1.5."  # docsDevEvLevel
OID_EVENT_TEXT: Final = "1.3.6.1.2.1.69.1.5.8.1.7."  # docsDevEvText

# docsDevEvLevel values. Lower numbers are more severe.
DOCSIS_LEVELS: Final[dict[int, str]] = {
    1: "emergency",
    2: "alert",
    3: "critical",
    4: "error",
    5: "warning",
    6: "notice",
    7: "information",
    8: "debug",
}

# Event text fragments that indicate loss of (or degraded) service.
# Matched case-insensitively with hyphens treated as spaces ("T3 time-out" == "T3 time out").
TROUBLE_KEYWORDS: Final = (
    "partial service",
    "loss of sync",
    "no ranging response",
    "retries exhausted",
    "t3 time out",
    "t4 time out",
    "sync timing",
    "lost mdd timeout",
)

# Fired on the event bus for every new DOCSIS log entry; described in the logbook.
EVENT_DOCSIS: Final = f"{DOMAIN}_event"

# How many recent events to expose as a sensor attribute.
RECENT_EVENTS_ATTR_LIMIT: Final = 10
