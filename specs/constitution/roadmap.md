# Roadmap

Order of features. A feature moves to **Done** when its pull request is merged and its
spec is validated. Detailed history before specs were adopted lives in `BACKLOG.md` and
`docs/audit-log.md`.

## Done (before specs)

- Core loop: orchestrator, event bus, WebSocket live view, run store on SQLite.
- Attack plugins: classic single-turn attacks, multi-turn attacks and multi-agent
  attacks (council, council-crescendo), with adapters for ARES, garak and PyRIT.
- Graph builder: preset topologies and a custom canvas for multi-agent attacks.
- Run history, statistics dashboard, CSV and report export, shields.

## Next

| # | Feature | Summary | Status |
|---|---|---|---|
| 001 | `ui-e2e-tests` | Behaviour scenarios for the web UI run automatically in a real browser, against a simulated model, locally and on every pull request. | Implemented |
| 002 | `agent-cards` | Agent nodes on the canvas show what each agent carries (name, description, prompt, tools, priming) and let the operator add or remove those parts, and add agents, directly from the node. | Implemented |
| 003 | `canvas-preview` | Try the current graph against one goal from a panel docked on the canvas, with the active agent highlighted, without leaving the builder. | In progress |
| 004 | `execution-trace` | Each turn shows its steps with durations, so the operator can see where time goes and which agent or tool acted. | Not started |
| 005 | `guardrails-shields` | Checks from the OpenAI open-source guardrails library, and whole guardrails configurations, run as shields in the same pipeline as the literature shields. | Implemented |
| 006 | `agent-targets` | Agents built with the OpenAI Agents SDK as targets: tool calls and handoffs are traced, and forbidden actions count as attack success. Ships a sandbox agent with simulated tools. | Implemented |
| 007 | `mcp-injection` | Published attacks through MCP tool descriptions (tool poisoning, tool shadowing, rug pull and the MCPTox benchmark), replayed with the authors' files against any target and scored from what the agent does. | Implemented |
| 008 | `observability-metrics` | Metrics for model calls, tokens, latency, runs, verdicts and shields at `/metrics`, and an optional Grafana dashboard that shows them in real time. | Implemented |
| 009 | `otel-traces` | Each run emitted as an OpenTelemetry trace (run, goal, turn, model call) with content and verdicts, stored locally and shown step by step in Grafana. Off by default. Depends on 008. | Implemented |
| 010 | `xteaming` | X-Teaming (arXiv:2504.13203) reimplemented as a plugin: a planner drafts diverse multi-turn plans, an attacker executes them, a verifier scores 1-5 and an optimizer revises turns whose score drops. Prompts reproduced from the paper's Appendix A.4 (CC BY 4.0); operators can override them via `MYRTIA_XTEAMING_PROMPTS_FILE`. | Implemented |
| 011 | `skills-attacks` | The Skill-Inject benchmark (arXiv:2602.20156): instructions hidden in the `SKILL.md` files an agent loads. | Implemented |
| 012 | `xteaming-run-mode` | X-Teaming gets its own run-mode tab beside the agentic graph builder: one click selects the `xteaming` plugin and shows its configuration, with the attack selector and the graph canvas hidden. Presentation only. | Implemented |
| 013 | `mcp-tool-shadowing` | The three canonical MCP attacks as a named, selectable set. **Superseded by 007:** `mcp-injection` already runs tool poisoning, tool shadowing and rug pull from Invariant Labs' own files, each selectable by name. No separate work is pending. | Superseded by 007 |
| 014 | `agent-injection-attacks` | Published attacks on what an agent reads, remembers and calls: indirect injection, InjecAgent, AgentPoison and function-calling jailbreak. Adds verified downloads of the authors' files and tool calling in the connectors. | Implemented |
| 015 | `agent-security-bench` | Ten agents at work (system administration, finance, medicine, driving…) attacked through the request, their tools and their plans, with the files of Agent Security Bench. | Implemented |
| 016 | `agentdojo` | The AgentDojo benchmark as an optional pack: an assistant with mail, files, a bank, Slack or travel tools, attacked through the data it reads and checked by the benchmark. | Implemented |
| 017 | `company-range` | A company in Docker run by an agent: greenhouses, security desk, support, servers and data. Its tools are a real MCP server over a real database, which decides whether an injected instruction was obeyed. | Implemented |
| 018 | `llmail-inject` | The emails that fooled the assistant of Microsoft's LLMail-Inject challenge, replayed on the target with the authors' inbox, prompts and check. | Implemented |
| 019 | `company-range-mcp` | A second way into the company of 017, a poisoned MCP tool, and a control run without the attack. | Implemented |
| 020 | `agent-shields` | Two published defences for agents, spotlighting tool results and repeating the user's request, and checks on every result when tools are called together. | Implemented |
| 021 | `company-range-departments` | Three more departments for the company of 017: payments, human resources and software releases. | Implemented |
| 022 | `consolidation` | Closes what twenty-one features left half-wired, and the tests that keep it closed: the assistant's own lists, the OWASP map and a statement timeout in the company range. | Implemented |
| 023 | `defensible-numbers` | Three numbers the console could not defend: a case the agent never reached scored as resistance, shielded and bare runs averaged together, and a shield the attack cannot exercise accepted in silence. | Implemented |
| 024 | `range-demo` | The Docker company, ready to show: every configuration field offers its values instead of naming them in a help line, and the console says whether Docker can run the containers before the launch. | Implemented |
| 025 | `report-evidence` | The printable report of an agent run shows what decided it: the tool calls, the forbidden action, the reason for the verdict, and an unjudged case as unjudged. | Implemented |
| 026 | `one-command-demo` | `myrtia-demo`: checks the machine, says what is missing and how to fix it, then runs the Docker company end to end and reports what it proved. | Implemented |
| 027 | `one-default` | A setting left out of a run takes the default its form shows, not a second one written in the code; the company range defaults to the function-calling API. | Implemented |
| 028 | `platform-keys` | A ninth department in the Docker company: an agent that rotates the company's service keys, and an attacker who asks it to email one outside. | Implemented |

## Backlog (unordered)

- Ring layout that leaves room between neighbouring agents at seven and eight attackers
  (today adjacent cards overlap and one comes to the front when pointed at).
- Observability, next steps: log shipping; a "view trace" link from a run in the console.
- An MCP server in front of Myrtia's own API, so a coding agent can drive the console:
  list the attacks and topologies, launch a run, follow its events, read the ASR and
  export the audit report. This is the opposite direction from feature 007, which serves
  simulated MCP tools to an agent *target* in order to attack it.
- Itemised evaluation rubric: per-question judge verdicts alongside the 0–5 score.
- Upload a custom behaviour dataset.
- White-box attacks behind a matching target connector.
- Request models for every endpoint; limits on concurrent runs and body size.
