"""Dauerhafte TCP-Verbindung zu einem D0-Lesekopf (z. B. WIZnet-Seriell-Ethernet-Wandler)."""
from __future__ import annotations

import asyncio
import logging
import re
import time
from collections.abc import Callable

_LOGGER = logging.getLogger(__name__)

OBIS = re.compile(r"(\d+-\d+:[\d.]+\*\d+|\d+\.\d+\.\d+)\(([^)]*)\)")
ENDE = re.compile(r"\r?\n!")


def telegramm_lesen(text: str) -> dict[str, str]:
    """Liest die OBIS-Werte eines Telegramms (ab '/')."""
    werte = {k: v for k, v in OBIS.findall(text)}
    kopf = text.lstrip().splitlines()[0] if text.strip() else ""
    if kopf.startswith("/"):
        werte["kennung"] = kopf[1:].strip()
    return werte


async def ein_telegramm(host: str, port: int, wartezeit: float = 15) -> dict[str, str]:
    """Verbindet kurz und liefert ein vollständiges Telegramm (für die Einrichtung)."""
    reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port), 5)
    try:
        puffer = ""
        ende = time.monotonic() + wartezeit
        while time.monotonic() < ende:
            daten = await asyncio.wait_for(reader.read(1024), max(0.1, ende - time.monotonic()))
            if not daten:
                break
            puffer += daten.decode("ascii", "replace")
            teile = ENDE.split(puffer)
            for teil in teile[:-1]:
                start = teil.rfind("/")
                if start >= 0:
                    werte = telegramm_lesen(teil[start:])
                    if werte:
                        return werte
        raise TimeoutError("kein vollständiges Telegramm empfangen")
    finally:
        writer.close()


class D0Hub:
    """Hält die Verbindung, merkt sich das letzte Telegramm und meldet es weiter."""

    def __init__(self, host: str, port: int, intervall: int) -> None:
        self.host, self.port, self.intervall = host, port, intervall
        self.werte: dict[str, str] = {}
        self.verbunden = False
        self.letztes_telegramm = 0.0
        self._lauscher: list[Callable[[], None]] = []
        self._task: asyncio.Task | None = None
        self._letzte_meldung = 0.0
        self._hoechst: dict[str, float] = {}

    @property
    def aktuell(self) -> bool:
        return self.verbunden and time.monotonic() - self.letztes_telegramm < max(60, 3 * self.intervall)

    def lauschen(self, cb: Callable[[], None]) -> Callable[[], None]:
        self._lauscher.append(cb)
        return lambda: self._lauscher.remove(cb)

    def _melden(self) -> None:
        self._letzte_meldung = time.monotonic()
        for cb in list(self._lauscher):
            cb()

    def starten(self, hass) -> None:
        self._task = hass.async_create_background_task(self._schleife(), "d0_zaehler")

    async def stoppen(self) -> None:
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    def _plausibel(self, werte: dict[str, str]) -> bool:
        """Zählerstände (kWh) dürfen nicht sinken."""
        neu = {}
        for k, v in werte.items():
            if ":1.8." in k or ":2.8." in k or k.startswith(("1.8.", "2.8.")):
                try:
                    zahl = float(v.split("*")[0])
                except ValueError:
                    return False
                if zahl < self._hoechst.get(k, 0):
                    return False
                neu[k] = zahl
        self._hoechst.update(neu)
        return True

    async def _schleife(self) -> None:
        pause = 5
        while True:
            writer = None
            try:
                reader, writer = await asyncio.wait_for(
                    asyncio.open_connection(self.host, self.port), 10)
                _LOGGER.info("Verbunden mit %s:%s", self.host, self.port)
                self.verbunden, pause, puffer = True, 5, ""
                while True:
                    daten = await asyncio.wait_for(reader.read(1024), 60)
                    if not daten:
                        raise ConnectionError("Gegenstelle hat die Verbindung geschlossen")
                    puffer += daten.decode("ascii", "replace")
                    teile = ENDE.split(puffer)
                    puffer = teile[-1][-4096:]
                    for teil in teile[:-1]:
                        start = teil.rfind("/")
                        if start < 0:
                            continue
                        werte = telegramm_lesen(teil[start:])
                        if not werte or not self._plausibel(werte):
                            continue
                        self.werte = werte
                        self.letztes_telegramm = time.monotonic()
                        if time.monotonic() - self._letzte_meldung >= self.intervall:
                            self._melden()
            except asyncio.CancelledError:
                raise
            except Exception as err:  # noqa: BLE001
                _LOGGER.warning("Verbindung zu %s:%s: %s – neuer Versuch in %s s",
                                self.host, self.port, err or type(err).__name__, pause)
            finally:
                self.verbunden = False
                if writer:
                    writer.close()
            self._melden()
            await asyncio.sleep(pause)
            pause = min(pause * 2, 120)
