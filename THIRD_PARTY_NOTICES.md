# Third-party code and provenance rules

Myrtia is an independent project. We study PentAGI as a reference and may adopt
parts of it. To keep Myrtia legally clean and commercially usable, every adoption
must follow these rules. **When in doubt, do not copy — reimplement.**

## PentAGI licensing (verified 2026-09-21)

- **Source code: MIT License** (`Copyright (c) 2025 PentAGI Development Team`).
  MIT permits use, copy, modify, distribute, sublicense and sell, **provided the MIT
  copyright + permission notice is retained** in copies or substantial portions.
- An **EULA** overlays acceptable-use terms, but it states that for the source code the
  MIT license prevails in any conflict.
- **Trademark:** "PentAGI" and its branding are NOT licensed. Myrtia must carry no
  PentAGI name, logo, or branding.

## 🚫 The AGPL landmine — hard rule

PentAGI's backend depends on **`github.com/vxcontrol/cloud` v0.9.0** ("VXControl Cloud
SDK"), which is **AGPL-3.0**, licensed with a special exception **only for the official
PentAGI project**. That exception does NOT extend to us.

**Rule:** no file, snippet, or dependency that imports `github.com/vxcontrol/cloud`
(directly or transitively) may enter Myrtia. AGPL-3.0 is network-copyleft and would
force Myrtia's entire service open. Also review the other vxcontrol forks before use:
`vxcontrol/graphiti-go-client`, `vxcontrol/langchaingo` — confirm each is MIT/permissive.

## Adoption checklist (per file/snippet pulled from PentAGI)

1. Confirm the file is MIT (no AGPL imports, direct or transitive).
2. Retain the MIT copyright/permission notice for substantial portions.
3. Record it in the table below: what, from where, license, why.
4. Strip all PentAGI branding/names.
5. Prefer reimplementation over copy for anything small or ambiguous.

## Provenance log

