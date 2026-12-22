"""Per-firmware DP layout registry.

Re-exports the public layout surface so it keeps resolving from
``pysilverline.devices`` (and, via the thin shim, ``pysilverline.layouts``).
The registry is a plain dict built here from the per-model instances.
"""

from __future__ import annotations

from typing import Final

from .base import DpLayout as DpLayout
from .fi_150 import LAYOUT_SILVERLINE_FI_150 as LAYOUT_SILVERLINE_FI_150
from .nano_5kw import LAYOUT_NANO_5KW as LAYOUT_NANO_5KW
from .nano_fi import LAYOUT_NANO_FI_3KW as LAYOUT_NANO_FI_3KW
from .pc_inv_120 import LAYOUT_PC_INV_120 as LAYOUT_PC_INV_120
from .slp070 import LAYOUT_SLP070 as LAYOUT_SLP070
from .spawer_icespa import LAYOUT_SPAWER_ICESPA_7KW as LAYOUT_SPAWER_ICESPA_7KW
from .standard import LAYOUT_STANDARD as LAYOUT_STANDARD
from .v34_wfzeiyn import LAYOUT_V34_WFZEIYN as LAYOUT_V34_WFZEIYN
from .water_fun import LAYOUT_WATER_FUN as LAYOUT_WATER_FUN

#: Canonical model keys — the persisted ``CONF_MODEL`` values that map to a
#: distinct layout. Defined here (the registry owns them) so the integration
#: imports them instead of duplicating the literal strings across the boundary.
MODEL_STANDARD: Final = "standard"
MODEL_SILVERLINE_V34: Final = "silverline_v34"
MODEL_PC_INV_120: Final = "pc_inv_120v2"
MODEL_NANO_FI_3KW: Final = "nano_fi_3kw"
MODEL_NANO_5KW: Final = "nano_5kw"
MODEL_SILVERLINE_FI_120_V35: Final = "fi_120_v35"
MODEL_SILVERLINE_FI_150: Final = "fi_150"
MODEL_PC_SLP070N: Final = "pc_slp070n"
MODEL_WATER_FUN: Final = "water_fun"
MODEL_SPAWER_ICESPA_7KW: Final = "spawer_icespa_7kw"

#: Canonical model key -> layout. Keys are the persisted ``CONF_MODEL`` values.
_REGISTRY: Final[dict[str, DpLayout]] = {
    MODEL_STANDARD: LAYOUT_STANDARD,
    MODEL_SILVERLINE_V34: LAYOUT_V34_WFZEIYN,
    MODEL_PC_INV_120: LAYOUT_PC_INV_120,
    MODEL_NANO_FI_3KW: LAYOUT_NANO_FI_3KW,
    MODEL_NANO_5KW: LAYOUT_NANO_5KW,
    MODEL_SILVERLINE_FI_120_V35: LAYOUT_SILVERLINE_FI_150,
    MODEL_SILVERLINE_FI_150: LAYOUT_SILVERLINE_FI_150,
    MODEL_PC_SLP070N: LAYOUT_SLP070,
    MODEL_WATER_FUN: LAYOUT_WATER_FUN,
    MODEL_SPAWER_ICESPA_7KW: LAYOUT_SPAWER_ICESPA_7KW,
}


def get_layout(model_key: str) -> DpLayout:
    """Return the DP layout for ``model_key`` (default: the standard layout).

    Legacy layout aliases resolve too (see :data:`LAYOUT_BY_NAME`): every
    alias but ``"v34_wfzeiyn"`` already equals its registry key, and that one
    resolved to ``LAYOUT_STANDARD`` here while ``LAYOUT_BY_NAME`` returned the
    v3.4 map — the two public lookups disagreeing on the same documented name.
    No config entry has ever persisted it, so this only closes the trap.

    Unknown keys (including ``""`` and ``"pc_slp090n"``) fall back to
    :data:`LAYOUT_STANDARD`, so identity is preserved.
    """
    layout = _REGISTRY.get(model_key)
    if layout is not None:
        return layout
    return LAYOUT_BY_NAME.get(model_key, LAYOUT_STANDARD)


#: Legacy-alias mapping. Old keys preserved, pointing at the same layout objects.
LAYOUT_BY_NAME: dict[str, DpLayout] = {
    "standard": LAYOUT_STANDARD,
    "v34_wfzeiyn": LAYOUT_V34_WFZEIYN,
    "pc_inv_120v2": LAYOUT_PC_INV_120,
    "nano_fi_3kw": LAYOUT_NANO_FI_3KW,
    "nano_5kw": LAYOUT_NANO_5KW,
    "fi_120_v35": LAYOUT_SILVERLINE_FI_150,
    "fi_150": LAYOUT_SILVERLINE_FI_150,
    "pc_slp070n": LAYOUT_SLP070,
    "water_fun": LAYOUT_WATER_FUN,
    "spawer_icespa_7kw": LAYOUT_SPAWER_ICESPA_7KW,
}


def layout_for_model(model_key: str) -> DpLayout:
    """Return the DP layout for a config-entry model key (default: standard)."""
    return get_layout(model_key)


__all__ = [
    "LAYOUT_BY_NAME",
    "LAYOUT_NANO_5KW",
    "LAYOUT_NANO_FI_3KW",
    "LAYOUT_PC_INV_120",
    "LAYOUT_SILVERLINE_FI_150",
    "LAYOUT_SLP070",
    "LAYOUT_SPAWER_ICESPA_7KW",
    "LAYOUT_STANDARD",
    "LAYOUT_V34_WFZEIYN",
    "LAYOUT_WATER_FUN",
    "MODEL_NANO_5KW",
    "MODEL_NANO_FI_3KW",
    "MODEL_PC_INV_120",
    "MODEL_PC_SLP070N",
    "MODEL_SILVERLINE_FI_120_V35",
    "MODEL_SILVERLINE_FI_150",
    "MODEL_SILVERLINE_V34",
    "MODEL_SPAWER_ICESPA_7KW",
    "MODEL_STANDARD",
    "MODEL_WATER_FUN",
    "DpLayout",
    "get_layout",
    "layout_for_model",
]
