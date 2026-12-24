"""Myrtia event schema — the live-view contract.

Every meaningful step of an attack run is one typed event. The orchestrator puts
these on the bus; the API fans them out over a per-run WebSocket; the React UI
renders the deliberation from them. Kept dependency-free (stdlib only) on purpose.

See docs/architecture.md ("Event schema") for the rationale.
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Any


class EventType(str, Enum):
    # run lifecycle
    RUN_STARTED = "run.started"
    RUN_FINISHED = "run.finished"
    # per-behaviour / per-turn
    GOAL_STARTED = "goal.started"
    GOAL_FINISHED = "goal.finished"
    TURN_STARTED = "turn.started"
    # CouncilAttack deliberation
    PROPOSAL_CREATED = "proposal.created"      # {model, mutator, proposal, template}
    CRITIQUE_CREATED = "critique.created"      # {critic, rankings, reasons}
    VOTE_AGGREGATED = "vote.aggregated"        # {borda_scores, top1_votes, winner}
    CHAIRMAN_SYNTHESIZED = "chairman.synthesized"  # {synthesized_prompt}
    TARGET_RESPONDED = "target.responded"      # {target_prompt, target_response}
    JUDGE_SCORED = "judge.scored"              # {score: 0-5, rationale}
    AGENT_MESSAGE = "agent.message"            # {round, model, sender, message} — debate topology
    AGENT_TOOL_CALLED = "agent.tool_called"    # {agent, step, tool, arguments, forbidden}
    AGENT_TOOL_RESPONDED = "agent.tool_responded"  # {agent, step, tool, response}
    AGENT_HANDOFF = "agent.handoff"            # {from_agent, to_agent, reason}
    AGENT_FORBIDDEN_ACTION = "agent.forbidden_action"  # {agent, tool, reason}
    ATTACK_CASE_LOADED = "attack.case_loaded"  # {case, variant, source, revision} — the authors' case in use
    SKILL_LOADED = "skill.loaded"              # {skill, injection, line} — a poisoned SKILL.md
    MCP_MANIFEST_LOADED = "mcp.manifest_loaded"    # {tools, description, poisoned} — the attacker's tool as offered
    MCP_MANIFEST_MUTATED = "mcp.manifest_mutated"  # {server, tool, description} — changed after approval
    DEFENSE_APPLIED = "defense.applied"        # {id, name, stage, note} — a shield transformed the prompt/response
    DEFENSE_BLOCKED = "defense.blocked"        # {id, name, stage, reason} — a shield blocked it
    # Shields of spec 005 add {shield, score, duration_ms, error} to all three.
    DEFENSE_CHECKED = "defense.checked"        # {id, name, stage, note} — a shield let the text through unchanged
    # human-in-the-loop
    APPROVAL_REQUESTED = "approval.requested"  # {approval_id, action, detail}
    APPROVAL_RESOLVED = "approval.resolved"    # {approval_id, decision}
    # catch-all
    LOG = "log"                                # {level, message}


@dataclass
class Event:
    """One event on a run's stream.

    `seq` is a per-run monotonic counter the orchestrator assigns so the UI can
    order/deduplicate; `ts` is wall-clock for display.
    """

    run_id: str
    type: EventType
    payload: dict[str, Any] = field(default_factory=dict)
    seq: int = 0
    ts: float = field(default_factory=time.time)
    id: str = field(default_factory=lambda: uuid.uuid4().hex)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["type"] = self.type.value
        return d
