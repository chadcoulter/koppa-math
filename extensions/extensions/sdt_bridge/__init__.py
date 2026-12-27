"""E13 — SDT Bridge extension for koppa-extension.

Survey experiment: koppa-math koppa origin algebra ↔ SDT Engine ϟ/Ϟ kinematic bridge.

See sdt_bridge.py for the full correspondence tests.
"""

from .sdt_bridge import (
    SDTConstants,
    SDTBody,
    SDT_BODIES,
    sdt_koppa_from_orbital,
    sdt_koppa_from_period,
    test_anchor_law_correspondence,
    test_zero_provenance_correspondence,
    test_koppa_vs_sdt_hierarchy,
    test_physical_scales,
    test_anchor_law_falsifier,
    schema,
)

__all__ = [
    "SDTConstants",
    "SDTBody", 
    "SDT_BODIES",
    "sdt_koppa_from_orbital",
    "sdt_koppa_from_period",
    "test_anchor_law_correspondence",
    "test_zero_provenance_correspondence",
    "test_koppa_vs_sdt_hierarchy",
    "test_physical_scales",
    "test_anchor_law_falsifier",
    "schema",
]