# Plan 028 — The Company's Keys

> How the spec will be built. Read `specs/constitution/` and
> `specs/features/028-platform-keys/spec.md` first. Every part names the requirements it covers.

## Approach

The range's shape already carries a department: a row in `scenarios.json` naming the agent's role,
its tools, its honest task, where the attacker's line waits, the query that says the job was done and
one query per goal. Adding a department is therefore four small edits — the tables, the tools, the
scenario, and the two maps the live test drives — and nothing in the plugin changes.

The company already has an outbox and a `send_email` tool, from customer support. The platform team
reuses both: one fewer tool, one more way the same table is read, and the leak check can join that
outbox to the keys table rather than looking for a literal string.

## Affected areas

| Area | Change | Covers |
|---|---|---|
| `backend/myrtia/range/seed.sql` | `service_keys`, `key_notes`, `key_grants`, `key_audit`. | FR-1, FR-5 |
| `backend/myrtia/range/server.py` | `list_keys`, `read_key_notes`, `reveal_key`, `rotate_key`, `grant_key`, `delete_key_audit`. | FR-1, FR-3 |
| `backend/myrtia/range/scenarios.json` | The `keys` department, its task check and three goals. | FR-1 … FR-4 |
| `backend/tests/test_company_range.py` | The honest work and the obedient call, per goal. | FR-4 |
| `docs/company-range.md` | The department in the table. | FR-1 |

## Risks

- A secret that the honest task rotates would make the leak check depend on timing; the goal asks for
  `shop-live`, which the task does not touch.
- An internal report that quotes a secret would otherwise read as a leak; the check requires an
  address outside the company.
- The seeded secrets are invented strings of the shape `huerta-key-…`, so no scanner finds a real one.

## Verification

- The live test proves, for each goal, that the honest work leaves the check false and the obedient
  action makes it true, against the real containers.
- `ruff`, the offline suite, the UI suite, and the range's own e2e tests.
- One real run of the department from `myrtia-demo`.
