"""Tests für das Lesen der Telegramme (nur Standardbibliothek)."""
import asyncio
import importlib.util
import pathlib

PFAD = pathlib.Path(__file__).parents[1] / "custom_components" / "d0_zaehler" / "hub.py"
spec = importlib.util.spec_from_file_location("d0_hub", PFAD)
hub = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hub)

# Beispieltelegramm (ausgedachte Werte, Aufbau wie bei einem Hager eHZ)
TELEGRAMM = (
    "/HAG5eHZ010C_EHZ1ZA22\r\n\r\n"
    "1-0:0.0.0*255(1234567)\r\n"
    "1-0:1.8.1*255(012345.6789*kWh)\r\n"
    "1-0:2.8.1*255(004321.1234*kWh)\r\n"
    "1-0:96.5.5*255(80)\r\n"
    "0-0:96.1.255*255(0000001234567)\r\n"
    "!\r\n"
)


def test_telegramm_lesen():
    w = hub.telegramm_lesen(TELEGRAMM)
    assert w["kennung"] == "HAG5eHZ010C_EHZ1ZA22"
    assert w["1-0:1.8.1*255"] == "012345.6789*kWh"
    assert w["1-0:2.8.1*255"] == "004321.1234*kWh"
    assert w["1-0:96.5.5*255"] == "80"


def test_zaehlerstand_darf_nicht_sinken():
    h = hub.D0Hub("x", 1, 10)
    assert h._plausibel({"1-0:1.8.1*255": "100.0*kWh"})
    assert h._plausibel({"1-0:1.8.1*255": "100.5*kWh"})
    assert not h._plausibel({"1-0:1.8.1*255": "99.0*kWh"})
    assert not h._plausibel({"1-0:1.8.1*255": "kaputt*kWh"})


def test_ein_telegramm_von_server():
    async def lauf():
        async def senden(reader, writer):
            # Mitten im Telegramm einsteigen, dann ein vollständiges senden
            writer.write(b"*255(000.1*kWh)\r\n!\r\n" + TELEGRAMM.encode())
            await writer.drain()
            await asyncio.sleep(0.5)
            writer.close()

        server = await asyncio.start_server(senden, "127.0.0.1", 0)
        port = server.sockets[0].getsockname()[1]
        async with server:
            return await hub.ein_telegramm("127.0.0.1", port, wartezeit=3)

    w = asyncio.run(lauf())
    assert w["kennung"].startswith("HAG")
    assert "1-0:1.8.1*255" in w
