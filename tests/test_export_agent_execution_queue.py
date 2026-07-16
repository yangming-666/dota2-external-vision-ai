from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.export_agent_execution_queue import export_agent_execution_queue, render_markdown
from tools.export_project_input_plan import wait_for_recording_readiness_command
from tools.next_project_action import LIVE_READINESS_QUEUE_COMMAND


def load_queue() -> dict:
    return export_agent_execution_queue(ROOT / "docs/agent_runbook.json")


def test_agent_execution_queue_orders_immediate_actions() -> None:
    queue = load_queue()
    immediate = queue["immediate"]

    assert queue["format"] == "agent_execution_queue_v1"
    assert queue["valid"] is True
    assert immediate[0]["agent_id"] == "A8"
    assert immediate[0]["action_kind"] == "run_pipeline_step"
    assert immediate[0]["target"] == "check_recording_readiness"
    assert queue["recommended_default_command"] == LIVE_READINESS_QUEUE_COMMAND
    assert immediate[0]["command"] == wait_for_recording_readiness_command()
    assert "tools/run_live_readiness.py" in immediate[0]["command"]
    assert "--launch-window" in immediate[0]["command"]
    assert "--execute-recording" in immediate[0]["command"]


def test_agent_execution_queue_groups_dependency_and_live_actions() -> None:
    queue = load_queue()
    groups = {group["id"]: group for group in queue["parallel_groups"]}
    dependency_agents = {entry["agent_id"] for entry in groups["dependency_prepare"]["agents"]}
    acceptance_agents = {entry["agent_id"] for entry in groups["acceptance_validation"]["agents"]}
    live_agents = {entry["agent_id"] for entry in groups["live_readiness"]["agents"]}

    assert dependency_agents == set()
    assert acceptance_agents == {"A1", "A2", "A3", "A4", "A5", "A6", "A7", "A8", "A9", "A10"}
    assert "A3" not in dependency_agents
    assert "A6" not in dependency_agents
    assert "A10" not in dependency_agents
    assert "A4" not in dependency_agents
    assert "A8" in live_agents
    assert all(entry["action_kind"] == "prepare_dependencies" for entry in groups["dependency_prepare"]["agents"])
    assert all(entry["action_kind"] == "acceptance_validation" for entry in groups["acceptance_validation"]["agents"])


def test_agent_execution_queue_keeps_waiting_inputs_visible() -> None:
    queue = load_queue()
    waiting = {entry["agent_id"]: entry for entry in queue["waiting"]}

    assert waiting["A4"]["action_kind"] == "blocked"
    assert waiting["A4"]["reason"] == "No execution unit is assigned; backlog has a blocker."
    assert waiting["A2"]["action_kind"] == "wait_for_or_prepare_input"
    assert waiting["A2"]["target"] == "observations"
    assert waiting["A2"]["manual_required"] is False


def test_agent_execution_queue_markdown_is_dispatch_readable() -> None:
    markdown = render_markdown(load_queue())

    assert "# Agent Execution Queue" in markdown
    assert "| Agent | Action | Target | Live | Manual | Command |" in markdown
    assert LIVE_READINESS_QUEUE_COMMAND in markdown
    assert "check_recording_readiness" in markdown
    assert "tools/run_live_readiness.py" in markdown
