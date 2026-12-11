"""Water Fun 21 kW DC inverter pool heat pump, Tuya protocol v3.4 (issue #24).

An OEM sibling of the Poolex Silverline family (Tuya model id
``000002az28``) with the same minimal five-DP schema and wire numbering as the
classic Silverline: DP 1 switch, DP 2 target temperature, DP 3 current
temperature, DP 4 mode (Heat/Cool/Auto/BoostHeat/SilentHeat/BoostCool/
SilentCool) and DP 13 fault bitmap. No 101-111 diagnostic block.

It gets its own layout for exactly one reason: the fault bitmap. The reporter
read DP 13 == 256 (bit 8) while the wired controller displayed **E25** (no
water flow), where the classic table labels bit 8 the defrost sensor (P1).
``WATER_FUN_FAULT_TABLE`` decodes bit 8 as water flow and leaves every other
bit undecoded.
"""

from __future__ import annotations

from ..const import WATER_FUN_FAULT_TABLE
from .base import DpLayout

#: Water Fun 21 kW DC inverter — standard DP numbering, own fault table.
LAYOUT_WATER_FUN = DpLayout(fault_table=WATER_FUN_FAULT_TABLE)
