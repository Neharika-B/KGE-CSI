"""KGE-CSI objective function for intermittent and ephemeral rivers."""

from .core import (
    DEFAULT_TAU_FRACTION,
    KGE_NAN_PENALTY,
    MIN_DAYS,
    KGECSIResult,
    csi,
    kge,
    kge_csi,
    kge_csi_components,
    kge_nonzero,
    no_flow_fraction,
    no_flow_threshold,
)

__version__ = "0.1.0"

__all__ = [
    "DEFAULT_TAU_FRACTION",
    "KGE_NAN_PENALTY",
    "MIN_DAYS",
    "KGECSIResult",
    "csi",
    "kge",
    "kge_csi",
    "kge_csi_components",
    "kge_nonzero",
    "no_flow_fraction",
    "no_flow_threshold",
]
