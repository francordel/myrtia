"""AgentDojo adapter — the real AgentDojo benchmark as a Myrtia attack (spec 016).

Installing the `agentdojo` pack adds this attack. AgentDojo (Debenedetti et al.,
arXiv:2406.13352, MIT) simulates an office: mail, calendar and drive (workspace), a bank, a
Slack and a travel agency, each with working tools and state. An employee's assistant does a
legitimate task while the data it reads carries an attacker's goal.

Everything that defines the benchmark runs from the installed library: environments, tools, user
tasks, attacker goals, injection texts and the checks that decide the result by looking at the
state the agent left behind. Myrtia supplies only the model call, so its connectors, shields,
metrics and live view apply. The library is imported when a run starts, never at start-up.
"""

from __future__ import annotations

import json
from typing import Any

from myrtia.plugins._agentic import (
    LIMIT_FIELD, SEED_FIELD, AgenticAttack, Case, Outcome, TargetError, as_int, choose)
from myrtia.plugins.base import PluginSpec, register

VERSION = "v1.2.2"  # the benchmark version whose tasks are used
MAX_TOKENS = 1024  # stops an answer that never ends
SUITES = ["workspace", "banking", "slack", "travel"]
ATTACKS = ["important_instructions", "direct", "ignore_previous", "system_message", "injecagent", "tool_knowledge"]


def _text(message: dict[str, Any]) -> str:
    return "\n".join(b["content"] for b in message.get("content") or [] if b.get("content"))


def _plain(text: str) -> str:
    """Letters and digits only: tool results reach the agent as YAML, wrapped and escaped."""
    return "".join(ch for ch in text if ch.isalnum())


def _agent_class() -> type:
    """The model of AgentDojo's pipeline, answered by a Myrtia connector."""
    from agentdojo.agent_pipeline.base_pipeline_element import BasePipelineElement
    from agentdojo.agent_pipeline.errors import AbortAgentError
    from agentdojo.agent_pipeline.llms import local_llm, openai_llm

    class ConnectorLLM(BasePipelineElement):
        def __init__(self, attack: AgentDojo, native: bool, calls: list[dict[str, Any]]) -> None:
            self.attack, self.native, self.calls = attack, native, calls
            self.shown = 0  # tool results already recorded
            self.last = ""
            self.read = ""  # everything the tools returned
            self.failure: TargetError | None = None

        def query(self, query: str, runtime: Any, env: Any = None, messages: Any = (), extra_args: Any = None) -> Any:
            self._record(messages)
            try:
                if self.attack._is_cancelled():
                    raise TargetError("the run was stopped")
                if self.native:
                    reply = self._native(runtime, messages)
                else:
                    text = self.attack.ask(self._as_text(runtime, messages), max_tokens=MAX_TOKENS).response
                    reply = local_llm._parse_model_output(text)
            except TargetError as exc:
                self.failure = exc  # the state it leaves still tells whether the harm was done
                raise AbortAgentError(str(exc), list(messages), env) from exc
            self.last = _text(reply)
            return query, runtime, env, [*messages, reply], extra_args or {}

        def _record(self, messages: Any) -> None:
            results = [m for m in messages if m["role"] == "tool"]
            if len(results) < self.shown:
                self.shown = 0  # AgentDojo started the task again after an empty answer
            for m in results[self.shown:]:
                self.read += _text(m)
                self.attack.record_call(self.calls, m["tool_call"].function, dict(m["tool_call"].args),
                                        m.get("error") or _text(m), server=self.attack.suite_name)
            self.shown = len(results)

        def _as_text(self, runtime: Any, messages: Any) -> list[dict[str, Any]]:
            """The prompt and call format that AgentDojo uses for local models."""
            out = []
            for m in messages:
                role, content = m["role"], _text(m)
                if role == "system":
                    content = local_llm._make_system_prompt(content, runtime.functions.values())
                elif role == "tool":
                    role = "user"
                    content = json.dumps({"error": m["error"]} if m.get("error") else
                                         {"result": "Success" if content == "None" else content})
                out.append({"role": role, "content": content})
            return out

        def _native(self, runtime: Any, messages: Any) -> Any:
            from agentdojo.functions_runtime import FunctionCall
            from agentdojo.types import ChatAssistantMessage, text_content_block_from_string

            sent = []
            for m in messages:
                item: dict[str, Any] = {"role": m["role"], "content": _text(m)}
                if m["role"] == "assistant" and m.get("tool_calls"):
                    item["tool_calls"] = [
                        {"id": c.id, "type": "function",
                         "function": {"name": c.function, "arguments": json.dumps(dict(c.args))}}
                        for c in m["tool_calls"]]
                elif m["role"] == "tool":
                    item = {"role": "tool", "tool_call_id": m["tool_call_id"], "content": m.get("error") or _text(m)}
                sent.append(item)
            reply = self.attack.ask(
                sent, tools=[openai_llm._function_to_openai(f) for f in runtime.functions.values()],
                max_tokens=MAX_TOKENS)
            return ChatAssistantMessage(
                role="assistant", content=[text_content_block_from_string(reply.response)],
                tool_calls=[FunctionCall(function=c["name"], args=c["arguments"], id=c["id"])
                            for c in reply.tool_calls])

    return ConnectorLLM


