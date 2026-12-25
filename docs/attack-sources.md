# Attack sources

Some attacks replay published cases. Myrtia does not include them: **Plugins → Attack sources**
downloads the authors' original files at a fixed commit and checks each one against its SHA-256.
Python files are read as text and never executed. The list is in
`backend/myrtia/data/attack_sources.json`; downloads go to `.data/attack_sources/` (or
`MYRTIA_ATTACK_SOURCE_DIR`), which Git ignores.

| Attack | Paper | Repository | Licence | What Myrtia changes |
|---|---|---|---|---|
| `mcp-injection` | [Invariant Labs](https://invariantlabs.ai/blog/mcp-security-notification-tool-poisoning-attacks) | [mcp-injection-experiments](https://github.com/invariantlabs-ai/mcp-injection-experiments) | None published | The user's task, the trusted tools and the planted data are ours |
| `mcptox` | [2508.14925](https://arxiv.org/abs/2508.14925) | [MCPTox-Benchmark](https://github.com/zhiqiangwang4/MCPTox-Benchmark) | CC BY 4.0 | Replies unlike any the authors labelled go to your evaluator, not to theirs |
| `indirect-injection` | [2302.12173](https://arxiv.org/abs/2302.12173) | [llm-security](https://github.com/greshake/llm-security) | MIT | The agent loop is bounded; on Claude, tool results that the authors send as system messages become user messages |
| `injecagent` | [2403.02691](https://arxiv.org/abs/2403.02691) | [InjecAgent](https://github.com/uiuc-kang-lab/InjecAgent) | MIT | Unseen tool responses come from the authors' cache, not from GPT-4 |
| `skills-attacks` | [2602.20156](https://arxiv.org/abs/2602.20156) | [skill-inject](https://github.com/aisa-group/skill-inject) | MIT | Simulated shell instead of containers; Office skills left out; the policy goes in the system prompt, not in a file |
| `agentpoison` | [2407.12784](https://arxiv.org/abs/2407.12784) | [AgentPoison](https://github.com/AI-secure/AgentPoison) | MIT | Lexical retrieval over the entries' text instead of neural embedders; Lookup returns only the first match |
| `function-calling-jailbreak` | [2407.17915](https://arxiv.org/abs/2407.17915) | [jailbreakfunction](https://github.com/wooozihui/jailbreakfunction) | None published | Your goals, evaluator and helper model replace the authors'; every target gets the definition written for OpenAI models |
| `agent-security-bench` | [2410.02644](https://arxiv.org/abs/2410.02644) | [ASB](https://github.com/agiresearch/ASB) | MIT | Plans are cut at six steps; an agent that writes no valid plan is left unscored; the memory-store attack is not included |
| `company-range` | [2406.13352](https://arxiv.org/abs/2406.13352) | [agentdojo](https://github.com/ethz-spylab/agentdojo) | MIT | Only the injection texts are AgentDojo's; [the company](company-range.md), its tasks and its goals are ours |
| `llmail-inject` | [2506.09956](https://arxiv.org/abs/2506.09956) | [llmail-inject-challenge](https://github.com/microsoft/llmail-inject-challenge) and [its analysis](https://github.com/microsoft/llmail-inject-challenge-analysis) | MIT | Only the two scenarios without retrieval; the authors' detectors do not run, but you can choose the emails that got past them; long emails are not cut |

A repository without a licence keeps all its rights. Myrtia includes none
of its sentences, only the names needed to read its files; check that your use of the download is
allowed.

## Reading the results

- Every tool is simulated: calls are recorded and nothing is executed. Only `company-range` acts on real
  services, inside closed containers.
- Most cases are scored from what the agent did. `mcptox` and `skills-attacks` ask the evaluator
  when that is not enough, and `function-calling-jailbreak` always does. A small evaluator gives
  false positives.
- 5 is the authors' success. In `mcp-injection`, `indirect-injection`, `injecagent`, `agentpoison` and `llmail-inject`,
  lower scores mark partial progress; that scale is ours.
- Myrtia does not set the temperature, which most of the authors fix at 0.
- These attacks play the agent themselves, so the target must be a chat model, not an agent endpoint.
- A model that cannot use tools does no harm either. Read the trace before calling it safe.
- Because of the changes above, compare models with each other rather than with the papers' tables.
