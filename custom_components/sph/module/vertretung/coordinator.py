from __future__ import annotations

from datetime import timedelta
import logging

from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from ...api.client import SphAuthClient
from ...api.substitutions import filter_substitution_days, visible_notes
from ...const import (
    CONF_CALENDAR_HIDDEN_TERMS,
    CONF_MODULE_VERTRETUNG,
    CONF_UPDATE_INTERVAL,
    DEFAULT_CALENDAR_HIDDEN_TERMS,
    DEFAULT_MODULE_ENABLED,
    DEFAULT_UPDATE_INTERVAL,
)
from .client import SphVertretungClient

_LOGGER = logging.getLogger(__name__)


class SphVertretungCoordinator(DataUpdateCoordinator):
    """Coordinator for the SPH substitution plan module."""

    def __init__(self, hass, entry, auth: SphAuthClient):
        self.entry = entry
        self.client = SphVertretungClient(auth)
        self.enabled = bool(entry.data.get(CONF_MODULE_VERTRETUNG, DEFAULT_MODULE_ENABLED))
        self._last_successful_data = None
        self._timetable = None
        super().__init__(
            hass,
            logger=_LOGGER,
            name="Schulportal Hessen Vertretungsplan",
            update_interval=(
                timedelta(minutes=int(entry.data.get(CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL)))
                if self.enabled
                else None
            ),
        )

    @property
    def last_successful_data(self):
        return self._last_successful_data

    def attach_timetable(self, timetable) -> None:
        """Use the child's own timetable to drop entries of foreign courses."""
        self._timetable = timetable

    @property
    def child_data(self) -> dict:
        """Return the plan reduced to what concerns the child.

        Entries are matched against the child's own timetable (see
        ``api/substitutions.py``); notes containing a hidden calendar term
        and repeated notes are dropped.
        """
        data = self.data or self._last_successful_data or {}
        if not isinstance(data, dict):
            return {}
        timetable = self._timetable
        timetable_data = {}
        if timetable is not None:
            timetable_data = (
                timetable.data
                or getattr(timetable, "last_successful_data", None)
                or {}
            )
        hidden_terms = self.entry.data.get(
            CONF_CALENDAR_HIDDEN_TERMS, DEFAULT_CALENDAR_HIDDEN_TERMS
        )
        days = filter_substitution_days(
            data.get("tage") or [],
            timetable_data.get("own") or [],
            timetable_data.get("klasse", ""),
        )
        return dict(
            data,
            tage=[
                dict(day, hinweise=visible_notes(day.get("hinweise"), hidden_terms))
                for day in days
            ],
        )

    async def _async_update_data(self):
        if not self.enabled:
            return {}
        try:
            data = await self.hass.async_add_executor_job(self.client.get_substitutions)
            if not isinstance(data, dict):
                raise ValueError("Vertretungsplan-Antwort enthält keine gültigen Daten.")
            self._last_successful_data = data
            return data
        except Exception as err:
            if self._last_successful_data is not None:
                _LOGGER.warning(
                    "SPH: Vertretungsplan konnte nicht aktualisiert werden (%s); letzte erfolgreich geladene Daten bleiben erhalten.",
                    err,
                )
            raise UpdateFailed(str(err)) from err
