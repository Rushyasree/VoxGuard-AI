"""Policy configuration loader and per-request override resolver."""

from __future__ import annotations

import copy
import json
from pathlib import Path

from app.schemas import PolicyDefinition, PolicyOverride


class PolicyConfigError(RuntimeError):
    """Raised when the policy configuration file cannot be loaded or validated."""


def load_policy_bundle(policies_path: str | Path) -> tuple[str, list[PolicyDefinition]]:
    """Load and validate demonstration policy definitions from JSON config."""
    path = Path(policies_path)
    if not path.exists():
        raise PolicyConfigError(f"Policy configuration file not found: {path}")

    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PolicyConfigError(f"Failed to parse policy configuration: {exc}") from exc

    version = raw.get("policy_version")
    raw_policies = raw.get("policies")
    if not isinstance(version, str) or not isinstance(raw_policies, list):
        raise PolicyConfigError("Policy config must include 'policy_version' and 'policies' list.")

    policies = [PolicyDefinition.model_validate(item) for item in raw_policies]
    return version, policies


def apply_policy_overrides(
    base_policies: list[PolicyDefinition],
    overrides: list[PolicyOverride],
) -> list[PolicyDefinition]:
    """Return a deep-copied list of policies with per-request overrides applied."""
    if not overrides:
        return [p.model_copy(deep=True) for p in base_policies]

    override_map = {ov.rule_id: ov for ov in overrides}
    resolved: list[PolicyDefinition] = []
    for policy in base_policies:
        cloned = policy.model_copy(deep=True)
        ov = override_map.get(cloned.rule_id)
        if ov is not None:
            if ov.enabled is not None:
                cloned.enabled = ov.enabled
            if ov.severity is not None:
                cloned.severity = ov.severity
            if ov.parameters is not None:
                merged_params = copy.deepcopy(cloned.parameters)
                merged_params.update(ov.parameters)
                cloned.parameters = merged_params
        resolved.append(cloned)
    return resolved
