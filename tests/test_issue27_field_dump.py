"""End-to-end replay of issue #27's Poolex Spawer IceSpa 7 kW field dump.

Provenance: issue #27 (2026-12), Home Assistant diagnostics taken on "Other /
Unknown" over protocol 3.5, unit switched off and not connected to water. The
reporter checked DPs 1, 2, 3, 4, 6, 16, 20 and 23-26 against the Tuya cloud;
the rest of the dump has no known meaning.

This firmware has the mode on DP 2 and the setpoint on DP 4, the reverse of the
Silverline family, so a write aimed at the wrong DP reaches real hardware. The
tests pin the exact payloads as well as the readings.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.const import (
    ATTR_ENTITY_ID,
    CONF_HOST,
    CONF_PORT,
    STATE_UNAVAILABLE,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from pysilverline.devices import (
    _REGISTRY,
    LAYOUT_SPAWER_ICESPA_7KW,
    MODEL_SPAWER_ICESPA_7KW,
)
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.poolex_silverline.const import (
    CONF_DEVICE_ID,
    CONF_LOCAL_KEY,
    CONF_MODEL,
    DOMAIN,
)
from pysilverline import DeviceState
from pysilverline import const as tuya_const

# Verbatim ``data.state.raw`` from the reporter's diagnostics.
RAW: dict[str, Any] = {
    "1": False,
    "2": "0",
    "3": True,
    "4": 1600,
    "6": "c",
    "7": False,
    "16": 1810,
    "20": 0,
    "23": 1840,
    "24": 1800,
    "25": 1850,
    "26": 1840,
    "33": False,
    "101": True,
    "102": 0,
    "103": "0",
    "104": 0,
    "105": 500,
    "106": 500,
    "107": 200,
    "108": 1860,
    "109": "0",
    "110": 60,
    "111": 200,
    "112": 200,
    "113": 200,
    "114": 200,
    "115": True,
    "117": 3200,
    "118": 3200,
    "126": 350,
    "127": 0,
    "128": False,
}
DEVICE_ID = "bf5544332211icespa700"


async def _setup(
    hass: HomeAssistant, raw: dict[str, Any]
) -> tuple[MagicMock, dict[str, er.RegistryEntry]]:
    """Load the profile on ``raw``; return the client and entities by key."""
    state = DeviceState.from_dps(raw, layout=LAYOUT_SPAWER_ICESPA_7KW)
    client = MagicMock()
    client.host, client.port, client.device_id = "10.0.0.27", 6668, DEVICE_ID
    client.connected, client.state = True, state
    client.detected_version = "3.5"
    client.dp_layout = LAYOUT_SPAWER_ICESPA_7KW
    for method in ("connect", "disconnect", "set_dp", "set_multiple"):
        setattr(client, method, AsyncMock(return_value=None))
    client.get_status = AsyncMock(return_value=state)
    client.add_listener = MagicMock(return_value=lambda: None)
    client.add_connection_listener = MagicMock(return_value=lambda: None)

    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=DEVICE_ID,
        data={
            CONF_HOST: "10.0.0.27",
            CONF_PORT: 6668,
            CONF_DEVICE_ID: DEVICE_ID,
            CONF_LOCAL_KEY: "0123456789abcdef",
            CONF_MODEL: MODEL_SPAWER_ICESPA_7KW,
        },
        version=1,
        minor_version=3,
    )
    entry.add_to_hass(hass)
    with patch(
        "custom_components.poolex_silverline.SilverlineClient", return_value=client
    ) as factory:
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    assert factory.call_args.kwargs["dp_layout"] is LAYOUT_SPAWER_ICESPA_7KW
    entities = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    return client, {e.unique_id.removeprefix(f"{DEVICE_ID}_"): e for e in entities}


async def _set_target(hass: HomeAssistant, entity_id: str, value: float) -> None:
    await hass.services.async_call(
        "number",
        "set_value",
        {ATTR_ENTITY_ID: entity_id, "value": value},
        blocking=True,
    )


def test_issue27_decodes_only_the_verified_dps() -> None:
    """Every populated field traces to a DP the reporter verified."""
    state = DeviceState.from_dps(RAW, layout=LAYOUT_SPAWER_ICESPA_7KW)
    decoded = {
        name: value
        for name in state.__dataclass_fields__
        if name != "raw" and (value := getattr(state, name)) is not None
    }
    assert decoded == {
        "power": False,
        "temp_set": 16.0,
        "temp_current": 18.1,
        "pool_temp": 18.1,
        "compressor_load": 0,
        "ambient_temp": 18.4,
        "inlet_temp": 18.0,
        "outlet_temp": 18.5,
        "outdoor_coil_temp": 18.4,
    }


@pytest.mark.parametrize("power", [False, True])
async def test_issue27_entities_and_readings(hass: HomeAssistant, power: bool) -> None:
    """The dump yields exactly these entities: no mode control, no phantoms."""
    client, entities = await _setup(hass, {**RAW, "1": power})
    assert set(entities) == {
        "power",
        "target_temperature",
        "coil_temperature",
        "return_temperature",
        "inlet_temperature",
        "outlet_temperature",
        "outdoor_coil_temperature",
        "compressor_load",
    }

    def value(key: str) -> str:
        state = hass.states.get(entities[key].entity_id)
        assert state is not None
        return state.state

    assert value("power") == ("on" if power else "off")
    assert float(value("target_temperature")) == 16.0
    assert float(value("coil_temperature")) == 18.1
    assert float(value("return_temperature")) == 18.4
    assert float(value("inlet_temperature")) == 18.0
    assert float(value("outlet_temperature")) == 18.5
    assert float(value("outdoor_coil_temperature")) == 18.4
    # Only 0 has been seen on DP 20, so its unit is not claimed.
    assert entities["compressor_load"].disabled_by is not None
    assert entities["compressor_load"].unit_of_measurement is None
    client.set_multiple.assert_not_awaited()


async def test_issue27_power_writes_dp1_only(hass: HomeAssistant) -> None:
    client, entities = await _setup(hass, RAW)
    target = {ATTR_ENTITY_ID: entities["power"].entity_id}
    await hass.services.async_call("switch", "turn_on", target, blocking=True)
    await hass.services.async_call("switch", "turn_off", target, blocking=True)
    assert [c.args[0] for c in client.set_multiple.await_args_list] == [
        {1: True},
        {1: False},
    ]


async def test_issue27_setpoint_writes_hundredths_to_dp4(hass: HomeAssistant) -> None:
    client, entities = await _setup(hass, RAW)
    entity_id = entities["target_temperature"].entity_id
    state = hass.states.get(entity_id)
    assert state is not None
    assert (state.attributes["min"], state.attributes["max"]) == (15, 40)
    assert state.attributes["step"] == 1

    for value in (15, 38, 40):
        await _set_target(hass, entity_id, value)
    writes = [c.args[0] for c in client.set_multiple.await_args_list]
    assert writes == [{4: 1500}, {4: 3800}, {4: 4000}]
    assert all(type(value) is int for write in writes for value in write.values())
    # The optimistic merge decodes the scaled value back to °C.
    state = hass.states.get(entity_id)
    assert state is not None
    assert float(state.state) == 40.0

    client.set_multiple.reset_mock()
    for value in (14, 41, 3800):
        with pytest.raises(ServiceValidationError):
            await _set_target(hass, entity_id, value)
    client.set_multiple.assert_not_awaited()


@pytest.mark.parametrize("unit", ["f", None])
async def test_issue27_no_temperatures_or_setpoint_write_unless_celsius(
    hass: HomeAssistant, unit: str | None
) -> None:
    """DP 4's meaning under °F is unknown, so nothing is shown or written."""
    raw = {k: v for k, v in RAW.items() if k != "6"}
    if unit is not None:
        raw["6"] = unit
    client, entities = await _setup(hass, raw)
    for key in ("target_temperature", "coil_temperature", "inlet_temperature"):
        state = hass.states.get(entities[key].entity_id)
        assert state is not None
        assert state.state == STATE_UNAVAILABLE
    await _set_target(hass, entities["target_temperature"].entity_id, 30)
    client.set_multiple.assert_not_awaited()


def test_renumbered_core_layouts_offer_no_mode_control() -> None:
    """climate and select write the classic DP 2 / DP 4 numbers directly.

    A layout that moves the setpoint or mode must therefore keep ``mode=None``,
    which suppresses both platforms, until those writes go through the layout.
    """
    for key, layout in _REGISTRY.items():
        if layout.mode is not None:
            assert layout.mode == tuya_const.DP_MODE, key
            assert layout.temp_set == tuya_const.DP_TEMP_SET, key
            assert layout.temp_set_divisor == 1, key
