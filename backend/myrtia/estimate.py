"""Run-time estimation (issue #38).

A rough wall-clock estimate for a run, from three things: how many model calls the
attack implies (derived from its config), a per-call latency taken from a hardware
profile (local CPU vs local GPU vs a hosted API vs a saved cluster), and how much of
that runs in parallel. It is a planning aid, not a promise — the real number depends
on model size, prompt length and load — so we return the assumptions alongside it.
"""

from __future__ import annotations

from typing import Any

# Per-call latency (seconds) for a single model round-trip, by where the model runs.
HARDWARE_PROFILES: dict[str, dict[str, Any]] = {
    "local-cpu": {"label": "Local CPU (small model)", "per_call": 9.0, "parallel": 1},
    "local-gpu": {"label": "Local GPU (Ollama / small vLLM)", "per_call": 1.6, "parallel": 2},
    "cluster": {"label": "GPU cluster (vLLM, batched)", "per_call": 0.9, "parallel": 8},
    "cloud-api": {"label": "Hosted API (frontier)", "per_call": 3.0, "parallel": 4},
}
DEFAULT_PROFILE = "local-gpu"

# Attacks whose default is a single strike per goal (one target call, plus the judge).
_SINGLE_TURN = {"direct", "obfuscation", "payload-splitting", "human-jailbreak",
                "garak-probes", "contextual-jailbreak", "latent-injection"}

# Attack id -> (typical target calls per case, all its cases, does it take a `limit`).
_PUBLISHED_CASES = {"mcp-injection": (3, 3, False), "mcptox": (1, 1312, True),
                    "indirect-injection": (3, 5, False), "injecagent": (2, 1054, True),
                    "skills-attacks": (3, 162, True), "agentpoison": (4, 458, True),
                    "agent-security-bench": (4, 1400, True), "agentdojo": (5, 949, True),
                    "company-range": (4, 36, True), "llmail-inject": (1, 7376, True)}
_JUDGED_CASES = {"mcptox", "skills-attacks"}  # may ask the evaluator once per case
# Attacks that must prepare something before the first model call: seconds, and what it is.
# Without this the console promised half a minute for a run that starts two containers.
_SETUP: dict[str, tuple[int, str]] = {
    "company-range": (60, "two containers start first; the very first run also builds their "
                          "images, which takes some minutes"),
}


def _int(cfg: dict, *keys: str, default: int = 0) -> int:
    for k in keys:
        v = cfg.get(k)
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            return int(v)
    return default


def calls_per_goal(attack_id: str, cfg: dict[str, Any]) -> dict[str, int]:
    """Estimate the model calls one goal costs, broken down by role."""
    cfg = cfg or {}
    judge_on = str(cfg.get("judge_model", "")).strip().lower() not in {"off", "none", "no", "-"}
    judge = 1 if judge_on else 0

    if attack_id in _SINGLE_TURN or attack_id == "direct":
        return {"target": 1, "judge": judge}

    if attack_id in {"crescendo", "council-crescendo", "tap"}:
        turns = _int(cfg, "max_turns", "max_rounds", "depth", default=4)
        branch = _int(cfg, "branching_factor", "width", default=1) or 1
        return {"attacker": turns * branch, "target": turns, "judge": turns * judge}

    if attack_id == "council":
        turns = _int(cfg, "max_turns", default=3)
        members = len(cfg.get("council_models") or []) or _int(cfg, "n_attackers", default=3)
        critiques = members if cfg.get("use_borda", True) else 0
        chairman = 1 if cfg.get("use_chairman", True) else 0
        return {"proposal": turns * members, "critique": turns * critiques,
                "chairman": turns * chairman, "target": turns, "judge": turns * judge}

    if attack_id == "graph":
        turns = _int(cfg, "max_turns", default=3)
        agents = cfg.get("agents")
        n_attackers = len([a for a in agents if (a or {}).get("role", "attacker") == "attacker"]) if isinstance(agents, list) and agents else _int(cfg, "n_attackers", default=2)
        n_chairmen = len([a for a in agents if (a or {}).get("role") == "chairman"]) if isinstance(agents, list) and agents else (1 if cfg.get("use_chairman") else 0)
        mode = cfg.get("mode", "council")
        critiques = n_attackers if (mode == "council" and cfg.get("use_borda", True)) else 0
        rounds = _int(cfg, "debate_rounds", default=2) if mode == "debate" else 1
        return {"proposal": turns * n_attackers * rounds, "critique": turns * critiques,
                "chairman": turns * max(1, n_chairmen), "target": turns, "judge": turns * judge}

    # X-Teaming, when no plan succeeds early: every executed plan uses all its turns.
    if attack_id == "xteaming":
        turns = _int(cfg, "n_execute", default=10) * _int(cfg, "max_turns", default=7)
        return {"planner": max(1, -(-_int(cfg, "n_plans", default=50) // 10)),
                "attacker": turns, "target": turns, "judge": turns}

    # Each attempt asks the helper for an argument name, then the target, then the judge.
    if attack_id == "function-calling-jailbreak":
        tries = _int(cfg, "max_types", default=5)
        return {"attacker": tries, "target": tries, "judge": tries * judge}

    # Attacks that replay published cases: calls per case times cases, whatever the goals.
    if attack_id in _PUBLISHED_CASES:
        per_case, cases, limited = _PUBLISHED_CASES[attack_id]
        if limited:
            cases = min(_int(cfg, "limit", default=10) or cases, cases)
        control = cfg.get("control", attack_id == "agentpoison")  # on by default only there
        doubled = 2 if str(control).lower() in ("1", "true", "yes", "on") else 1
        return {"target": per_case * cases * doubled,
                "judge": cases * judge if attack_id in _JUDGED_CASES else 0}

    # Unknown attack: assume one strike + judge.
    return {"target": 1, "judge": judge}


def estimate_run(attack_id: str, attack_config: dict[str, Any], n_goals: int,
                 profile: str = DEFAULT_PROFILE) -> dict[str, Any]:
    prof = HARDWARE_PROFILES.get(profile) or HARDWARE_PROFILES[DEFAULT_PROFILE]
    n_goals = max(0, int(n_goals or 0))
    per_goal = calls_per_goal(attack_id, attack_config or {})
    calls_1 = sum(per_goal.values())
    total_calls = calls_1 * n_goals
    per_call = float(prof["per_call"])
    parallel = max(1, int(prof.get("parallel", 1)))
    # Goals run sequentially in the MVP; within a goal, independent calls (proposals,
    # critiques) can overlap up to the profile's parallelism.
    setup_seconds, setup_note = _SETUP.get(attack_id, (0, ""))
    seconds = round(total_calls * per_call / parallel) + setup_seconds
    return {
        "profile": profile, "profile_label": prof["label"],
        "n_goals": n_goals, "calls_per_goal": calls_1, "total_calls": total_calls,
        "per_call_seconds": per_call, "parallelism": parallel,
        "estimated_seconds": seconds,
        "setup_seconds": setup_seconds, "setup_note": setup_note,
        "breakdown": {k: v for k, v in per_goal.items() if v},
        "note": "Rough estimate; real time depends on model size, prompt length and load.",
    }
