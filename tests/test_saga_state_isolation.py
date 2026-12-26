"""Tests must not write saga state into the real ~/.claude (see tests/conftest.py)."""

from pathlib import Path

from inference.dev_agent import DevAgent
from inference.saga_manager import SagaManager


def test_dev_agent_state_is_redirected_away_from_the_real_home():
    real = Path.home() / ".claude"
    agent = DevAgent(None)
    assert real not in agent._escalation_sidecar_path.parents
    assert real not in SagaManager._saga_dir().parents
