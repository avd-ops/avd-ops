"""Offline, deterministic State & Simulation Digital Twin prototype (Tier A, $0 Azure spend)."""

from .redaction import RedactionViolationError, validate_contract_redaction
from .twin import (
    C11_TTL_DAYS,
    C25_TTL_DAYS,
    C27_TTL_DAYS,
    PROVABLE_IN_STATE_TWIN,
    REQUIRES_EPHEMERAL_TWIN,
    assess_freshness,
    simulate_host_drain,
    simulate_tp01_logon_storm,
)

__all__ = [
    "C11_TTL_DAYS",
    "C25_TTL_DAYS",
    "C27_TTL_DAYS",
    "PROVABLE_IN_STATE_TWIN",
    "REQUIRES_EPHEMERAL_TWIN",
    "RedactionViolationError",
    "assess_freshness",
    "simulate_host_drain",
    "simulate_tp01_logon_storm",
    "validate_contract_redaction",
]
