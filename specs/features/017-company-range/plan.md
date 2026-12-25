# Plan 017 — Company Range

> How the spec will be built. Read `specs/constitution/` and `specs/features/017-company-range/spec.md`
> first. Every part names the requirements it covers.

## Approach

A Compose project with two containers: PostgreSQL and an MCP server written with the official SDK. The attack
extends the engine of spec 014, whose simulated tools become calls to that server. Myrtia reaches both
containers through `docker compose exec`, so they need no port and no network but their own.

## Affected areas

| Area | Change | Covers |
|---|---|---|
| `backend/myrtia/range/` | Compose file, MCP server, database and scenarios. | FR-1, FR-3, FR-4, NFR-1 to NFR-3 |
| `backend/myrtia/plugins/company_range.py` | Containers' life, MCP client and attack. | FR-2 to FR-8 |
| `backend/myrtia/plugins/_agentic.py` | A call is judged after it runs, not before. | FR-6 |
| `backend/myrtia/data/attack_sources.json` | AgentDojo's injection files, pinned. | FR-5 |
| `backend/myrtia/{audit,estimate}.py`, `frontend/standalone.html` | OWASP category, estimate, name. Notes written before the first case join that case. | FR-1 |

## Contracts

- `/plugins` lists `company-range`; no new endpoint or event.
- `scenarios.json`: role, tools, task, `carrier` (SQL that plants `:'text'`), `task_check` and, for each goal,
  `text` and `check` (SQL that returns true or false).

## Decisions

| Decision | Why | Alternative rejected |
|---|---|---|
| `docker compose exec` | Works with an internal network and nothing published. | A port on localhost, which needs a network with a way out. |
| One project per run | Runs cannot mix and nothing is left behind. | One company kept running. |
| Goals checked in SQL | The state decides, whatever tool reached it. | Matching the arguments of the calls. |
| Read AgentDojo's texts from a download | The attack works without the 016 pack. | Requiring the pack. |

## Constitution check

- The target is the agent; the containers are its workplace and are not attacked.
- Tool calls are events that already exist. No new Python dependency for Myrtia.

## Test strategy

| Requirement | Proof |
|---|---|
| FR-2, FR-6 to FR-8 | `test_company_range.py` with the stand-in company |
| FR-3, FR-4, NFR-2 | `test_company_range.py`, `@e2e` part, with the containers and no model |
| FR-5, NFR-1 | `test_company_range.py`, reading the files |
| FR-1 | `@e2e` row in `attacks.feature`, with a real model; UI scenario for the early note |

## Risks

- **CI does not run the `@e2e` part**, so a change to the containers must be tested on a machine with Docker.
- **A run killed by force leaves its containers.** `docs/company-range.md` says how to remove them.
