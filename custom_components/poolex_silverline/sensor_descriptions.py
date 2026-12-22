"""Per-firmware diagnostic sensor catalogs for the Poolex Silverline.

These descriptions wrap Home Assistant's ``SensorEntityDescription`` and so
live integration-side — they must NOT move into the pysilverline library.

The standard (legacy), Tuya v3.4 (``silverline_v34``), Nano Fi 3kW
(``nano_fi_3kw``) and Silverline FI 150 (``fi_150``) firmwares expose
overlapping semantic readings but renumber many of their wire DPs. Most descriptions are byte-identical across
catalogs; only a handful differ in their ``dp_keys`` gate, and each firmware
adds or drops a few of its own. To keep the catalogs provably in lock-step
the shared descriptions are defined once and referenced by all of them, the
few that differ only in ``dp_keys`` are derived with ``dataclasses.replace``,
and ``descriptions_for_model`` returns the right catalog for a given model
key.

A model catalog must only include a description if the backing
``DpLayout`` field is non-``None`` for that model — including one whose
field resolves to ``None`` registers an entity gated on an unrelated raw DP
that happens to coincide numerically, which then sits permanently
"unavailable" (see issue #11 / PR #12 review: this is exactly how the
"other" fallback's DP-number reuse produced phantom sensors on Nano Fi 3kW).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    REVOLUTIONS_PER_MINUTE,
    EntityCategory,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfFrequency,
    UnitOfPower,
    UnitOfTemperature,
    UnitOfTime,
)
from pysilverline.devices import (
    MODEL_NANO_5KW,
    MODEL_NANO_FI_3KW,
    MODEL_PC_SLP070N,
    MODEL_SILVERLINE_FI_120_V35,
    MODEL_SILVERLINE_FI_150,
    MODEL_SILVERLINE_V34,
    MODEL_SPAWER_ICESPA_7KW,
    MODEL_WATER_FUN,
)

from pysilverline import DeviceState
from pysilverline import const as tuya_const

from ._faults import _decode_fault

if TYPE_CHECKING:
    from .coordinator import SilverlineCoordinator


@dataclass(frozen=True, kw_only=True)
class SilverlineSensorDescription(SensorEntityDescription):
    """Sensor description that pulls a value from DeviceState."""

    value_fn: Callable[[DeviceState], float | int | str | None]
    # DPs (as wire-string keys) the value_fn depends on. The sensor is
    # only registered if every key is present in the device's first
    # DP_QUERY response, so firmware variants that don't expose a DP
    # never leak `unavailable` entities into the registry.
    dp_keys: tuple[str, ...]
    # Optional alternative source: sensors whose value lives on the
    # coordinator itself (accumulators, derived counters) set this and
    # SilverlineSensor.native_value will read from here in preference
    # to value_fn. value_fn must still be supplied for the dataclass
    # contract but is ignored when coord_fn is set.
    coord_fn: Callable[[SilverlineCoordinator], float | int | str | None] | None = None


# Several ``key`` / ``translation_key`` values below are legacy entity-id
# misnomers that do NOT match what their ``value_fn`` reads (e.g.
# _RETURN_TEMPERATURE reads d.ambient_temp, _COIL_TEMPERATURE reads
# d.pool_temp). The keys are frozen for entity_id stability — renaming one
# would silently change every existing user's entity_id. ``value_fn`` is the
# authoritative source of what each sensor actually measures; human-readable
# names live in translations/<lang>.json. Do NOT rename the keys to "match"
# the lambdas.

# ---- shared descriptions (byte-identical in both catalogs) ------------------

_TEMPERATURE_DELTA = SilverlineSensorDescription(
    # Deliberately no device_class=TEMPERATURE: HA's automatic unit
    # conversion for that class applies the absolute-temperature
    # formula F = C * 9/5 + 32 to every value, which is wrong for a
    # difference (a 5 °C delta should be a 9 °F delta, not 41 °F).
    # No SensorDeviceClass.TEMPERATURE_DELTA exists in HA today, so
    # the safest choice is to leave the class off and present the
    # raw °C number regardless of the user's unit system.
    key="temperature_delta",
    translation_key="temperature_delta",
    state_class=SensorStateClass.MEASUREMENT,
    native_unit_of_measurement=UnitOfTemperature.CELSIUS,
    value_fn=lambda d: (
        (d.temp_set - d.temp_current)
        if (d.temp_set is not None and d.temp_current is not None)
        else None
    ),
    dp_keys=("2", "3"),
)

_RETURN_TEMPERATURE = SilverlineSensorDescription(
    key="return_temperature",
    translation_key="return_temperature",
    device_class=SensorDeviceClass.TEMPERATURE,
    state_class=SensorStateClass.MEASUREMENT,
    native_unit_of_measurement=UnitOfTemperature.CELSIUS,
    entity_category=EntityCategory.DIAGNOSTIC,
    value_fn=lambda d: d.ambient_temp,
    dp_keys=("102",),
)

_COIL_TEMPERATURE = SilverlineSensorDescription(
    key="coil_temperature",
    translation_key="coil_temperature",
    device_class=SensorDeviceClass.TEMPERATURE,
    state_class=SensorStateClass.MEASUREMENT,
    native_unit_of_measurement=UnitOfTemperature.CELSIUS,
    entity_category=EntityCategory.DIAGNOSTIC,
    value_fn=lambda d: d.pool_temp,
    dp_keys=("103",),
)

_FAULT_CODE = SilverlineSensorDescription(
    # No device_class=ENUM and no options list: _decode_fault returns
    # a comma-joined list ("water_flow, low_pressure") when multiple
    # bits are active, and SensorDeviceClass.ENUM only validates
    # against a fixed string per state.
    key="fault_code",
    translation_key="fault_code",
    entity_category=EntityCategory.DIAGNOSTIC,
    value_fn=lambda d: _decode_fault(d.fault),
    dp_keys=("13",),
)

# Nano 5kW family (issue #16): the status/fault bitmap lives on DP 21
# instead of DP 13, with its own bit layout — reuses the "fault_code"
# translation (same concept, different DP) rather than the DP 13 table.
_FAULT_CODE_NANO_5KW = SilverlineSensorDescription(
    key="fault_code",
    translation_key="fault_code",
    entity_category=EntityCategory.DIAGNOSTIC,
    value_fn=lambda d: _decode_fault(
        d.fault, names=tuya_const.NANO_5KW_FAULT_BIT_NAMES
    ),
    dp_keys=("21",),
)

# Full Inverter firmware (Nano Fi 3kW/5kW, issue #19): DP 13 like the classic
# family, but bit 8 is water flow rather than the defrost sensor. Decoding it
# with the default table told users to check a defrost probe when their filter
# pump was off.
_FAULT_CODE_NANO_FI = SilverlineSensorDescription(
    key="fault_code",
    translation_key="fault_code",
    entity_category=EntityCategory.DIAGNOSTIC,
    value_fn=lambda d: _decode_fault(d.fault, names=tuya_const.NANO_FI_FAULT_BIT_NAMES),
    dp_keys=("13",),
)

# Poolex Silverline FI 70 / PC-SLP070N (issue #21): the classic DP 13 bitmap
# with bit 6 left undecoded — the reporter's panel printed Er10 for it while
# the classic table calls it the inlet sensor. It surfaces as "bit6" rather
# than as a label the hardware contradicts.
_FAULT_CODE_SLP070 = SilverlineSensorDescription(
    key="fault_code",
    translation_key="fault_code",
    entity_category=EntityCategory.DIAGNOSTIC,
    value_fn=lambda d: _decode_fault(d.fault, names=tuya_const.SLP070_FAULT_BIT_NAMES),
    dp_keys=("13",),
)

# Water Fun 21 kW DC inverter (issue #24): DP 13 with water flow on bit 8 (E25)
# and nothing else decoded; every other bit surfaces as "bitN".
_FAULT_CODE_WATER_FUN = SilverlineSensorDescription(
    key="fault_code",
    translation_key="fault_code",
    entity_category=EntityCategory.DIAGNOSTIC,
    value_fn=lambda d: _decode_fault(
        d.fault, names=tuya_const.WATER_FUN_FAULT_BIT_NAMES
    ),
    dp_keys=("13",),
)

_CONDENSING_TEMPERATURE = SilverlineSensorDescription(
    key="condensing_temperature",
    translation_key="condensing_temperature",
    device_class=SensorDeviceClass.TEMPERATURE,
    state_class=SensorStateClass.MEASUREMENT,
    native_unit_of_measurement=UnitOfTemperature.CELSIUS,
    entity_category=EntityCategory.DIAGNOSTIC,
    entity_registry_enabled_default=False,
    value_fn=lambda d: d.condensing_temp,
    dp_keys=("124",),
)

_EVAPORATING_TEMPERATURE = SilverlineSensorDescription(
    key="evaporating_temperature",
    translation_key="evaporating_temperature",
    device_class=SensorDeviceClass.TEMPERATURE,
    state_class=SensorStateClass.MEASUREMENT,
    native_unit_of_measurement=UnitOfTemperature.CELSIUS,
    entity_category=EntityCategory.DIAGNOSTIC,
    entity_registry_enabled_default=False,
    value_fn=lambda d: d.evaporating_temp,
    dp_keys=("133",),
)

_SUPERHEAT = SilverlineSensorDescription(
    # No device_class=TEMPERATURE: superheat is a temperature difference
    # (suction gas minus saturation), not an absolute temperature. The
    # absolute-temperature unit-conversion formula (F = C*9/5+32) would
    # produce a wrong value for a delta; same reasoning as temperature_delta.
    key="superheat",
    translation_key="superheat",
    state_class=SensorStateClass.MEASUREMENT,
    native_unit_of_measurement=UnitOfTemperature.CELSIUS,
    entity_category=EntityCategory.DIAGNOSTIC,
    entity_registry_enabled_default=False,
    value_fn=lambda d: d.superheat,
    dp_keys=("132",),
)

_COMPRESSOR_LOAD = SilverlineSensorDescription(
    key="compressor_load",
    translation_key="compressor_load",
    state_class=SensorStateClass.MEASUREMENT,
    native_unit_of_measurement=PERCENTAGE,
    entity_category=EntityCategory.DIAGNOSTIC,
    entity_registry_enabled_default=False,
    value_fn=lambda d: d.compressor_load,
    dp_keys=("140",),
)

_TOTAL_OPERATING_HOURS = SilverlineSensorDescription(
    key="total_operating_hours",
    translation_key="total_operating_hours",
    device_class=SensorDeviceClass.DURATION,
    state_class=SensorStateClass.TOTAL_INCREASING,
    native_unit_of_measurement=UnitOfTime.HOURS,
    entity_category=EntityCategory.DIAGNOSTIC,
    entity_registry_enabled_default=False,
    value_fn=lambda d: d.total_hours,
    dp_keys=("120",),
)

_TARGET_SUPERHEAT = SilverlineSensorDescription(
    # No device_class=TEMPERATURE: same reasoning as superheat — this is
    # a controller setpoint delta, not an absolute ambient temperature.
    key="target_superheat",
    translation_key="target_superheat",
    state_class=SensorStateClass.MEASUREMENT,
    native_unit_of_measurement=UnitOfTemperature.CELSIUS,
    entity_category=EntityCategory.DIAGNOSTIC,
    entity_registry_enabled_default=False,
    value_fn=lambda d: d.target_superheat,
    dp_keys=("137",),
)

_TARGET_CONDENSING_TEMPERATURE = SilverlineSensorDescription(
    key="target_condensing_temperature",
    translation_key="target_condensing_temperature",
    device_class=SensorDeviceClass.TEMPERATURE,
    state_class=SensorStateClass.MEASUREMENT,
    native_unit_of_measurement=UnitOfTemperature.CELSIUS,
    entity_category=EntityCategory.DIAGNOSTIC,
    entity_registry_enabled_default=False,
    value_fn=lambda d: d.target_condensing,
    dp_keys=("142",),
)

_RUNTIME_TODAY = SilverlineSensorDescription(
    key="runtime_today",
    translation_key="runtime_today",
    device_class=SensorDeviceClass.DURATION,
    state_class=SensorStateClass.TOTAL_INCREASING,
    native_unit_of_measurement=UnitOfTime.SECONDS,
    entity_category=EntityCategory.DIAGNOSTIC,
    # value_fn is unused — coord_fn takes precedence — but the
    # dataclass requires it, so provide a None-returning stub.
    value_fn=lambda d: None,
    coord_fn=lambda c: c.runtime_today_seconds,
    # DPs 1 + 4 are what compute_hvac_action depends on to decide
    # HEATING/COOLING vs IDLE/OFF. Gating on these matches the
    # climate entity's minimum-firmware contract.
    dp_keys=("1", "4"),
)


# ---- descriptions that differ only in their dp_keys per firmware ------------
# Defined once with the standard numbering; the v3.4 variants reuse every
# attribute and only override the wire DP the reading lives on.

_OUTLET_TEMPERATURE = SilverlineSensorDescription(
    key="outlet_temperature",
    translation_key="outlet_temperature",
    device_class=SensorDeviceClass.TEMPERATURE,
    state_class=SensorStateClass.MEASUREMENT,
    native_unit_of_measurement=UnitOfTemperature.CELSIUS,
    entity_category=EntityCategory.DIAGNOSTIC,
    value_fn=lambda d: d.outlet_temp,
    dp_keys=("106",),
)

_EXHAUST_TEMPERATURE = SilverlineSensorDescription(
    key="exhaust_temperature",
    translation_key="exhaust_temperature",
    device_class=SensorDeviceClass.TEMPERATURE,
    state_class=SensorStateClass.MEASUREMENT,
    native_unit_of_measurement=UnitOfTemperature.CELSIUS,
    entity_category=EntityCategory.DIAGNOSTIC,
    value_fn=lambda d: d.suction_temp,
    dp_keys=("101",),
)

_FAN_SPEED = SilverlineSensorDescription(
    key="fan_speed",
    translation_key="fan_speed",
    state_class=SensorStateClass.MEASUREMENT,
    native_unit_of_measurement=REVOLUTIONS_PER_MINUTE,
    entity_category=EntityCategory.DIAGNOSTIC,
    entity_registry_enabled_default=False,
    value_fn=lambda d: d.fan_speed,
    dp_keys=("110",),
)


# ---- standard-only descriptions --------------------------------------------

_AMBIENT_TEMPERATURE = SilverlineSensorDescription(
    key="ambient_temperature",
    translation_key="ambient_temperature",
    device_class=SensorDeviceClass.TEMPERATURE,
    state_class=SensorStateClass.MEASUREMENT,
    native_unit_of_measurement=UnitOfTemperature.CELSIUS,
    entity_category=EntityCategory.DIAGNOSTIC,
    value_fn=lambda d: d.discharge_temp,
    dp_keys=("104",),
)

_INLET_TEMPERATURE = SilverlineSensorDescription(
    key="inlet_temperature",
    translation_key="inlet_temperature",
    device_class=SensorDeviceClass.TEMPERATURE,
    state_class=SensorStateClass.MEASUREMENT,
    native_unit_of_measurement=UnitOfTemperature.CELSIUS,
    entity_category=EntityCategory.DIAGNOSTIC,
    value_fn=lambda d: d.inlet_temp,
    dp_keys=("105",),
)

_TARGET_FREQUENCY = SilverlineSensorDescription(
    key="target_frequency",
    translation_key="target_frequency",
    device_class=SensorDeviceClass.FREQUENCY,
    state_class=SensorStateClass.MEASUREMENT,
    native_unit_of_measurement=UnitOfFrequency.HERTZ,
    entity_category=EntityCategory.DIAGNOSTIC,
    entity_registry_enabled_default=False,
    value_fn=lambda d: d.target_frequency,
    dp_keys=("107",),
)

_ACTUAL_FREQUENCY = SilverlineSensorDescription(
    key="actual_frequency",
    translation_key="actual_frequency",
    device_class=SensorDeviceClass.FREQUENCY,
    state_class=SensorStateClass.MEASUREMENT,
    native_unit_of_measurement=UnitOfFrequency.HERTZ,
    entity_category=EntityCategory.DIAGNOSTIC,
    value_fn=lambda d: d.actual_frequency,
    dp_keys=("108",),
)

_EEV_STEPS = SilverlineSensorDescription(
    key="eev_steps",
    translation_key="eev_steps",
    state_class=SensorStateClass.MEASUREMENT,
    native_unit_of_measurement="steps",
    entity_category=EntityCategory.DIAGNOSTIC,
    entity_registry_enabled_default=False,
    value_fn=lambda d: d.eev_steps,
    dp_keys=("109",),
)


# ---- descriptions first needed by the v3.4 catalog -------------------------
# (the Nano Fi and FI 150 catalogs reuse several of these as-is)

_OUTDOOR_COIL_TEMPERATURE = SilverlineSensorDescription(
    key="outdoor_coil_temperature",
    translation_key="outdoor_coil_temperature",
    device_class=SensorDeviceClass.TEMPERATURE,
    state_class=SensorStateClass.MEASUREMENT,
    native_unit_of_measurement=UnitOfTemperature.CELSIUS,
    entity_category=EntityCategory.DIAGNOSTIC,
    value_fn=lambda d: d.outdoor_coil_temp,
    dp_keys=("105",),
)

_INDOOR_COIL_TEMPERATURE = SilverlineSensorDescription(
    key="indoor_coil_temperature",
    translation_key="indoor_coil_temperature",
    device_class=SensorDeviceClass.TEMPERATURE,
    state_class=SensorStateClass.MEASUREMENT,
    native_unit_of_measurement=UnitOfTemperature.CELSIUS,
    entity_category=EntityCategory.DIAGNOSTIC,
    value_fn=lambda d: d.indoor_coil_temp,
    dp_keys=("108",),
)

_IPM_TEMPERATURE = SilverlineSensorDescription(
    # Inverter power-module (heatsink) temperature — "T7 IPM temperature" on
    # the OEM status panel. Silverline FI 150 only (DP 108, issue #20), where
    # the standard layout used to read the same DP as the compressor's actual
    # frequency and reported 43 Hz with the compressor stopped. It is not the
    # indoor coil: on the Nano Fi, DP 108 genuinely is the coil probe, which is
    # why this is a separate description rather than a dp_keys override.
    key="ipm_temperature",
    translation_key="ipm_temperature",
    device_class=SensorDeviceClass.TEMPERATURE,
    state_class=SensorStateClass.MEASUREMENT,
    native_unit_of_measurement=UnitOfTemperature.CELSIUS,
    entity_category=EntityCategory.DIAGNOSTIC,
    value_fn=lambda d: d.ipm_temp,
    dp_keys=("108",),
)

_MAIN_VALVE_OPENING = SilverlineSensorDescription(
    key="main_valve_opening",
    translation_key="main_valve_opening",
    state_class=SensorStateClass.MEASUREMENT,
    native_unit_of_measurement="steps",
    entity_category=EntityCategory.DIAGNOSTIC,
    entity_registry_enabled_default=False,
    value_fn=lambda d: d.eev_steps,
    dp_keys=("109",),
)

_AUX_VALVE_OPENING = SilverlineSensorDescription(
    key="aux_valve_opening",
    translation_key="aux_valve_opening",
    state_class=SensorStateClass.MEASUREMENT,
    native_unit_of_measurement="steps",
    entity_category=EntityCategory.DIAGNOSTIC,
    entity_registry_enabled_default=False,
    value_fn=lambda d: d.aux_valve_opening,
    dp_keys=("110",),
)

_WATER_PUMP_RPM = SilverlineSensorDescription(
    key="water_pump_rpm",
    translation_key="water_pump_rpm",
    state_class=SensorStateClass.MEASUREMENT,
    native_unit_of_measurement=REVOLUTIONS_PER_MINUTE,
    entity_category=EntityCategory.DIAGNOSTIC,
    entity_registry_enabled_default=False,
    value_fn=lambda d: d.water_pump_rpm,
    dp_keys=("111",),
)


# ---- electrical diagnostics (Nano Fi 3kW, Silverline v3.4, future models) ----

_AC_VOLTAGE = SilverlineSensorDescription(
    key="ac_voltage",
    translation_key="ac_voltage",
    device_class=SensorDeviceClass.VOLTAGE,
    state_class=SensorStateClass.MEASUREMENT,
    native_unit_of_measurement=UnitOfElectricPotential.VOLT,
    entity_category=EntityCategory.DIAGNOSTIC,
    value_fn=lambda d: d.ac_voltage,
    dp_keys=("120",),
)

_AC_CURRENT = SilverlineSensorDescription(
    # Scaled by the layout's ac_current_divisor, which is 1 (whole amps) on
    # every variant so far — see DpLayout for why that is still unconfirmed.
    # Stays disabled by default until someone verifies it against a meter.
    key="ac_current",
    translation_key="ac_current",
    device_class=SensorDeviceClass.CURRENT,
    state_class=SensorStateClass.MEASUREMENT,
    native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
    entity_category=EntityCategory.DIAGNOSTIC,
    entity_registry_enabled_default=False,
    value_fn=lambda d: d.ac_current,
    dp_keys=("121",),
)


def electrical_power_w(d: DeviceState) -> float | None:
    """Apparent input power from the line voltage/current diagnostics.

    Neither DP carries a power factor, so this is V*A — for the compressor
    and pump loads on these units that tracks real power closely enough to
    be useful, but it is not a revenue-grade measurement.

    Public because the coordinator's energy accumulator integrates the same
    figure the sensor displays; deriving it twice would let the two drift.
    """
    if d.ac_voltage is None or d.ac_current is None:
        return None
    power = d.ac_voltage * d.ac_current
    # A negative product means one of the DPs is carrying something other
    # than what the layout claims; report nothing rather than a bogus load.
    if power < 0:
        return None
    return round(power, 2)


_ELECTRICAL_POWER = SilverlineSensorDescription(
    key="electrical_power",
    translation_key="electrical_power",
    device_class=SensorDeviceClass.POWER,
    state_class=SensorStateClass.MEASUREMENT,
    native_unit_of_measurement=UnitOfPower.WATT,
    value_fn=electrical_power_w,
    dp_keys=("120", "121"),
)

#: Key of the one sensor backed by a lifetime accumulator, so sensor.py can
#: give it the restoring entity class without hardcoding the string twice.
ENERGY_CONSUMPTION_KEY: Final = "energy_consumption"

_ENERGY_CONSUMPTION = SilverlineSensorDescription(
    key=ENERGY_CONSUMPTION_KEY,
    translation_key="energy_consumption",
    device_class=SensorDeviceClass.ENERGY,
    state_class=SensorStateClass.TOTAL_INCREASING,
    native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
    suggested_display_precision=3,
    # Accumulated on the coordinator (see _tick_energy_consumption), not
    # derivable from a single DeviceState — value_fn only satisfies the
    # dataclass contract and is never called while coord_fn is set.
    value_fn=lambda d: None,
    coord_fn=lambda c: c.energy_consumption_kwh,
    dp_keys=("120", "121"),
)


# ---- installer setpoints (DP 124-145, issue #19) ----------------------------
#
# Read-only on purpose. These ten DPs mirror the code-locked installer menu
# on the physical panel (H0-H3 / P0-P3 in the manual). A reporter enabled the
# whole block on a Nano Fi 5kW and confirmed every value matches what that
# menu displays — but also that writing one is silently declined: the unit
# acks nothing, logs nothing, raises no fault, and re-asserts its old value a
# few seconds later (issue #19, 2026-08-20). An earlier revision shipped them
# as writable `number` entities on tuya-local's schema alone; a control that
# snaps back is worse than a reading, so they are plain diagnostic sensors.
#
# No `state_class`: these are settings that change only when an installer
# edits them, so long-term statistics would be noise. The four hysteresis
# entries carry SensorDeviceClass.TEMPERATURE_DELTA rather than TEMPERATURE
# so HA converts them as differences (a 5 °C delta is 9 °F, not 41 °F).
#
# Disabled by default: ten extra entities is a lot to hand every owner
# unasked, and they are only interesting while commissioning a unit.
#
# Shared with the Silverline FI 150 catalog (issue #20): that firmware carries
# the same block on the same DP numbers, every value sits inside the range
# tuya-local declares for the Nano Fi pid, and the whole block held its value
# across a full-load/shutdown/idle transition — which is what a setpoint does
# and a refrigeration reading does not. Not yet cross-checked against an FI
# 150's own installer menu, which is the evidence that closed it for the Nano
# Fi; see devices/fi_150.py.

INSTALLER_CONFIG_SENSORS: tuple[SilverlineSensorDescription, ...] = (
    SilverlineSensorDescription(
        key="heating_time",
        translation_key="heating_time",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: d.heating_time,
        dp_keys=("124",),
    ),
    SilverlineSensorDescription(
        key="defrost_time_limit",
        translation_key="defrost_time_limit",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: d.defrost_time_limit,
        dp_keys=("125",),
    ),
    SilverlineSensorDescription(
        key="defrost_cutout_temperature",
        translation_key="defrost_cutout_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: d.defrost_cutout_temp,
        dp_keys=("126",),
    ),
    SilverlineSensorDescription(
        key="heating_start_hysteresis",
        translation_key="heating_start_hysteresis",
        device_class=SensorDeviceClass.TEMPERATURE_DELTA,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: d.heating_start_hysteresis,
        dp_keys=("127",),
    ),
    SilverlineSensorDescription(
        key="heating_end_hysteresis",
        translation_key="heating_end_hysteresis",
        device_class=SensorDeviceClass.TEMPERATURE_DELTA,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: d.heating_end_hysteresis,
        dp_keys=("128",),
    ),
    SilverlineSensorDescription(
        key="cooling_start_hysteresis",
        translation_key="cooling_start_hysteresis",
        device_class=SensorDeviceClass.TEMPERATURE_DELTA,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: d.cooling_start_hysteresis,
        dp_keys=("130",),
    ),
    SilverlineSensorDescription(
        key="cooling_end_hysteresis",
        translation_key="cooling_end_hysteresis",
        device_class=SensorDeviceClass.TEMPERATURE_DELTA,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: d.cooling_end_hysteresis,
        dp_keys=("131",),
    ),
    SilverlineSensorDescription(
        key="defrost_temperature",
        translation_key="defrost_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: d.defrost_temp,
        dp_keys=("132",),
    ),
    SilverlineSensorDescription(
        key="maximum_temperature_limit",
        translation_key="maximum_temperature_limit",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: d.max_temp_limit,
        dp_keys=("142",),
    ),
    SilverlineSensorDescription(
        key="minimum_temperature_limit",
        translation_key="minimum_temperature_limit",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: d.min_temp_limit,
        dp_keys=("145",),
    ),
)

SENSORS: tuple[SilverlineSensorDescription, ...] = (
    _TEMPERATURE_DELTA,
    _EXHAUST_TEMPERATURE,
    _RETURN_TEMPERATURE,
    _COIL_TEMPERATURE,
    _AMBIENT_TEMPERATURE,
    _INLET_TEMPERATURE,
    _OUTLET_TEMPERATURE,
    _TARGET_FREQUENCY,
    _ACTUAL_FREQUENCY,
    _EEV_STEPS,
    _FAN_SPEED,
    _FAULT_CODE,
    _CONDENSING_TEMPERATURE,
    _EVAPORATING_TEMPERATURE,
    _SUPERHEAT,
    _COMPRESSOR_LOAD,
    _TOTAL_OPERATING_HOURS,
    _TARGET_SUPERHEAT,
    _TARGET_CONDENSING_TEMPERATURE,
    _RUNTIME_TODAY,
)


#: Diagnostic catalog for the Tuya v3.4 ``silverline_v34`` firmware
#: (productKey wfzeiyn1ed3axxde). The DP numbering differs from the legacy
#: layout — the client maps each DeviceState field onto the right wire DP via
#: ``LAYOUT_V34_WFZEIYN``, so the ``value_fn`` here reads the same semantic
#: fields while ``dp_keys`` gate on this firmware's actual DP numbers. The
#: numbering was contributed by Martin Čarek (@olomouckyorel) from real hardware.
#: DP 120/121 are line voltage/current on this firmware variant, not a runtime
#: hours counter — corrected by Andre Gross from real hardware.
V34_SENSORS: tuple[SilverlineSensorDescription, ...] = (
    _TEMPERATURE_DELTA,
    replace(_OUTLET_TEMPERATURE, dp_keys=("101",)),
    _RETURN_TEMPERATURE,
    _COIL_TEMPERATURE,
    _OUTDOOR_COIL_TEMPERATURE,
    replace(_EXHAUST_TEMPERATURE, dp_keys=("106",)),
    _INDOOR_COIL_TEMPERATURE,
    _MAIN_VALVE_OPENING,
    _AUX_VALVE_OPENING,
    _WATER_PUMP_RPM,
    replace(_FAN_SPEED, dp_keys=("114",)),
    _FAULT_CODE,
    _CONDENSING_TEMPERATURE,
    _EVAPORATING_TEMPERATURE,
    _SUPERHEAT,
    _COMPRESSOR_LOAD,
    _TARGET_SUPERHEAT,
    _TARGET_CONDENSING_TEMPERATURE,
    _RUNTIME_TODAY,
    _AC_VOLTAGE,
    _AC_CURRENT,
    _ELECTRICAL_POWER,
    _ENERGY_CONSUMPTION,
)


#: Diagnostic catalog for the Poolex Nano Fi 3kW (PC-NANO-B3N), Tuya pid
#: am4nomaadnhwvekq. DP numbering cross-checked against the official Tuya
#: cloud product schema (see ``devices/nano_fi.py`` for the full per-DP
#: reasoning). Sensors with no working data source on this firmware
#: (fan speed, aux valve steps, condensing/evaporating temp,
#: superheat, compressor load, target superheat/condensing, and total
#: operating hours — DP 120 is AC line voltage on this unit, not a runtime
#: counter) are simply omitted from the catalog rather than included and
#: left permanently "unavailable". Target frequency was confirmed live on a
#: Nano Fi 5kW (same pid, issue #19) and needs a ``dp_keys`` override (DP 109
#: here vs the legacy layout's DP 107). A prior revision also wired DP
#: 124/132/142 in as condensing temp/superheat/target condensing from the
#: same dump — reverted: a tuya-local device config for this exact pid shows
#: 124/132/142 are configuration setpoints (heating time / defrost temp /
#: max temp), not telemetry, and issue #19's dump values fit those setpoint
#: ranges precisely. See ``devices/nano_fi.py`` for the full writeup.
NANO_FI_SENSORS: tuple[SilverlineSensorDescription, ...] = (
    _TEMPERATURE_DELTA,
    replace(_INLET_TEMPERATURE, dp_keys=("103",)),
    replace(_OUTLET_TEMPERATURE, dp_keys=("104",)),
    replace(_RETURN_TEMPERATURE, dp_keys=("106",)),  # reads d.ambient_temp
    replace(_COIL_TEMPERATURE, dp_keys=("3",)),  # reads d.pool_temp (aliased to DP 3)
    _OUTDOOR_COIL_TEMPERATURE,  # dp_keys=("105",) — matches this firmware as-is
    _INDOOR_COIL_TEMPERATURE,  # dp_keys=("108",) — matches this firmware as-is
    replace(_EXHAUST_TEMPERATURE, dp_keys=("117",)),  # reads d.suction_temp
    replace(_TARGET_FREQUENCY, dp_keys=("109",)),
    replace(_ACTUAL_FREQUENCY, dp_keys=("110",)),
    # DP 111 is the main EEV opening in steps, not a circulation-pump speed:
    # a Fi 5kW owner matched the live value against the unit's own parameter
    # "1F Main EEV opening" (issue #19). Until 0.11.7 it was published as
    # "Circulation pump speed" in RPM — wrong quantity, wrong unit.
    replace(_MAIN_VALVE_OPENING, dp_keys=("111",)),
    # Declared in this pid's schema and present on the unit's own status-query
    # menu (T1 exhaust, 2F auxiliary EEV, Pr fan speed — see LAYOUT_NANO_FI_3KW)
    # but never yet seen on the wire. dp_keys gates each one on the DP actually
    # arriving, so a silent firmware registers nothing and an owner whose unit
    # does push them gets the sensor without waiting for a release.
    replace(_AMBIENT_TEMPERATURE, dp_keys=("116",)),  # reads d.discharge_temp
    replace(_AUX_VALVE_OPENING, dp_keys=("112",)),
    replace(_FAN_SPEED, dp_keys=("114",)),
    _FAULT_CODE_NANO_FI,
    _RUNTIME_TODAY,
    _AC_VOLTAGE,
    _AC_CURRENT,
    _ELECTRICAL_POWER,
    _ENERGY_CONSUMPTION,
    *INSTALLER_CONFIG_SENSORS,
)


#: Diagnostic catalog for the Poolex Nano 5kW WiFi family (productKey
#: yk3bytlujz2xshuy — also seen rebranded as "Poolex Spawler o'spa Flow
#: 5kW", issue #16 / #18). This hardware exposes nothing beyond
#: {1,2,3,4,21} (+ an unconfirmed boolean on DP 101 that is NOT a
#: temperature on this firmware — the generic SENSORS catalog's
#: _EXHAUST_TEMPERATURE would otherwise register against it and sit
#: permanently "unavailable", exactly issue #18's complaint). DP 21 carries
#: this family's status/fault bitmap in place of the standard DP 13.
NANO_5KW_SENSORS: tuple[SilverlineSensorDescription, ...] = (
    _TEMPERATURE_DELTA,
    _FAULT_CODE_NANO_5KW,
    _RUNTIME_TODAY,
)


#: Diagnostic catalog for the Poolex Silverline FI 150, Tuya pid
#: b4zr9ugt1q8xn9af (issue #20). Hybrid numbering: the classic family's
#: temperature DPs (102 ambient, 103 pool, 104 discharge) alongside the Nano
#: Fi's Full Inverter block (109/110 target/actual frequency, 111 main EEV,
#: 114 fan, 115 defrosting, 120/121 mains voltage/current) and its
#: installer-config block. See ``devices/fi_150.py`` for the load-transition
#: log that settles each DP.
#:
#: Three entities the standard catalog would have registered are gone on
#: purpose, and each was a wrong reading rather than a missing one:
#: ``actual_frequency`` on DP 108 (that DP is the IPM heatsink temperature —
#: it rose while the compressor was stopped), ``total_operating_hours`` on DP
#: 120 (mains voltage — the counter decreased), and the DP 124/132/133/137/
#: 140/142 refrigeration set (condensing/evaporating temp, superheat,
#: compressor load, target superheat/condensing), which is the installer
#: config block held constant across a full load transition. ``eev_steps`` is
#: likewise absent: DP 111 is published through ``main_valve_opening``, the
#: same choice the Nano Fi catalog makes, and the legacy DP-109 entity would
#: collide with target_frequency here.
FI_150_SENSORS: tuple[SilverlineSensorDescription, ...] = (
    _TEMPERATURE_DELTA,
    replace(_OUTLET_TEMPERATURE, dp_keys=("101",)),
    _RETURN_TEMPERATURE,  # dp_keys=("102",) — reads d.ambient_temp
    _COIL_TEMPERATURE,  # dp_keys=("103",) — reads d.pool_temp
    # No distinct inlet probe on this firmware (DP 3 == DP 103), so the inlet
    # entity aliases the same DP rather than sitting unavailable — the layout
    # maps inlet_temp=103 for it.
    replace(_INLET_TEMPERATURE, dp_keys=("103",)),
    _AMBIENT_TEMPERATURE,  # dp_keys=("104",) — reads d.discharge_temp
    replace(_EXHAUST_TEMPERATURE, dp_keys=("105",)),  # reads d.suction_temp
    _OUTDOOR_COIL_TEMPERATURE,  # dp_keys=("106",) — matches this firmware
    _IPM_TEMPERATURE,  # DP 108 — NOT the actual frequency, see above
    replace(_TARGET_FREQUENCY, dp_keys=("109",)),
    replace(_ACTUAL_FREQUENCY, dp_keys=("110",)),
    replace(_MAIN_VALVE_OPENING, dp_keys=("111",)),
    replace(_FAN_SPEED, dp_keys=("114",)),
    _FAULT_CODE_NANO_FI,
    _RUNTIME_TODAY,
    _AC_VOLTAGE,
    _AC_CURRENT,
    _ELECTRICAL_POWER,
    _ENERGY_CONSUMPTION,
    *INSTALLER_CONFIG_SENSORS,
)


#: Diagnostic catalog for the Poolex Silverline FI 70 / PC-SLP070N (issue #21).
#: Identical to the legacy catalog except for the fault-code sensor, which
#: decodes against this model's own bit table. Built by substitution rather
#: than by copying the tuple so a future sensor added to SENSORS reaches the
#: FI 70 too.
SLP070_SENSORS: tuple[SilverlineSensorDescription, ...] = tuple(
    _FAULT_CODE_SLP070 if description is _FAULT_CODE else description
    for description in SENSORS
)

#: Diagnostic catalog for the Water Fun 21 kW DC inverter (issue #24): the
#: legacy catalog with the fault-code sensor decoding this unit's own table.
WATER_FUN_SENSORS: tuple[SilverlineSensorDescription, ...] = tuple(
    _FAULT_CODE_WATER_FUN if description is _FAULT_CODE else description
    for description in SENSORS
)

#: Diagnostic catalog for the Poolex Spawer IceSpa 7 kW (issue #27): only the
#: readings the reporter checked against the Tuya cloud. No runtime counter
#: (it needs a decoded mode) and no fault code (the fault DP is unknown).
#: Compressor load carries no unit: only 0 has been seen, so "%" is unproven.
SPAWER_ICESPA_7KW_SENSORS: tuple[SilverlineSensorDescription, ...] = (
    replace(_COIL_TEMPERATURE, dp_keys=("16",)),  # reads d.pool_temp
    replace(_RETURN_TEMPERATURE, dp_keys=("23",)),  # reads d.ambient_temp
    replace(_INLET_TEMPERATURE, dp_keys=("24",)),
    replace(_OUTLET_TEMPERATURE, dp_keys=("25",)),
    replace(_OUTDOOR_COIL_TEMPERATURE, dp_keys=("26",)),
    replace(
        _COMPRESSOR_LOAD,
        dp_keys=("20",),
        native_unit_of_measurement=None,
        state_class=None,
    ),
)


def descriptions_for_model(model_key: str) -> tuple[SilverlineSensorDescription, ...]:
    """Return the diagnostic sensor catalog for ``model_key``.

    The v3.4 wfzeiyn firmware, the Nano Fi 3kW, the Nano 5kW family and the
    Silverline FI 150 and the Spawer IceSpa all renumber or omit DPs relative
    to the legacy layout, so each gets a dedicated catalog. The FI 70 and the Water Fun keep the legacy numbering
    and differ only in their fault-bit tables. Every other model uses the legacy
    catalog.
    """
    if model_key == MODEL_SILVERLINE_V34:
        return V34_SENSORS
    if model_key == MODEL_NANO_FI_3KW:
        return NANO_FI_SENSORS
    if model_key == MODEL_NANO_5KW:
        return NANO_5KW_SENSORS
    if model_key in (MODEL_SILVERLINE_FI_120_V35, MODEL_SILVERLINE_FI_150):
        return FI_150_SENSORS
    if model_key == MODEL_PC_SLP070N:
        return SLP070_SENSORS
    if model_key == MODEL_WATER_FUN:
        return WATER_FUN_SENSORS
    if model_key == MODEL_SPAWER_ICESPA_7KW:
        return SPAWER_ICESPA_7KW_SENSORS
    return SENSORS
