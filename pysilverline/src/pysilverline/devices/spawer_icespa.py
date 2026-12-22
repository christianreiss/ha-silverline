"""Poolex Spawer IceSpa 7 kW spa heat pump, Tuya protocol v3.5 (issue #27).

Not a Silverline-family schema: DP 2 is the mode (not the setpoint), DP 3 a
child lock (not the water temperature), DP 4 the setpoint (not the mode), and
temperatures are hundredths of a degree. The reporter checked DPs 1, 2, 3, 4,
6, 16, 20 and 23-26 against the Tuya cloud, with the unit off and dry.

``mode`` stays ``None``: DP 2 read ``"0"`` and nobody knows which mode that is
or which other values exist. DPs 7, 33 and 101-128 were in the dump but have no
known meaning, so every field the standard layout would read from them is
unmapped. DP 3 (child lock) is confirmed but has no DeviceState field.
"""

from __future__ import annotations

from .base import DpLayout

#: Spawer IceSpa 7 kW: only the DPs the reporter verified.
LAYOUT_SPAWER_ICESPA_7KW = DpLayout(
    temp_set=4,
    temp_set_divisor=100,
    temp_current=16,
    temp_current_divisor=100,
    mode=None,
    temp_unit=6,
    probe_temp_divisor=100,
    pool_temp=16,  # same DP as temp_current: backs the pool-water sensor
    compressor_load=20,
    ambient_temp=23,
    inlet_temp=24,
    outlet_temp=25,
    outdoor_coil_temp=26,  # "coil / evaporator" in the report
    discharge_temp=None,
    suction_temp=None,
    target_frequency=None,
    actual_frequency=None,
    eev_steps=None,
    fan_speed=None,
    water_pump=None,
    condensing_temp=None,
    evaporating_temp=None,
    superheat=None,
    total_hours=None,
    target_superheat=None,
    target_condensing=None,
    fault=None,
)
