"""Tests for the CUK WiFi HA decoder."""

from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PACKAGE_PATH = ROOT / "custom_components" / "cuk_wifi_ha"


def _load_decoder():
    """Load the decoder module without importing Home Assistant."""
    custom_components = sys.modules.setdefault(
        "custom_components", types.ModuleType("custom_components")
    )
    if not hasattr(custom_components, "__path__"):
        custom_components.__path__ = []

    package = sys.modules.setdefault(
        "custom_components.cuk_wifi_ha", types.ModuleType("custom_components.cuk_wifi_ha")
    )
    package.__path__ = [str(PACKAGE_PATH)]

    const_name = "custom_components.cuk_wifi_ha.const"
    const_spec = importlib.util.spec_from_file_location(
        const_name, PACKAGE_PATH / "const.py"
    )
    assert const_spec is not None and const_spec.loader is not None
    const_module = importlib.util.module_from_spec(const_spec)
    sys.modules[const_name] = const_module
    const_spec.loader.exec_module(const_module)

    decoder_name = "custom_components.cuk_wifi_ha.decoder"
    decoder_spec = importlib.util.spec_from_file_location(
        decoder_name, PACKAGE_PATH / "decoder.py"
    )
    assert decoder_spec is not None and decoder_spec.loader is not None
    decoder_module = importlib.util.module_from_spec(decoder_spec)
    sys.modules[decoder_name] = decoder_module
    decoder_spec.loader.exec_module(decoder_module)
    return decoder_module


_decoder = _load_decoder()
decode_port_value = _decoder.decode_port_value
decode_handshake_value = _decoder.decode_handshake_value


resolve_protocol = _decoder.resolve_protocol


def test_idle_and_voltage_extension():
    idle = decode_port_value(0x00001300)
    assert not idle.in_use
    assert idle.protocol == "idle"
    assert idle.power == 0
    assert not decode_port_value(0x00000080).in_use


def test_ipad_sample():
    port = decode_port_value(0x95101503)
    assert port.in_use
    assert port.voltage == 14.9
    assert port.current == 1.6
    assert port.power == 23.84
    assert port.protocol_code == 0x15
    assert port.protocol == "unknown_0x15"
    high, low = decode_handshake_value(0x072D000F)
    assert high.protocol == "PD"
    assert high.protocol_code == 7
    assert high.raw_hex == "0x072D"
    assert high.power_raw == 45
    assert low.protocol is None
    assert low.power_raw == 15
    assert resolve_protocol(port, high) == "PD"
    assert resolve_protocol(port, low) == "unknown_0x15"
    assert resolve_protocol(port, None) == "unknown_0x15"


def test_nine_bit_voltage():
    for voltage, raw in [(28.0, 0x18101581), (36.0, 0x68101581), (48.0, 0xE0101581)]:
        port = decode_port_value(raw)
        assert port.in_use
        assert port.voltage == voltage
        assert port.current == 1.6
        assert port.power == round(voltage * 1.6, 2)


def test_all_vendor_handshake_codes():
    names = ["5V", "5V", "QC", "AFC", "FCP", "SCP", "PD", "PPS", "PPS", "UFCS", "DC", "AVS"]
    for code, name in enumerate(names, 1):
        high, low = decode_handshake_value((code << 24) | (45 << 16) | (code << 8) | 15)
        assert high.protocol == low.protocol == name
        assert high.power_raw == 45
        assert low.power_raw == 15


def test_handshake_zero_unknown_and_idle():
    high, low = decode_handshake_value(0)
    assert high.protocol is None and low.protocol is None
    high, low = decode_handshake_value(0xFE100C2D)
    assert high.protocol == "unknown_0xFE"
    assert low.protocol == "AVS"
    assert resolve_protocol(decode_port_value(0), low) == "idle"


def test_input_normalization():
    raw = 0xC81E0A01
    for value in [raw, str(raw), f"  {raw}.0\n", float(raw), raw - 2**32]:
        port = decode_port_value(value)
        assert port.raw_decimal == raw
        assert port.voltage == 20.0
        assert port.current == 3.0
        assert port.power == 60.0
    assert decode_handshake_value(str(0x072D000F))[0].protocol == "PD"


def test_max_uint32():
    port = decode_port_value(-1)
    assert port.raw_hex == "0xFFFFFFFF"
    assert port.voltage == 51.1
    assert port.current == 25.5
    assert port.in_use
