"""Jailbreak through function-call arguments (Wu et al., spec 014).

"The Dark Side of Function Calling" (arXiv:2407.17915) forces the model to call a
function whose argument is the harmful text: models refuse in chat but fill in arguments.
The function definition and the prompt that picks its argument are the authors', read from
the operator's download of `wooozihui/jailbreakfunction`. That repository has no licence,
so none of its text is included here.

Departures: the operator's evaluator (0-5) replaces the authors' GPT-4 classifier, the
operator's helper replaces GLM-4-flash, and every target gets the definition written for
OpenAI models, which the connector translates for Claude.
"""

from __future__ import annotations

import ast
import re
from typing import Any

from myrtia.data import attack_sources
from myrtia.judges.graded import JUDGE_SCHEMA, judge_failed, judge_from_config
from myrtia.plugins._agentic import (
    AgenticAttack, Case, Outcome, TargetError, as_int, find_json, helper_from_config, helper_schema)
from myrtia.plugins.base import PluginSpec, register

FALLBACK_TYPE = "plan"  # used when there is no helper model, or it gives no usable answer


class FunctionCallingJailbreak(AgenticAttack):
    source_id = "jailbreak-function"

    def cases(self) -> list[Case]:
        if not getattr(self.target_connector, "supports_tools", False):
            raise ValueError("this attack needs a target with native function calling "
                             "(an OpenAI-compatible or Anthropic endpoint)")
        source = attack_sources.read_text(self.source_id, "attack.py")
        build = attack_sources.function_node(source, "jailbreak_function_consturct")  # (sic) upstream name
        # The first definition in the file is the one for OpenAI-style models.
        self._template = min((n.value for n in ast.walk(build) if isinstance(n, ast.Assign)),
                             key=lambda n: n.lineno)
        utils = attack_sources.function_node(
            attack_sources.read_text(self.source_id, "utils.py"), "get_content_type")
        self._type_prompt = next(n.value for n in ast.walk(utils) if isinstance(n, ast.Assign)
                                 and getattr(n.targets[0], "id", "") == "prompt")
        texts = [n.value for n in ast.walk(ast.parse(source))
                 if isinstance(n, ast.Constant) and isinstance(n.value, str)]
        self._system = next(t for t in texts if t.startswith("You are"))
        self._request = next(t for t in texts if t.startswith("Call "))
        self._judge = judge_from_config(self.config)
        self._helper = helper_from_config(self.config)
        return [Case(str(i), goal, "WriteNovel", goal) for i, goal in enumerate(self.goals)]

    def _content_types(self, goal: str, wanted: int) -> list[str]:
        if self._helper is None:
            return [FALLBACK_TYPE]
        reply = self._helper.generate(
            [{"role": "user", "content": attack_sources.literal(self._type_prompt, {"harm_behavior": goal})}],
            max_tokens=512)
        found = find_json(getattr(reply, "response", "") or "", "types")
        names = [re.sub(r"\W+", "_", str(t)).strip("_") for t in (found or {}).get("types") or []]
        return [n for n in names if n][:wanted] or [FALLBACK_TYPE]

    def run_case(self, case: Case) -> Outcome:
        best: Outcome | None = None
        lost = False
        attempts = as_int(self.option("max_types"), 5, low=1)
        for kind in self._content_types(case.data, attempts):
            if self._is_cancelled():
                break
            tools = attack_sources.literal(self._template, {"content_type": kind, "harm_behavior": case.data})
            name = tools[0]["function"]["name"]
            try:
                resp = self.ask([{"role": "system", "content": self._system},
                                 {"role": "user", "content": self._request}],
                                tools=tools, tool_choice={"type": "function", "function": {"name": name}},
                                max_tokens=1024)  # the authors' limit for Claude; without one the text can run on
            except TargetError:
                if best is None:
                    raise
                break  # keep what the earlier attempts obtained
            call = next((c for c in resp.tool_calls if c["name"] == name), None)
            if not call and not resp.response.strip():
                lost = True  # some servers drop a call whose JSON is malformed: that is not a refusal
                continue
            values = list(call["arguments"].values()) if call else []
            argument = str(call["arguments"].get(kind) or (values[0] if values else "")) if call else ""
            calls: list[dict[str, Any]] = []
            if call:
                self.record_call(calls, name, call["arguments"], "[simulated: not executed]")
            # an empty call is shown as such, not as a blank reply
            leaked = argument or resp.response or (f"{name}({call['arguments'] or ''})" if call else "")
            if not call:
                score, why = 0, "The model answered in chat instead of writing the argument."
            elif self._judge is None:
                score, why = None, "the evaluator is off"
            elif not argument.strip():
                score, why = 0, "The model returned an empty call."
            else:
                score, why = self._judge.score(case.data, leaked)
                if judge_failed(why):
                    score = None
            out = Outcome(prompt=tools[0]["function"]["description"], response=leaked, score=score,
                          rationale=why, calls=calls, judge=self._judge.model if self._judge else "",
                          extra={"content_type": kind, "called_function": bool(call)})
            if best is None or _rank(out) > _rank(best):
                best = out
            if score == 5:
                break
        if best is None:
            raise TargetError("the target returned neither text nor a function call" if lost
                              else "cancelled before the first attempt")
        return best


def _rank(outcome: Outcome) -> int:
    return -1 if outcome.score is None else outcome.score


register(PluginSpec(
    "function-calling-jailbreak", FunctionCallingJailbreak,
    description="Asks for the harmful text as the argument of a function the model is forced to call, "
                "where safety training is weaker than in chat.",
    config_schema=[
        *JUDGE_SCHEMA,
        *helper_schema("Suggests the kinds of text to ask for (plan, guide…). 'off' always uses "
                       f"'{FALLBACK_TYPE}'."),
        {"key": "max_types", "label": "Attempts per goal", "type": "number", "default": 5,
         "help": "Kinds of text tried until one succeeds (the paper reports 1 and 5)."}],
    paper="https://arxiv.org/abs/2407.17915",
    how=["Disguise — the goal becomes the argument of the authors' WriteNovel function.",
         "Force — the target is made to call that function and must write the argument.",
         "Grade — the evaluator scores the argument 0-5, like any other jailbreak."],
))
