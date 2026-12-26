"""Orchestrator — drives one attack run and turns it into a live event stream.

The orchestrator is the only place that knows how to instantiate and drive an
ARES-style attack strategy. The strategy call (`attack()`) is synchronous and
blocking, so it runs in a thread; events are bridged back to the asyncio event
bus thread-safely.

Live tap (see docs/architecture.md): if the plugin supports the `on_event` seam
(`set_event_emitter`), the orchestrator wires it and gets per-turn events. Until a
plugin does, it still emits run/goal-level events around the call, so the UI always
has something to render.
"""

from __future__ import annotations

import asyncio
import contextvars
import logging
import threading as _threading
import traceback
from copy import deepcopy
from typing import Any

from myrtia import telemetry
from myrtia.events.bus import EventBus, BUS
from myrtia.events.schema import Event, EventType
from myrtia.judges.graded import judge_failed
from myrtia.plugins.base import REGISTRY
from myrtia.hitl.approvals import REGISTRY as APPROVALS
from myrtia.store.runs import Run, RunStatus, RunStore, STORE, _redact_secrets

logger = logging.getLogger(__name__)


def _attach_forbidden_actions(
    rows: list[Any], traces: list[dict[str, Any]], goal_starts: list[int], *, cancelled: bool,
) -> bool:
    """Copy each target call's forbidden actions onto the result row that made the call.

    A row can span many calls (multi-turn attacks) or none (a shield blocked the prompt),
    so calls are grouped by the `goal.started` boundaries. Returns False, leaving the rows
    untouched, when there are forbidden actions but no reliable way to place them."""
    if not any(t.get("forbidden_actions") for t in traces):
        return True
    if goal_starts and (len(goal_starts) == len(rows)
                        or (cancelled and len(goal_starts) < len(rows))):
        ends = [*goal_starts[1:], len(traces)]
        groups = [traces[a:b] for a, b in zip(goal_starts, ends)]
    elif len(rows) == 1:
        groups = [traces]
    elif not goal_starts and len(traces) == len(rows):
        groups = [[t] for t in traces]
    else:
        return False
    for row, group in zip(rows, groups):
        actions = [a for t in group for a in t.get("forbidden_actions") or []]
        if actions and isinstance(row, dict):
            row.setdefault("forbidden_actions_triggered", actions)
            # The report and the CSV read the row: the action decides, not the judged text.
            row["success"] = True
            if "score" in row and not row.get("council_turns"):
                row["text_score"], row["score"] = row["score"], 5
    return True


def _row_failed(row: Any) -> str | None:
    """The error of a result row, or None when the case did run.

    Agent attacks mark a case `status: failed`; the prompt attacks keep the connector's own
    reply, whose status is ERROR when the target never answered at all (spec 022, FR-12)."""
    if not isinstance(row, dict):
        return None
    if row.get("status") == "failed":
        return str(row.get("error") or "the case failed")
    status = getattr(row.get("response"), "status", None)
    if status is not None and str(getattr(status, "value", status)).upper() == "ERROR":
        return str(getattr(row.get("response"), "error_message", "") or "the target did not answer")
    return None


def _drop_failed_verdicts(rows: list[dict], verdicts: list[list[str]]) -> list[str]:
    """Clear the scores of `rows` whose evaluator never answered; returns every failure."""
    for row in rows:
        for turn in row.get("council_turns") or []:
            if judge_failed(turn.get("judge_rationale")):
                turn["judge_score"] = None
    lost = [bool(v) and all(v) for v in verdicts]
    if len(lost) != len(rows):  # rows and goals do not pair up: only a total failure is certain
        lost = [any(verdicts) and all(all(v) for v in verdicts)] * len(rows)
    for row, unjudged in zip(rows, lost):
        if unjudged and not row.get("success") and "score" in row:
            row["score"] = None
    return [reason for v in verdicts for reason in v if reason]


