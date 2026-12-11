"""End-to-end replay of issue #24's Water Fun 21 kW DC inverter field dump.

Provenance: issue #24 (2026-12). ``pysilverline diagnose`` run against the
unit while its fault was active returned the DP map below (Tuya model id
``000002az28``, protocol 3.4). DP 13 = 256 (bit 8) while the wired controller
displayed **E25** — no water flow / flow switch open. The classic table labels
bit 8 "defrost sensor (P1)"; the Water Fun profile decodes it as water flow.

The same unit, switched off in cold water, also showed bits 15 and 13 with
"P 15" on the panel. Nobody knows what those mean, so they are asserted to
stay undecoded (``bit13`` / ``bit15``) rather than given invented labels.
"""

from __future__ import annotations

from collections.abc import Callable
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.const import CONF_HOST, CONF_PORT, STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from pysilverline.devices import LAYOUT_WATER_FUN, MODEL_WATER_FUN
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.poolex_silverline.const import (
    CONF_DEVICE_ID,
    CONF_LOCAL_KEY,
    CONF_MODEL,
    DEVICE_PROFILES,
    DOMAIN,
    E03_DEBOUNCE_SECONDS,
)
from custom_components.poolex_silverline.sensor_descriptions import (
    descriptions_for_model,
)
from pysilverline import DeviceState

# Verbatim from issue #24's `pysilverline diagnose`, water-flow fault active.
RAW = {"1": True, "13": 256, "2": 30, "3": 11, "4": "Auto"}


def _fault_code_decoder() -> Callable[[DeviceState], str | None]:
    return next(
        item
        for item in descriptions_for_model(MODEL_WATER_FUN)
        if item.key == "fault_code"
    ).value_fn


def test_water_fun_profile_pins_the_five_dps() -> None:
    assert DEVICE_PROFILES[MODEL_WATER_FUN].known_dps == {1, 2, 3, 4, 13}


def test_issue24_bit8_is_water_flow_not_defrost() -> None:
    decode = _fault_code_decoder()
    assert decode(DeviceState.from_dps(RAW, layout=LAYOUT_WATER_FUN)) == "water_flow"
    assert decode(DeviceState.from_dps({**RAW, "13": 0})) == "ok"


def test_issue24_unconfirmed_bits_stay_undecoded() -> None:
    """Bits 13 and 15 (seen while off in cold water, panel "P 15") are unnamed."""
    decode = _fault_code_decoder()
    assert decode(DeviceState.from_dps({**RAW, "13": 32768})) == "bit15"
    assert decode(DeviceState.from_dps({**RAW, "13": 8192})) == "bit13"
    assert decode(DeviceState.from_dps({**RAW, "13": 8192 + 32768})) == "bit13, bit15"
    table = LAYOUT_WATER_FUN.fault_table
    assert dict(table.names) == {8: "water_flow"}
    assert dict(table.codes) == {8: "E25"}


async def test_issue24_live_water_flow_fault_dump(hass: HomeAssistant) -> None:
    """The real dump reads as water flow and raises E25, never P1."""
    device_id = "bf9988776655waterfun0"
    state = DeviceState.from_dps(RAW, layout=LAYOUT_WATER_FUN)

    client = MagicMock()
    client.host, client.port, client.device_id = "10.0.0.24", 6668, device_id
    client.connected, client.state = True, state
    client.detected_version = "3.4"
    client.dp_layout = LAYOUT_WATER_FUN
    for m in ("connect", "disconnect", "set_dp", "set_multiple"):
        setattr(client, m, AsyncMock(return_value=None))
    client.get_status = AsyncMock(return_value=state)
    client.add_listener = MagicMock(return_value=lambda: None)
    client.add_connection_listener = MagicMock(return_value=lambda: None)

    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=device_id,
        data={
            CONF_HOST: "10.0.0.24",
            CONF_PORT: 6668,
            CONF_DEVICE_ID: device_id,
            CONF_LOCAL_KEY: "0123456789abcdef",
            CONF_MODEL: MODEL_WATER_FUN,
        },
        version=1,
        minor_version=1,
    )
    entry.add_to_hass(hass)
    base = 1_000_000.0
    mono = patch("custom_components.poolex_silverline.coordinator.time.monotonic")
    with mono as m:
        m.return_value = base
        with patch(
            "custom_components.poolex_silverline.SilverlineClient", return_value=client
        ):
            assert await hass.config_entries.async_setup(entry.entry_id)
            await hass.async_block_till_done()

    reg = er.async_get(hass)
    by_uid = {
        e.unique_id: e
        for e in reg.entities.values()
        if e.config_entry_id == entry.entry_id
    }
    wf = by_uid.get(f"{device_id}_fault_water_flow")
    assert wf is not None, "no water-flow entity created from the real dump"
    assert hass.states.get(wf.entity_id).state == STATE_ON
    assert f"{device_id}_fault_defrost_sensor" not in by_uid
    fc = by_uid[f"{device_id}_fault_code"]
    assert hass.states.get(fc.entity_id).state == "water_flow"
    # Target temperature entity exists from the five-DP floor.
    assert f"{device_id}_target_temperature" in by_uid

    coord = entry.runtime_data
    with mono as m:
        m.return_value = base + 10.0
        coord.async_set_updated_data(state)
        await hass.async_block_till_done()
        assert ir.async_get(hass).async_get_issue(DOMAIN, "fault_E25") is None
        m.return_value = base + E03_DEBOUNCE_SECONDS + 1.0
        coord.async_set_updated_data(state)
        await hass.async_block_till_done()
    issues = ir.async_get(hass)
    e25 = issues.async_get_issue(DOMAIN, "fault_E25")
    assert e25 is not None, "water flow must raise E25 once the debounce elapses"
    assert e25.severity is ir.IssueSeverity.ERROR
    assert issues.async_get_issue(DOMAIN, "fault_P1") is None
    assert issues.async_get_issue(DOMAIN, "fault_E03") is None