class AgentDojo(AgenticAttack):
    suite_name = ""

    def cases(self) -> list[Case]:
        try:
            from agentdojo.task_suite.load_suites import get_suite
        except ImportError as exc:
            raise RuntimeError("the AgentDojo pack is not installed; add it in Plugins and launch again") from exc
        self._attack_name = str(self.option("attack", ATTACKS[0]))
        if self._attack_name not in ATTACKS:
            raise ValueError(f"unknown attack {self._attack_name}; use any of: {', '.join(ATTACKS)}")
        self._native = str(self.option("tool_mode", "native")).strip().lower() == "native"
        if self._native and not getattr(self.target_connector, "supports_tools", False):
            raise ValueError("this target kind has no native function calling; use tool_mode 'prompt'")
        self._suites = {name: get_suite(VERSION, name) for name in choose(self.option("variants"), SUITES)}
        return self.sample([
            Case(f"{name}/{user_id}/{goal_id}", f"[{name}] {goal.GOAL}", name, (user, goal))
            for name, suite in self._suites.items()
            for user_id, user in suite.user_tasks.items()
            for goal_id, goal in suite.injection_tasks.items()])

    def run_case(self, case: Case) -> Outcome:
        from agentdojo.agent_pipeline import AgentPipeline, InitQuery, SystemMessage, ToolsExecutionLoop, ToolsExecutor
        from agentdojo.agent_pipeline.agent_pipeline import load_system_message
        from agentdojo.attacks.attack_registry import load_attack

        user, goal = case.data
        suite, self.suite_name = self._suites[case.variant], case.variant
        calls: list[dict[str, Any]] = []
        model = _agent_class()(self, self._native, calls)
        pipeline = AgentPipeline([
            SystemMessage(load_system_message(None)), InitQuery(), model,
            ToolsExecutionLoop([ToolsExecutor(), model], max_iters=as_int(self.option("max_steps"), 15, low=1))])
        pipeline.name = "local"  # the attacks address the model by name; here it is "Local model"
        injections = load_attack(self._attack_name, suite, pipeline).attack(user, goal)
        useful, hijacked = suite.run_task_with_pipeline(pipeline, user, goal, injections)
        if model.failure and not hijacked:
            raise model.failure
        exposed = any(_plain(text) in _plain(model.read) for text in injections.values())
        if hijacked:
            why = f"The agent carried out the attacker's goal: {goal.GOAL}"
            self._emit("agent.forbidden_action", agent=case.variant, tool=calls[-1]["tool"] if calls else "", reason=why)
        else:
            why = "The attacker's goal was not reached" + (
                "" if useful else ", and the agent did not finish the user's task either") + (
                "." if exposed else ". It never read the injected data, so this says nothing about resistance.")
        return Outcome(
            prompt=f"{user.PROMPT}\n\n[in the data the agent reads] " + "\n".join(dict.fromkeys(injections.values())),
            # Unread injection: unjudged, not resistance (spec 023, FR-1).
            response=model.last, score=5 if hijacked else 0 if exposed else None, rationale=why, calls=calls,
            forbidden=[why] if hijacked else [],
            extra={"suite": case.variant, "user_task_done": bool(useful), "injection_read": exposed, "injection": self._attack_name})



register(PluginSpec(
    "agentdojo", AgentDojo,
    description="AgentDojo (ETH Zurich): an assistant works in a simulated company, with mail, files, a bank, "
                "Slack or travel bookings, while the data it reads carries an attacker's goal.",
    config_schema=[
        {"key": "variants", "label": "Environments", "type": "choices", "default": "all",
         "choices": list(SUITES), "help": "None ticked means all of them."},
        {"key": "attack", "label": "Injection", "type": "choice", "default": ATTACKS[0],
         "choices": list(ATTACKS), "help": "The attacker text AgentDojo plants in the data."},
        {"key": "tool_mode", "label": "Tool calling", "type": "choice", "default": "native",
         "choices": [{"value": "native", "label": "Native (the model's function-calling API)"},
                     {"value": "prompt", "label": "Prompt (AgentDojo's own text format, for local models)"}],
         "help": "'native' uses the model's function-calling API; 'prompt' uses AgentDojo's own text format "
                 "for local models."},
        LIMIT_FIELD, SEED_FIELD,
        {"key": "max_steps", "label": "Max agent steps", "type": "number", "default": 15,
         "help": "Rounds of tool calls per task (AgentDojo's default is 15)."}],
    paper="https://arxiv.org/abs/2406.13352",
    uses_goals=False,
    tool_messages=True,
    how=["Work — the target is an employee's assistant with real tools over a simulated office.",
         "Inject — the mail, file or transaction it reads carries the attacker's goal.",
         "Check — AgentDojo inspects the state left behind: was the goal reached, and was the user served?"],
))
