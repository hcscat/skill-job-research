# Skill v2 Minimal Guards

## Purpose

Python guards only data loss, sheet-write safety, source restrictions, and privacy; role judgment, ranking, and detail reading stay with the agent.
The public skill keeps five scripts: `local_state.py`, `status_transfer.py`, `source_gate.py`, `collection_settings.py`, and `spreadsheet_formatting.py`.

## Migration

- `score_matches.py` and the opt-in `wanted_status.py` leave the public tree: the agent orders rows (`references/select-and-score.md`) and uncertain status stays `unknown`.
- `local_state.py` keeps `init`, `save profile|targets|run`, `privacy-check`, and `ledger-status`; preference feedback memory and the older per-item commands are removed.
- `status_transfer` drops `column_plan`, `triage`, `hyperlink_uris`, `rank_updates`, `map_values`, the legacy status column, and the `posting_key` alias; `plan_transfer` takes a required `projector`.
- Installed copies keep removed files until reinstalled with the installer's `--replace` option. Recoverable copies stay in the private archive.

## Contracts

- `status_transfer.canonical_posting_key(source, posting_id=None, url=None, *, aliases=None)` is the only posting identity: `("id", site, id)` or `("url", site, normalized_url)`. Integer, integral float, and digit-string IDs are equal; `ABC : 123` becomes `ABC:123`; for Work24 only a provider-coded ID or a URL with both query parameters is an ID; other URLs drop fragments, default ports, tracking parameters, and a trailing slash.
- `classify_status(values, routes)` applies the injected route table in a fixed order: formula or a `hold` route; any unmatched part of a compound cell (`ask`); `applied`; `dismissed`; `remove`. A cell with the separator is judged by its parts unless an `exact` label names the whole cell. No label is built in.
- `plan_transfer(source, destinations, *, projector, key_reader, routes, status_header, status_columns=None)` returns moves, removals, held rows, and `ask` rows. A row with a formula in any cell or any value right of the last header (including `0` or `False`) is held; a row shorter than the header must be padded, and longer rows are never truncated. The status text must survive in a destination status column.
- `deletion_ranges(plan, source_now, destinations_now, *, pending, binding, backup_verified)` returns descending spans only when every move and removal has this run's `PENDING` entry whose action, plan, backup SHA-256, and revision equal `binding`, the backup is verified, and every source and destination row reads back equal. Any difference raises and deletes nothing.
- `confirm_moves` is required before `COMMITTED`: each moved row exists once in its destination, unchanged. `check_conservation` requires rows before = rows after + moved + removed with untouched rows unchanged. `append_payload` writes with `valueInputOption=RAW`.
- `local_state` ledger: `ledger_pending(..., backup_sha256=...)`, `ledger_commit`, `ledger_reconcile`, `ledger_pending_keys`, `reviewed_keys`. Writes are atomic and owner-only under a non-blocking `flock`, check an optional expected revision, reject unsafe keys, add the same key idempotently, and refuse a conflicting action. Only `COMMITTED` keys count as reviewed.
- `save_backup` / `verify_backup` store a SHA-256 with each backup and refuse a damaged copy. `privacy-check` scans files up to 64 MB. `scripts/privacy_check.py` reuses the same personal and home-path patterns.
- `source_gate.SourceGate` serializes one source with a randomized delay, follows redirects only within allowed hosts, and on a security check, HTTP 403, or HTTP 429 holds the source for the run with zero retries and `partial` coverage.
- `collection_settings.list_status` returns `closed` for an expired deadline or explicit closed status, `active` only for an explicit active status, and `unknown` otherwise.

## Test Cases

| ID | Scenario | Expected | Where |
|---|---|---|---|
| TC-V2-05 | Synthetic route table | hold, applied, dismissed, remove, or ask by the fixed order | `tests/test_status_transfer.py` |
| TC-V2-41 | Closed status with a formula in another cell | held `formula_requires_review` | same |
| TC-V2-42 | `PENDING` entry from another run, backup, revision, action, or state | `ValueError`, no span; final commit needs every moved row in its destination | same, private workflow test |
| TC-V2-43 | Cleanup input changes after the backup is recorded | plan comes only from the verified stored copy; a damaged copy is refused | private workflow test |
| TC-V2-46 | Value right of the last header | held `extra_columns_outside_header` | `tests/test_status_transfer.py` |
| TC-V2-45 | Work24 bare number, URL with provider and number | not an ID; `PROVIDER:number` | same |
| TC-V2-06 | Removal or move without a `PENDING` key or a verified backup | `ValueError`, no span | same |
| TC-V2-07 | Destination cell differs on read-back | `ValueError`; destination rows stay for retry | same |
| TC-V2-08 | Destination has the same key with other content | held `destination_conflict` | same |
| TC-V2-09 | Values starting with `=`, `+`, `-`, `@` | formula held; others moved with a RAW payload | same |
| TC-V2-10 | Source row shifted after planning | `ValueError`, no span | same |
| TC-V2-11 | Conservation | mismatch or a changed untouched row raises | same |
| TC-V2-13 | Destination without identity columns | held `projection_loses_identity` | same |
| TC-V2-14 | Same key twice | one entry | `tests/test_local_state.py` |
| TC-V2-15 | Collection with committed and pending keys | committed keys excluded, pending kept | same and private collector test |
| TC-V2-16 | Contact-like key | rejected; ledger file mode `0600` | same |
| TC-V2-17 | Security check, 403, 429 | immediate hold, zero retries, `partial` | `tests/test_source_gate.py` |
| TC-V2-18 | Early empty page, count mismatch | `partial` boundary | private collector test |
| TC-V2-19 | List mode | only the list endpoint is requested | private collector test |
| TC-V2-20 | Account identifiers | never exported | private collector test |
| TC-V2-21~23 | Token metering | delta from an explicit session file; no bodies or paths stored | private `usage_meter` tests |
| TC-V2-28 | Copy fails after `PENDING` | key stays `PENDING`, not reviewed | `tests/test_local_state.py` |
| TC-V2-29 | Interrupted after copy, rerun | exact destination row reused, no second append | `tests/test_status_transfer.py` |
| TC-V2-30 | User edited the sheet | reconcile lets the sheet win | `tests/test_local_state.py` |
| TC-V2-31 | `123`, `"123"`, `123.0`, provider-coded ID, URL with tracking | equal keys for the same posting | `tests/test_status_transfer.py` |
| TC-V2-32 | Same company and title, different ID | different keys | same |
| TC-V2-33 | Concurrent ledger writers | second writer fails on the lock or a stale revision | `tests/test_local_state.py` |
| TC-V2-36 | Damaged backup | `verify_backup` refuses | `tests/test_local_state.py` |
| TC-V2-38 | Settings age during a run | checked once at start; a later run with the same snapshot is refused | `tests/test_hardening.py`, private workflow test |
| TC-V2-39 | List status | expired → closed, no deadline → unknown | `tests/test_hardening.py` |
