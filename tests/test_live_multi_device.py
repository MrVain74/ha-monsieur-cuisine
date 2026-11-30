"""Zwei Geräte im Konto (Smart MC3.0 + Compact MC0.5): Live-Status getrennt je Gerät."""
import json

from test_live_reconnect import NS, _coord

DeviceStatus = NS["DeviceStatus"]


def _meldung(dev, model, extra):
    return DeviceStatus(device_id=dev, device_model=model, iot_connection_status="CONNECT",
                        extra_info=json.dumps(extra), hex_command="")


def test_compact_und_smart_getrennt():
    c = _coord()
    c._verarbeiten(_meldung("MCCompact1", "MC0.5",
                            {"temperatureValue": 50, "speedLevel": 1,
                             "remainingTime": 90000, "totalTime": 120000}))
    c._verarbeiten(_meldung("MCSmart1", "MC3.0", {"temperature": 100, "speed": 3}))
    assert set(c.data) == {"MCCompact1", "MCSmart1"}
    compact = c.data["MCCompact1"]
    assert compact.speed == 1.0
    assert compact.remaining_seconds == 90
    assert c.data["MCSmart1"].speed == 3.0
    assert not c.stale("MCCompact1") and not c.stale("MCSmart1")
    assert c.stale("unbekannt")


def test_fremdes_modell_weiter_ignoriert():
    c = _coord()
    c._verarbeiten(_meldung("X", "MC9.9", {"speed": 2}))
    assert c.data is None


# Echte Compact-Rahmen (2 min, 50 °C, Stufe 1): läuft, danach beendet.
_EXTRA = '{"command":1,"commandType":"START","cookMode":3,"timeStamp":1796040432641}'
_LAEUFT = ('{"main":"5AA5D910004E000D00020701FFFFFFFF0000010203780000020202000103020301320005'
           '020102070206000000000000080203010000090201010E020100110203210000100205FFFFFFFF000B'
           '020100060203000000","footer":"25000000000000000000000000000000"}')
_FERTIG = ('{"main":"5AA50B10004E000D00020701FFFFFFFF0000010203000000020202000003020301000005'
           '020100070206000000000000080203010000090201010E020100110203000000100205FFFFFFFF000B'
           '020100060203000000","footer":"45000000000000000000000000000000"}')


def test_compact_zustand_und_stufe_aus_tlv():
    decode_status = NS["decode_status"]
    st = decode_status(_LAEUFT, _EXTRA, "MC0.5")
    assert st.command_type == "running"
    assert st.speed == 1.0
    assert st.target_temp == 50
    assert st.remaining_seconds == 33 and st.total_seconds == 120
    # Nach dem Ende bleibt extraInfo auf START, der Rahmen nicht.
    assert decode_status(_FERTIG, _EXTRA, "MC0.5").command_type == "prepare"


def test_ohne_modell_unveraendert():
    st = NS["decode_status"](_LAEUFT, _EXTRA)
    assert st.command_type == "start" and st.speed == 0.5
