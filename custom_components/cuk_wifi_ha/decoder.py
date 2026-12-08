"""Decode helpers for CUKTECH TA1208 AP01 port values."""

from __future__ import annotations

from dataclasses import dataclass

from .const import HANDSHAKE_PROTOCOL_MAP


@dataclass(slots=True, frozen=True)
class PortDecodeResult:
    """Decoded data for one charging port."""

    raw_decimal: int
    raw_hex: str
    in_use: bool
    protocol_code: int
    protocol: str
    current: float
    voltage: float
    power: float
    byte_0: int
    byte_1: int
    byte_2: int
    byte_3: int


def _normalize_raw_value(raw_value: str | int | float) -> int:
    """Normalize a Home Assistant state value into uint32."""
    if isinstance(raw_value, str):
        value = int(float(raw_value.strip()))
    elif isinstance(raw_value, float):
        value = int(raw_value)
    else:
        value = int(raw_value)

    return value & 0xFFFFFFFF


def decode_port_value(raw_value: str | int | float) -> PortDecodeResult:
    """Decode a raw uint32 port value."""
    raw_decimal = _normalize_raw_value(raw_value)

    byte_0 = raw_decimal & 0xFF
    byte_1 = (raw_decimal >> 8) & 0xFF
    byte_2 = (raw_decimal >> 16) & 0xFF
    byte_3 = (raw_decimal >> 24) & 0xFF

    in_use = (byte_0 & 0x7F) != 0

    if not in_use:
        return PortDecodeResult(
            raw_decimal=raw_decimal,
            raw_hex=f"0x{raw_decimal:08X}",
            in_use=False,
            protocol_code=byte_1,
            protocol="idle",
            current=0.0,
            voltage=0.0,
            power=0.0,
            byte_0=byte_0,
            byte_1=byte_1,
            byte_2=byte_2,
            byte_3=byte_3,
        )

    current = round(byte_2 / 10.0, 1)
    voltage = (byte_3 | ((byte_0 >> 7) << 8)) / 10.0
    power = round(voltage * current, 2)

    return PortDecodeResult(
        raw_decimal=raw_decimal,
        raw_hex=f"0x{raw_decimal:08X}",
        in_use=True,
        protocol_code=byte_1,
        protocol=f"unknown_0x{byte_1:02X}",
        current=current,
        voltage=voltage,
        power=power,
        byte_0=byte_0,
        byte_1=byte_1,
        byte_2=byte_2,
        byte_3=byte_3,
    )


@dataclass(slots=True, frozen=True)
class HandshakePortResult:
    """Negotiated protocol and raw power byte for one port."""

    raw_hex: str
    protocol_code: int
    protocol: str | None
    power_raw: int


def _decode_handshake_port(value: int) -> HandshakePortResult:
    """Decode an 8-bit enum followed by an unscaled power byte."""
    code = (value >> 8) & 0xFF
    return HandshakePortResult(
        raw_hex=f"0x{value:04X}",
        protocol_code=code,
        protocol=(
            HANDSHAKE_PROTOCOL_MAP.get(code, f"unknown_0x{code:02X}")
            if code else None
        ),
        power_raw=value & 0xFF,
    )


def decode_handshake_value(
    raw_value: str | int | float,
) -> tuple[HandshakePortResult, HandshakePortResult]:
    """Decode the high and low port pairs (C1/C2 or C3/A)."""
    value = _normalize_raw_value(raw_value)
    return _decode_handshake_port(value >> 16), _decode_handshake_port(value & 0xFFFF)


def resolve_protocol(
    port: PortDecodeResult, handshake: HandshakePortResult | None
) -> str:
    """Use the handshake enum rather than guessing from the port byte."""
    if not port.in_use:
        return "idle"
    if handshake is not None and handshake.protocol is not None:
        return handshake.protocol
    return port.protocol
