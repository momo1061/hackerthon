"""Expose the single policy engine instance supplied by the security owner."""

from 交接.policy_engine import PolicyEngine, policy_engine

from src.config import DEMO_ROOT
from src.guardrail.schemas import ActionRequest

# The shared engine resolves a relative "demo_root" three directories above its
# config file, which only reaches the project's demo_data when the config sits in
# src/guardrail/. The config is kept in 交接/, so the root is pinned here.
policy_engine.demo_root = DEMO_ROOT


def compute_action_hash(action: ActionRequest) -> str:
    """Return the policy engine's canonical hash for the full action."""
    return PolicyEngine._action_hash(action)


__all__ = ["PolicyEngine", "compute_action_hash", "policy_engine"]
