"""Per-firmware DP layout dataclass.

A :class:`DpLayout` maps each semantic field to its wire DP id for one
firmware variant; ``None`` marks a field that firmware does not expose.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..const import (
    DP_MODE,
    DP_TEMP_CURRENT,
    DP_TEMP_SET,
    STANDARD_FAULT_TABLE,
    FaultTable,
)


@dataclass(frozen=True, slots=True)
class DpLayout:
    """Wire DP id for each semantic field; ``None`` = not exposed on this firmware.

    ``temp_current_divisor`` scales the core current-water-temperature DP (DP 3):
    most firmware reports whole °C (divisor 1), but some OEM siblings report
    tenths of a degree (divisor 10, e.g. raw 277 = 27.7 °C). The setpoint
    is whole °C on every variant except the Spawer IceSpa (issue #27).

    ``temp_set``, ``temp_current`` and ``mode`` default to the DP numbers every
    Silverline-family firmware shares. ``mode=None`` means the firmware's mode
    vocabulary is unconfirmed: ``DeviceState.mode`` stays ``None`` and nothing
    may offer mode control. ``temp_set_divisor`` scales the setpoint in both
    directions (see :meth:`encode_temp_set`); ``probe_temp_divisor`` scales the
    absolute probe temperatures.

    ``temp_unit`` is the DP carrying the ``"c"``/``"f"`` display unit, set only
    where the raw temperatures cannot be trusted without it. Unless it reads
    ``"c"``, every scaled temperature decodes to ``None``.

    ``ac_current_divisor`` does the same for the AC line-current DP: the Tuya
    schema declares tenths of an amp for some variants, whole amps for others,
    and the raw integer alone cannot tell them apart. Both divisors leave the
    value an int when set to 1, so unaffected devices and their diagnostic
    dumps stay byte-for-byte unchanged.

    ``fault`` is the wire DP carrying this firmware's status/fault bitmap.
    Most models use DP 13 (the default); the Nano 5kW family reports it on
    DP 21 instead (issue #16) — a distinct bitmap with its own bit layout,
    not the same bitmap relocated.

    ``fault_table`` is that bitmap's decode, and it travels *with the layout*
    rather than being selected by the DP number. The DP number is not a
    sufficient discriminator: Full Inverter firmware uses DP 13 like the
    classic family but puts water flow on bit 8 where the classic family puts
    the defrost sensor (issue #19), so two families share a DP and disagree on
    its meaning. Anything decoding ``DeviceState.fault`` — bit names, OEM
    service codes, Repair issues — must read this field rather than reaching
    for a module-level default table.
    """

    temp_set: int = DP_TEMP_SET
    temp_set_divisor: int = 1
    temp_current: int = DP_TEMP_CURRENT
    temp_current_divisor: int = 1
    mode: int | None = DP_MODE
    temp_unit: int | None = None
    probe_temp_divisor: int = 1
    outlet_temp: int | None = 106
    ambient_temp: int | None = 102
    pool_temp: int | None = 103
    discharge_temp: int | None = 104
    inlet_temp: int | None = 105
    suction_temp: int | None = 101
    outdoor_coil_temp: int | None = None
    indoor_coil_temp: int | None = None
    # Inverter power-module (heatsink) temperature — "T7 IPM temperature" in
    # the OEM status table. Silverline FI 150 only so far (DP 108, issue #20),
    # where the standard layout used to read that DP as actual_frequency and
    # reported 43 Hz with the compressor stopped. It is a distinct probe from
    # indoor_coil_temp: on the Nano Fi, DP 108 really is the indoor coil.
    ipm_temp: int | None = None
    target_frequency: int | None = 107
    actual_frequency: int | None = 108
    eev_steps: int | None = 109
    fan_speed: int | None = 110
    aux_valve_opening: int | None = None
    water_pump: int | None = 111
    condensing_temp: int | None = 124
    evaporating_temp: int | None = 133
    superheat: int | None = 132
    compressor_load: int | None = 140
    total_hours: int | None = 120
    target_superheat: int | None = 137
    target_condensing: int | None = 142
    ac_voltage: int | None = None
    ac_current: int | None = None
    ac_current_divisor: int = 1
    fault: int | None = 13
    fault_table: FaultTable = field(default=STANDARD_FAULT_TABLE)
    defrosting: int | None = None
    # Installer-menu config setpoints (Nano Fi 3kW, issue #19 follow-up).
    # None on every other firmware — no device confirmed so far exposes
    # these as anything other than the Nano Fi's DP 124-145 block.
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

    def encode_temp_set(self, celsius: float) -> int:
        """Return the wire value of a °C setpoint for the ``temp_set`` DP."""
        return round(celsius * self.temp_set_divisor)
