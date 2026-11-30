"""Client for the Virgin Media Hub status endpoint.

This module has no Home Assistant imports so it can be tested on its own.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, tzinfo
import json
import logging
import re
from typing import Any

from aiohttp import ClientError, ClientSession, ClientTimeout

from .const import (
    DOCSIS_LEVELS,
    OID_EVENT_LEVEL,
    OID_EVENT_TEXT,
    OID_EVENT_TIME,
    ROUTER_STATUS_PATH,
    TROUBLE_KEYWORDS,
)

_LOGGER = logging.getLogger(__name__)

DEFAULT_TIMEOUT = 10  # seconds
MAX_STATE_LENGTH = 255  # Home Assistant limit for an entity state

_TIME_FORMATS = (
    "%d/%m/%Y %H:%M:%S",  # Virgin Hub: 30/11/2026 10:35:5
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%dT%H:%M:%S",
)
# Everything from the first ";KEY=" onwards (CM-MAC, CMTS-MAC, CM-QOS, ...).
_EVENT_SUFFIX = re.compile(r";\s*[A-Z][A-Z0-9-]*=.*$", re.DOTALL)


class VirginApiError(Exception):
    """The modem returned something we could not use."""


class VirginApiConnectionError(VirginApiError):
    """The modem could not be reached."""


@dataclass(frozen=True)
class DocsisEvent:
    """One row of the modem's DOCSIS event log."""

    index: int
    time_text: str
    time: datetime | None
    level: int | None
    message: str

    @property
    def priority(self) -> str | None:
        """Return the DOCSIS level as a name, e.g. ``critical``."""
        return DOCSIS_LEVELS.get(self.level) if self.level is not None else None

    @property
    def is_problem(self) -> bool:
        """Return True if the event indicates degraded or lost service."""
        text = self.message.lower().replace("-", " ")
        return any(keyword in text for keyword in TROUBLE_KEYWORDS)

    @property
    def key(self) -> tuple[str, str]:
        """Return a key that identifies this event across polls."""
        return (self.time_text, self.message)

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable representation."""
        return {
            "time": self.time.isoformat() if self.time else self.time_text,
            "priority": self.priority,
            "level": self.level,
            "message": self.message,
            "problem": self.is_problem,
        }


class VirginApi:
    """Read the DOCSIS event log from a Virgin Media Hub."""

    def __init__(
        self,
        host: str,
        session: ClientSession,
        *,
        time_zone: tzinfo | None = None,
        timeout: float = DEFAULT_TIMEOUT,
    ) -> None:
        """Initialise the client."""
        self.host = host
        self._url = f"http://{host}{ROUTER_STATUS_PATH}"
        self._session = session
        self._time_zone = time_zone
        self._timeout = ClientTimeout(total=timeout)

    async def async_get_events(self) -> list[DocsisEvent]:
        """Fetch the event log, oldest first."""
        try:
            async with self._session.get(self._url, timeout=self._timeout) as resp:
                resp.raise_for_status()
                raw = await resp.text()
        except (TimeoutError, ClientError) as err:
            raise VirginApiConnectionError(
                f"Error fetching {self._url}: {err!r}"
            ) from err

        return parse_events(raw, self._time_zone)


def parse_events(raw: str, time_zone: tzinfo | None = None) -> list[DocsisEvent]:
    """Parse a status response (JSON OID map, JSON list, or HTML table)."""
    text = (raw or "").lstrip()
    if not text:
        raise VirginApiError("Empty response from modem")

    rows: list[tuple[int, str, str, str]] = []
    if text[0] in "{[":
        try:
            data = json.loads(text)
        except ValueError as err:
            raise VirginApiError(f"Invalid JSON from modem: {err}") from err
        rows = _rows_from_json(data)
    else:
        rows = _rows_from_html(text)

    events = [
        DocsisEvent(
            index=idx,
            time_text=time_text,
            time=_parse_time(time_text, time_zone),
            level=_parse_level(level),
            message=_clean_message(message),
        )
        for idx, time_text, level, message in rows
        if time_text or message
    ]
    _LOGGER.debug("Parsed %d DOCSIS events", len(events))
    return events


def _rows_from_json(data: Any) -> list[tuple[int, str, str, str]]:
    if isinstance(data, dict):
        rows = _rows_from_oid_map(data)
        if rows:
            return rows
        for key in ("events", "EventLog", "docsis_events", "docsisLog", "log"):
            if isinstance(data.get(key), list):
                return _rows_from_list(data[key])
        for key in ("data", "status", "result"):
            if isinstance(data.get(key), (dict, list)):
                return _rows_from_json(data[key])
        return []
    if isinstance(data, list):
        return _rows_from_list(data)
    return []


def _rows_from_oid_map(data: dict[str, Any]) -> list[tuple[int, str, str, str]]:
    indexes: set[int] = set()
    for key in data:
        for prefix in (OID_EVENT_TIME, OID_EVENT_TEXT):
            if key.startswith(prefix) and key[len(prefix) :].isdigit():
                indexes.add(int(key[len(prefix) :]))
    return [
        (
            i,
            str(data.get(f"{OID_EVENT_TIME}{i}", "")).strip(),
            str(data.get(f"{OID_EVENT_LEVEL}{i}", "")).strip(),
            str(data.get(f"{OID_EVENT_TEXT}{i}", "")).strip(),
        )
        for i in sorted(indexes)
    ]


def _rows_from_list(items: list[Any]) -> list[tuple[int, str, str, str]]:
    def first(item: dict[str, Any], *keys: str) -> str:
        for key in keys:
            if item.get(key) not in (None, ""):
                return str(item[key]).strip()
        return ""

    return [
        (
            i,
            first(item, "time", "timestamp", "date", "datetime"),
            first(item, "level", "priority", "pri", "severity"),
            first(item, "message", "text", "event"),
        )
        for i, item in enumerate(items, start=1)
        if isinstance(item, dict)
    ]


_TIME_LIKE = re.compile(
    r"(?:\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{2,4})[ T]\d{1,2}:\d{2}:\d{1,2}"
)


def _rows_from_html(html: str) -> list[tuple[int, str, str, str]]:
    """Best-effort parse of an HTML event table (time, [priority], message)."""
    text = re.sub(r"\s+", " ", html)
    if "password" in text.lower() and re.search(r"log ?in|sign in", text, re.I):
        raise VirginApiError("Modem returned a login page instead of status data")

    def strip_tags(value: str) -> str:
        return re.sub(r"<[^>]+>", "", value).strip()

    rows: list[tuple[int, str, str, str]] = []
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", text, flags=re.I):
        cells = [
            strip_tags(c)
            for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, flags=re.I)
        ]
        if len(cells) < 2:
            continue
        first, middle, last = cells[0], cells[1] if len(cells) > 2 else "", cells[-1]
        if not _TIME_LIKE.search(first) and _TIME_LIKE.search(middle):
            first, middle = middle, first
        if not _TIME_LIKE.search(first) or not last:
            continue
        rows.append((len(rows) + 1, first, middle, last))
    return rows


def _parse_time(value: str, time_zone: tzinfo | None) -> datetime | None:
    for fmt in _TIME_FORMATS:
        try:
            parsed = datetime.strptime(value, fmt)
        except ValueError:
            continue
        return parsed.replace(tzinfo=time_zone) if time_zone else parsed
    return None


def _parse_level(value: str) -> int | None:
    value = value.strip().lower()
    if value.isdigit():
        return int(value)
    for level, name in DOCSIS_LEVELS.items():
        if value and name.startswith(value):
            return level
    return None


def _clean_message(message: str) -> str:
    """Drop the trailing MAC/QoS details and keep the message within state limits."""
    cleaned = _EVENT_SUFFIX.sub("", message).strip() or message.strip()
    return cleaned[:MAX_STATE_LENGTH]