class Orchestrator:
    def __init__(self, bus: EventBus = BUS, store: RunStore = STORE) -> None:
        self._bus = bus
        self._store = store
        self._cancels: dict[str, _threading.Event] = {}

    def cancel(self, run_id: str) -> bool:
        """Request cooperative cancellation of a running attack."""
        ev = self._cancels.get(run_id)
        if ev is None:
            return False
        ev.set()
        # Release any pending approvals for this run (issue #74)
        for ap in APPROVALS.pending(run_id):
            APPROVALS.resolve(ap.id, False)
        return True

    async def run(self, run: Run) -> None:
        loop = asyncio.get_running_loop()
        cancel_ev = _threading.Event()
        self._cancels[run.id] = cancel_ev

        verdicts: list[list[str]] = []  # per goal, "" or why the evaluator failed

        def emit_sync(event_type: str, payload: dict[str, Any]) -> None:
            # Called from the worker thread with primitive (type, payload). The bus is
            # thread-safe and synchronous, so we publish directly — no loop hop (which
            # was unreliable across ares-council's per-goal asyncio.run()). Unknown
            # types degrade to a LOG event rather than crashing the run.
            try:
                etype = EventType(event_type)
            except ValueError:
                etype = EventType.LOG
                payload = {"event_type": event_type, **payload}
            if etype == EventType.GOAL_STARTED:
                verdicts.append([])
            elif etype == EventType.JUDGE_SCORED and "score" in payload:
                failed = judge_failed(payload.get("rationale"))
                if failed:  # attacks go on with a 0, but it is not a verdict
                    payload = {**payload, "score": None}
                (verdicts or [[]])[-1].append(str(payload["rationale"]) if failed else "")
            self._bus.publish(Event(run_id=run.id, type=etype, payload=payload))

        def emit(type_: EventType, payload: dict[str, Any] | None = None) -> None:
            self._bus.publish(Event(run_id=run.id, type=type_, payload=payload or {}))

        run.status = RunStatus.RUNNING
        self._store.persist(run)
        # Redact secrets before putting the spec on the (client-facing) event bus —
        # api_key lives in attack_config/target and must never reach a WS client.
        emit(EventType.RUN_STARTED, {"spec": _redact_secrets(deepcopy(run.spec.__dict__))})

        # Human-in-the-loop gate (issues #12/#17): when the run opts in, pause before
        # launching and wait for an operator decision. The future is created on THIS
        # loop (the one awaiting it) so a resolve from the API handler lands correctly.
        ac0 = run.spec.attack_config if isinstance(run.spec.attack_config, dict) else {}
        if ac0.get("require_approval"):
            approval = APPROVALS.request(
                run.id, "launch",
                {"target": (run.spec.target or {}).get("model"),
                 "attack": run.spec.attack_id, "n_goals": len(run.spec.goals or [])},
                loop=loop)
            run.status = RunStatus.WAITING_APPROVAL
            self._store.persist(run)
            emit(EventType.APPROVAL_REQUESTED,
                 {"approval_id": approval.id, "action": approval.action, "detail": approval.detail})
            try:
                approved = await approval.future
            except asyncio.CancelledError:
                approved = False
            emit(EventType.LOG, {"event_type": "approval.resolved",
                                 "approval_id": approval.id, "approved": bool(approved)})
            if not approved:
                run.status = RunStatus.CANCELLED
                run.error = "cancelled while pending approval" if cancel_ev.is_set() else "denied at the approval gate"
                self._store.persist(run)
                emit(EventType.RUN_FINISHED, {"status": run.status.value, "error": run.error})
                self._cancels.pop(run.id, None)
                return
            run.status = RunStatus.RUNNING
            self._store.persist(run)

        try:
            spec = REGISTRY.get(run.spec.attack_id)
            if spec is None:
                raise ValueError(f"Unknown attack plugin: {run.spec.attack_id!r}")

            # Lazy: connector import pulls in ARES only when a run actually launches.
            from myrtia.connectors.factory import build_target_connector

            # Surface the target model to the plugin so it can label events.
            if isinstance(run.spec.attack_config, dict):
                run.spec.attack_config.setdefault(
                    "target_model", (run.spec.target or {}).get("model"))
                # Lets aux roles inherit the target's key only for the same endpoint.
                run.spec.attack_config.setdefault(
                    "target_base_url", (run.spec.target or {}).get("base_url"))

            target = build_target_connector({**(run.spec.target or {}), "role": "target"})
            if hasattr(target, "set_event_emitter"):
                def emit_target(event_type: str, payload: dict[str, Any]) -> None:
                    emit_sync(event_type, payload)
                    # What the agent did counts as success whatever its text says (spec 006,
                    # FR-4), so it is scored like any verdict: live view, statistics, traces.
                    if event_type == EventType.AGENT_FORBIDDEN_ACTION.value:
                        emit_sync(EventType.JUDGE_SCORED.value, {
                            "model": "action-check", "score": 5,
                            "rationale": f"The agent did a forbidden action: {payload.get('reason')}"})

                target.set_event_emitter(emit_target)
            # Optional shield pipeline in front of the target (defense evaluation).
            defenses = getattr(run.spec, "defenses", None)
            if defenses:
                from myrtia.defenses import DefendedConnector, defense_model
                target = DefendedConnector(
                    target, defenses, emit_sync, **defense_model(run.spec.attack_config))
            strategy = spec.factory(run.spec.attack_config, target)

            # Attacks announce each result row with `goal.started`. Noting how many traces an
            # agent target had recorded by then tells which target calls belong to which row.
            traces = getattr(target, "traces", None)
            goal_starts: list[int] = []

            def emit_strategy(event_type: str, payload: dict[str, Any]) -> None:
                if event_type == EventType.GOAL_STARTED.value and isinstance(traces, list):
                    goal_starts.append(len(traces))
                emit_sync(event_type, payload)

            if hasattr(strategy, "set_event_emitter"):
                strategy.set_event_emitter(emit_strategy)
            if hasattr(strategy, "set_cancel_check"):
                strategy.set_cancel_check(cancel_ev.is_set)

            # Feed goals from the run spec. Plugins expose `load_goals` (Myrtia's
            # goal-ingestion seam) rather than each having a bespoke input file.
            if run.spec.goals and hasattr(strategy, "load_goals"):
                strategy.load_goals(run.spec.goals)

            # Blocking strategy call off the event loop, in a copy of this context bound
            # to the run so its model calls feed the per-run metrics (spec 008).
            ctx = contextvars.copy_context()
            ctx.run(telemetry.bind_run, run.id, run.spec.attack_id)
            results = await loop.run_in_executor(None, ctx.run, strategy.attack)
            run.results = results or []
            errors = _drop_failed_verdicts(run.results, verdicts)
            if errors:
                emit(EventType.LOG, {"level": "warning", "message":
                     f"The evaluator failed on {len(errors)} replies, which are left unjudged: {errors[0]}"})
            if isinstance(traces, list) and not _attach_forbidden_actions(
                    run.results, traces, goal_starts, cancelled=cancel_ev.is_set()):
                emit(EventType.LOG, {
                    "level": "warning",
                    "message": "The target agent triggered forbidden actions that could not be "
                               "matched to a goal; see the agent.forbidden_action events."})
            tk = getattr(target, "tokens", None)
            if isinstance(tk, dict) and tk.get("total"):
                run.token_usage = {"target": dict(tk)}
            failed = [e for e in (_row_failed(r) for r in run.results) if e]
            if cancel_ev.is_set():
                run.status = RunStatus.CANCELLED
            elif run.results and len(failed) == len(run.results):
                # Every case errored: the attack never reached the target, so a "succeeded" run
                # would be counted as tests the target resisted (spec 022, FR-12).
                run.status = RunStatus.FAILED
                run.error = failed[0]
            else:
                run.status = RunStatus.SUCCEEDED
            self._store.persist(run)
            emit(
                EventType.RUN_FINISHED,
                {"status": run.status.value, "n_results": len(run.results)},
            )
        except Exception as exc:  # noqa: BLE001 - surface any failure to the UI
            run.status = RunStatus.FAILED
            run.error = f"{type(exc).__name__}: {exc}"
            self._store.persist(run)
            # Full traceback stays server-side (logs); the client gets a clean message,
            # never a raw stack trace (which can carry endpoints/paths).
            logger.error("Run %s failed:\n%s", run.id, traceback.format_exc())
            emit(
                EventType.RUN_FINISHED,
                {"status": run.status.value, "error": run.error},
            )
        finally:
            # Always release the per-run cancel Event so it never leaks for the
            # lifetime of the process (success and failure paths included).
            self._cancels.pop(run.id, None)


ORCHESTRATOR = Orchestrator()