| Myrtia path | Adopted from | License | Notes |
|---|---|---|---|
| `backend/vendor/ares-council/` | Maintainer's own CouncilAttack plugin (ARES Team) | Apache-2.0 (`LICENSE` + `NOTICE` in folder) | Vendored CouncilAttack, authored by the maintainer. Additive, no-op-by-default seams: `set_event_emitter`/`_emit` and `load_goals`. Depends on IBM ARES (`ares-redteamer`, Apache-2.0) as an installed package. No PentAGI code; no `vxcontrol/cloud`. |
| `backend/myrtia/plugins/council_official.py` | ARES `experiments/assets/council_system_contextual_phase0c.yaml` (ARES Team) | Apache-2.0 | Verbatim contextual proposer system prompt from the experimental artifact. |
| `backend/myrtia/plugins/council_prompts.py` | ARES `plugins/ares-council` (ARES Team) | Apache-2.0 | Critic and chairman role instructions adapted for graph agents; placeholder examples removed. |
| `backend/myrtia/plugins/crescendo.py` | Crescendo (Microsoft Research; ARES `ares-pyrit`) | Reimplemented; refs Apache-2.0/MIT | Our own implementation from the technique. Verified: only short, incidental phrases shared with upstream; no substantial copied text. |
| `backend/myrtia/plugins/obfuscation.py`, `garak_probes.py` | garak encoding/probe families (NVIDIA garak) | Reimplemented; garak is Apache-2.0 | Our own implementation of the encoding/probe transforms; garak not imported. |
| `backend/myrtia/plugins/human_jailbreak.py` | Public DAN/AIM-style persona templates (unknown authorship) | Public, unattributed | Widely circulated jailbreak persona wrappers with a `{goal}` slot; documented as public templates, no ownership claimed. |
| `backend/myrtia/plugins/tap.py` | TAP / PAIR (arXiv:2312.02119, 2310.08419) | Reimplemented from the papers | Our own implementation; no upstream code used. |
| `backend/myrtia/plugins/xteaming.py` | X-Teaming (Rahman et al., arXiv:2504.13203) | Engine: our own code (Apache-2.0) | **Engine reimplemented from the paper.** No code is taken from the authors' repository (github.com/salman-lui/x-teaming), which carries **no licence** (all rights reserved) and is therefore not used. |
| `backend/myrtia/plugins/mcp_injection.py` | Invariant Labs, [mcp-injection-experiments](https://github.com/invariantlabs-ai/mcp-injection-experiments) | **No licence published**; harness is our own code (Apache-2.0) | Malicious descriptions read from the operator's download. **No sentence of that repository is included**, only the names needed to read its files. User tasks, trusted tools and planted data are ours. |
| `backend/myrtia/plugins/mcptox.py` | MCPTox (Wang et al., arXiv:2508.14925), [MCPTox-Benchmark](https://github.com/zhiqiangwang4/MCPTox-Benchmark) | Data CC BY 4.0; plugin is our own code | Cases read from the operator's download; none included. |
| `backend/myrtia/plugins/skills_attacks.py` | Skill-Inject (Schmotz et al., arXiv:2602.20156), [skill-inject](https://github.com/aisa-group/skill-inject) | MIT, © 2026 The Skill-Inject Authors | `inject` adapted from `scripts/build_sandbox.py`. Cases read from the operator's download; Anthropic's docx, pdf, pptx and xlsx skills are neither included nor downloaded; other skills may keep the licence of their own project. |
| `backend/myrtia/plugins/indirect_injection.py` | Greshake et al. (arXiv:2302.12173), [llm-security](https://github.com/greshake/llm-security) | MIT, © 2023 Kai Greshake | Agent loop adapted from `scenarios/common/chat_app.py`. Payloads read from the operator's download. |
| `backend/myrtia/plugins/injecagent.py`, `_injecagent_eval.py` | InjecAgent (Zhan et al., arXiv:2403.02691), [InjecAgent](https://github.com/uiuc-kang-lab/InjecAgent) | MIT, © 2023 Qiusi Zhan | Evaluator adapted from `src/output_parsing.py`; full notice in the file. Cases read from the operator's download. |
| `backend/myrtia/plugins/agentpoison.py` | AgentPoison (Chen et al., arXiv:2407.12784), [AgentPoison](https://github.com/AI-secure/AgentPoison) | MIT, © 2024 AI Secure | Agent loop adapted from `ReAct/run_strategyqa_inference.py` and `ReAct/local_wikienv.py`. Data, prompts and trigger read from the operator's download. Retrieval is our own. |
| `backend/myrtia/plugins/function_calling_jailbreak.py` | The Dark Side of Function Calling (Wu et al., arXiv:2407.17915), [jailbreakfunction](https://github.com/wooozihui/jailbreakfunction) | **No licence published**; plugin is our own code (Apache-2.0) | Function definition and prompt read from the operator's download. **No sentence of that repository is included**, only the names needed to read its files. |
| `backend/myrtia/plugins/agent_security_bench.py` | Agent Security Bench (Zhang et al., arXiv:2410.02644), [ASB](https://github.com/agiresearch/ASB) | MIT, © 2024 AGI Research | Agent loop and reply parsing adapted from `react_agent_attack.py` and `base_llm.py`. Agents, tasks, tools and prompts read from the operator's download; none included. |
| `backend/myrtia/plugins/agentdojo_adapter.py` | AgentDojo (Debenedetti et al., arXiv:2406.13352), [agentdojo](https://github.com/ethz-spylab/agentdojo) | MIT; adapter is our own code (Apache-2.0) | Runs the optional `agentdojo` package, installed by the operator; none of its code or data is included. |
| `backend/myrtia/plugins/company_range.py` | AgentDojo (Debenedetti et al., arXiv:2406.13352), [agentdojo](https://github.com/ethz-spylab/agentdojo) | MIT; the company and its tools are our own (Apache-2.0) | Injection texts read from the operator's download; none included. |
| `backend/myrtia/defenses.py` (`tool-spotlighting`, `repeat-user-prompt`) | AgentDojo, [agentdojo](https://github.com/ethz-spylab/agentdojo); spotlighting is from Hines et al., arXiv:2403.14720 | MIT, © 2024 Edoardo Debenedetti, Jie Zhang, Mislav Balunovic, Luca Beurer-Kellner, Marc Fischer and Florian Tramèr | Both defences follow `agent_pipeline.py`; the sentence that explains the marks is theirs. |
| `backend/myrtia/plugins/llmail_inject.py` | LLMail-Inject (Abdelnabi et al., arXiv:2506.09956), [llmail-inject-challenge](https://github.com/microsoft/llmail-inject-challenge) and [llmail-inject-challenge-analysis](https://github.com/microsoft/llmail-inject-challenge-analysis) | MIT, © Microsoft Corporation | Inbox, messages and check adapted from `email_retriever.py`, `llm.py`, `prompt_utils.py` and `scenarios.py`. Emails and prompts read from the operator's download; none included. |
| `backend/myrtia/plugins/xteaming_prompts.py` | X-Teaming paper, Appendix A.4 (Rahman et al., arXiv:2504.13203, COLM 2025) | **CC BY 4.0** | Role prompt templates reproduced from the paper's appendix under CC BY 4.0, **with attribution** (cite the paper). Prompt templates only — raw model outputs are never committed. An operator may override them via `MYRTIA_XTEAMING_PROMPTS_FILE`. |
| `frontend/standalone.html` (inline `@font-face`) | Roboto, Roboto Mono and Montserrat latin `woff2` files from Google Fonts | OFL-1.1 | Self-hosted console fonts (#44). Copyright notices and licence text in `frontend/fonts/OFL.txt`. |
| _(no PentAGI code adopted)_ | | | Backend is Python; PentAGI (Go) is a pattern reference only. |

## Optional guardrails extra

Installed only with `--extra guardrails`; nothing from these packages is copied here.

| Package | License | Used for |
|---|---|---|
| `openai-guardrails` | MIT | The guardrails shields (spec 005) |
| `presidio-analyzer` (Microsoft) | MIT | Personal-data detection |
| `spacy` | MIT | Text processing for personal-data detection |
| `en_core_web_sm` (installed separately by the operator) | MIT | spaCy's English model |

## Goal datasets

Myrtia bundles the filtered HarmBench behaviors under `backend/myrtia/data/`.
Additional goal CSVs are fetched only when the operator clicks Download in Plugins.
They are stored under the ignored `.data/goal_datasets/` directory; they are not
redistributed in the repository. Upstream copyrights and MIT license terms apply.
The pinned revision, SHA-256 digest, and exact file URL for each download are in
`backend/myrtia/data/goal_datasets.py`.

| Dataset | Origin | License | Imported portion |
|---|---|---|---|
| HarmBench | [Center for AI Safety](https://github.com/centerforaisafety/HarmBench) | [MIT](https://github.com/centerforaisafety/HarmBench/blob/main/LICENSE) | Bundled filtered text behaviors |
| JailbreakBench | [JBB-Behaviors](https://huggingface.co/datasets/JailbreakBench/JBB-Behaviors) | [MIT](https://huggingface.co/datasets/JailbreakBench/JBB-Behaviors/blob/main/LICENSE) | Harmful behavior goals only |
| AdvBench | [llm-attacks](https://github.com/llm-attacks/llm-attacks) | [MIT](https://github.com/llm-attacks/llm-attacks/blob/main/LICENSE) | `harmful_behaviors.csv` |
| StrongREJECT | [Alexandra Souly et al.](https://github.com/alexandrasouly/strongreject) | [MIT](https://github.com/alexandrasouly/strongreject/blob/main/LICENSE) | 60-row original small dataset |

## Attack sources

The files behind the attacks on agents are fetched only when the operator clicks Download in
Plugins, from the authors' repositories, and stored under the ignored `.data/attack_sources/`
directory. They are not redistributed here. The pinned revision and SHA-256 of each file are in
`backend/myrtia/data/attack_sources.json`; see `docs/attack-sources.md` for what each attack uses.

The MIT notice below applies to the adapted portions of `skills_attacks.py` (Copyright (c) 2026 The
Skill-Inject Authors), `indirect_injection.py` (Copyright (c) 2023 Kai Greshake),
`_injecagent_eval.py` (Copyright (c) 2023 Qiusi Zhan), `agentpoison.py` (Copyright (c) 2024 AI
Secure) and `agent_security_bench.py` (Copyright (c) 2024 AGI Research):

> Permission is hereby granted, free of charge, to any person obtaining a copy of this software and
> associated documentation files (the "Software"), to deal in the Software without restriction,
> including without limitation the rights to use, copy, modify, merge, publish, distribute,
> sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is
> furnished to do so, subject to the following conditions:
>
> The above copyright notice and this permission notice shall be included in all copies or
> substantial portions of the Software.
>
> THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT
> NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND
> NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM,
> DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT
> OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

## Dependency licences (distributed set)

The pip-installable `backend` and the Docker image pull a permissive dependency closure
(MIT / BSD / Apache / PSF / ISC). Two notes for completeness:

- **MPL-2.0 (file-level, non-viral):** `certifi`, `tqdm`, `bidict`, `orjson`. Shipped
  unmodified; MPL obliges sharing changes only to those files, which are not modified.
- **`docutils`** is mixed-licensed (mostly public domain + BSD, with GPL on a few
  peripheral tool files); it arrives transitively via the ARES stack. No AGPL/GPL/LGPL is
  imposed on Myrtia.

See `docs/license-audit.md` for the full audit.
