"""Typed data models for device state."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from . import const
from .layouts import LAYOUT_STANDARD, DpLayout


@dataclass(slots=True, kw_only=True, frozen=True)
class DeviceState:
    """Snapshot of all known DPs at a point in time. Missing DPs are None."""

    power: bool | None = None
    # Temperatures are float because some OEM firmware reports tenths or
    # hundredths of a degree (scaled by the layout's divisors → e.g. 27.7);
    # whole-°C firmware keeps an int (divisor 1, no division). See DpLayout.
    temp_set: float | None = None
    temp_current: float | None = None
    mode: str | None = None
    fault: int | None = None
    suction_temp: float | None = None
    ambient_temp: float | None = None
    pool_temp: float | None = None
    discharge_temp: float | None = None
    inlet_temp: float | None = None
    outlet_temp: float | None = None
    outdoor_coil_temp: float | None = None
    indoor_coil_temp: float | None = None
    ipm_temp: float | None = None
    target_frequency: int | None = None
    actual_frequency: int | None = None
    eev_steps: int | None = None
    fan_speed: int | None = None
    aux_valve_opening: int | None = None
    water_pump: bool | None = None
    water_pump_rpm: int | None = None
    condensing_temp: float | None = None
    evaporating_temp: float | None = None
    superheat: int | None = None
    compressor_load: int | None = None
    total_hours: int | None = None
    target_superheat: int | None = None
    target_condensing: int | None = None
    ac_voltage: int | None = None
    # float when the layout's ac_current_divisor scales tenths-of-an-amp
    # firmware down; whole-amp firmware keeps an int here. See DpLayout.
    ac_current: float | int | None = None
    # True/False only when the layout maps a DP for it (wire value 1 = True,
    # any other int = False); None on firmware that doesn't expose it.
    defrosting: bool | None = None
    # Installer-menu config setpoints (Nano Fi 3kW, issue #19 follow-up).
    # None unless the layout maps a DP for it.
    heating_time: int | None = None
    defrost_time_limit: int | None = None
    defrost_cutout_temp: int | None = None
    heating_start_hysteresis: int | None = None
    heating_end_hysteresis: int | None = None
    cooling_start_hysteresis: int | None = None
    cooling_end_hysteresis: int | None = None
    defrost_temp: int | None = None
    max_temp_limit: int | None = None
    min_temp_limit: int | None = None
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dps(
        cls, dps: dict[str, Any], *, layout: DpLayout = LAYOUT_STANDARD
    ) -> DeviceState:
        """Build a DeviceState from a Tuya `dps` mapping (string keys).

        ``layout`` maps the diagnostic/sensor fields onto wire DP numbers; it
        defaults to the legacy layout so existing callers are unaffected. A
        firmware that does not expose a field sets it to ``None`` in the layout,
        which yields ``None`` here regardless of what the wire carries.

        Coerces each DP through a type filter rather than trusting the wire
        payload — a malformed frame or a firmware that ships a string where we
        expect an int would otherwise propagate into entity arithmetic and break
        consumers in surprising ways. The defensive choice for a DP whose value
        does not match its declared type is to expose it as None and keep the
        raw dict intact for diagnostics.
        """

        def _bool(dp: int | None) -> bool | None:
            if dp is None:
                return None
            value = dps.get(str(dp))
            return value if isinstance(value, bool) else None

        def _pump(dp: int | None) -> bool | None:
            # Some firmware variants send the pump DP as an integer rather
            # than a bool. Accept both: treat non-zero int as True, zero as
            # False. (This reader was added for an FI 150 dump whose DP 111
            # read 320 — that DP turned out to be the main EEV opening, not
            # the pump, and LAYOUT_SILVERLINE_FI_150 no longer maps
            # water_pump at all. The coercion stays for firmware that does
            # report an integer pump state.)
            if dp is None:
                return None
            value = dps.get(str(dp))
            if isinstance(value, bool):
                return value
            if isinstance(value, int):
                return value != 0
            return None

        def _pump_rpm(dp: int | None) -> int | None:
            # Integer view of the same DP for firmwares that report pump speed
            # (rpm) rather than a simple on/off flag.
            if dp is None:
                return None
            value = dps.get(str(dp))
            if isinstance(value, bool):
                return None
            return value if isinstance(value, int) else None

        def _flag(dp: int | None) -> bool | None:
            # Wire value 1 = the flag is set; any other int (typically 0) =
            # not set. Same "coerce, don't trust" stance as the other
            # readers — a non-int value on this DP yields None.
            if dp is None:
                return None
            value = dps.get(str(dp))
            if isinstance(value, bool):
                return value
            if isinstance(value, int):
                return value == 1
            return None

        def _int(dp: int | None) -> int | None:
            if dp is None:
                return None
            value = dps.get(str(dp))
            # bool is a subclass of int in Python; reject it explicitly
            # so a power-style DP doesn't accidentally satisfy an int DP.
            if isinstance(value, bool):
                return None
            return value if isinstance(value, int) else None

        def _str(dp: int | None) -> str | None:
            if dp is None:
                return None
            value = dps.get(str(dp))
            return value if isinstance(value, str) else None

        # Without a confirmed °C unit the scaled integers are ambiguous, and a
        # setpoint written back in the wrong unit reaches real hardware.
        celsius = layout.temp_unit is None or dps.get(str(layout.temp_unit)) == "c"

        def _temp(dp: int | None, divisor: int) -> float | None:
            # Most firmware reports whole °C, some OEM siblings tenths (issue
            # #5) or hundredths (issue #27). Divisor 1 leaves the value an int
            # so unaffected devices and their diagnostic dumps are byte-for-byte
            # unchanged.
            raw = _int(dp)
            if raw is None or not celsius:
                return None
            return raw if divisor == 1 else raw / divisor

        def _ac_current() -> float | None:
            # Same shape as _temp: some firmware reports tenths of an
            # amp, some whole amps, and the raw integer cannot distinguish
            # them. Divisor 1 keeps the value an int.
            raw = _int(layout.ac_current)
            if raw is None or layout.ac_current_divisor == 1:
                return raw
            return raw / layout.ac_current_divisor

        return cls(
            power=_bool(const.DP_POWER),
            temp_set=_temp(layout.temp_set, layout.temp_set_divisor),
            temp_current=_temp(layout.temp_current, layout.temp_current_divisor),
            mode=_str(layout.mode),
            fault=_int(layout.fault),
            suction_temp=_temp(layout.suction_temp, layout.probe_temp_divisor),
            ambient_temp=_temp(layout.ambient_temp, layout.probe_temp_divisor),
            pool_temp=_temp(layout.pool_temp, layout.probe_temp_divisor),
            discharge_temp=_temp(layout.discharge_temp, layout.probe_temp_divisor),
            inlet_temp=_temp(layout.inlet_temp, layout.probe_temp_divisor),
            outlet_temp=_temp(layout.outlet_temp, layout.probe_temp_divisor),
            outdoor_coil_temp=_temp(
                layout.outdoor_coil_temp, layout.probe_temp_divisor
            ),
            indoor_coil_temp=_temp(layout.indoor_coil_temp, layout.probe_temp_divisor),
            ipm_temp=_temp(layout.ipm_temp, layout.probe_temp_divisor),
            target_frequency=_int(layout.target_frequency),
            actual_frequency=_int(layout.actual_frequency),
            eev_steps=_int(layout.eev_steps),
            fan_speed=_int(layout.fan_speed),
            aux_valve_opening=_int(layout.aux_valve_opening),
            water_pump=_pump(layout.water_pump),
            water_pump_rpm=_pump_rpm(layout.water_pump),
            condensing_temp=_temp(layout.condensing_temp, layout.probe_temp_divisor),
            evaporating_temp=_temp(layout.evaporating_temp, layout.probe_temp_divisor),
            superheat=_int(layout.superheat),
            compressor_load=_int(layout.compressor_load),
            total_hours=_int(layout.total_hours),
            target_superheat=_int(layout.target_superheat),
            target_condensing=_int(layout.target_condensing),
            ac_voltage=_int(layout.ac_voltage),
            ac_current=_ac_current(),
            defrosting=_flag(layout.defrosting),
            heating_time=_int(layout.heating_time),
            defrost_time_limit=_int(layout.defrost_time_limit),
            defrost_cutout_temp=_int(layout.defrost_cutout_temp),
            heating_start_hysteresis=_int(layout.heating_start_hysteresis),
            heating_end_hysteresis=_int(layout.heating_end_hysteresis),
            cooling_start_hysteresis=_int(layout.cooling_start_hysteresis),
            cooling_end_hysteresis=_int(layout.cooling_end_hysteresis),
            defrost_temp=_int(layout.defrost_temp),
            max_temp_limit=_int(layout.max_temp_limit),
            min_temp_limit=_int(layout.min_temp_limit),
            raw=dict(dps),
        )

    def merge(
        self, dps: dict[str, Any], *, layout: DpLayout = LAYOUT_STANDARD
    ) -> DeviceState:
        """Return a new state with `dps` overlaid onto the current `raw` dict."""

        merged = {**self.raw, **dps}
        return DeviceState.from_dps(merged, layout=layout)
