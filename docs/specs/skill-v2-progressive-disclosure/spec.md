# Skill v2 progressive disclosure

## Purpose

`SKILL.md` is a short router and each task reads one small reference, so an agent loads only the rules for its current task. Collection uses list APIs only, and the user's sheet tab names and status labels are injected from private settings.

## Contracts

- `SKILL.md` has `name` and `description` frontmatter and a route table whose `references/...` links all exist.
- Every Markdown file under `references/` is reachable from the route table or from `references/sources/index.md`.
- Every helper in `scripts/` is named by at least one reference, and every referenced `scripts/<name>.py` exists.
- `references/sources/index.md` names every `site_key` in `references/job-site-field-catalog.json`.
- The example settings use `collection.mode: list-api` and an empty `sheet_ledger` contract with `unmatched: ask`.
- The release manifest lists exactly the files under `skills/job-research-match/` (excluding caches), and the installer copies every routed reference.
- Local-only checks outside the public tree verify private routing and that no private setting value appears in public files.

## Test cases

| ID | Scenario | Setup and input | Expected result | Check |
|---|---|---|---|---|
| TC-V2-01 | Router and modules | Current skill tree | Links resolve; no orphan reference or script | `tests/test_skill_contract.py` |
| TC-V2-06 | Settings injection | Example settings and `sheet-ledger.md` | Ledger keys documented, example values empty, `PENDING` and `COMMITTED` states described | `tests/test_skill_contract.py` |
| TC-V2-26 | Release manifest | Manifest and skill tree | Sets are equal | `tests/test_release.py` |
| TC-V2-37 | Installer compatibility | Install from the manifest into a temporary agent home | Every routed reference and helper exists in the installed copy | `tests/test_release.py` |
| TC-V2-37b | Nested reference paths | `references/sources/index.md` | Not treated as an instruction file and kept by the release filter | `tests/test_instruction_files.py` |

## Unchanged on failure

These checks read files only. Guard scripts, collectors, and sheet behavior are unchanged in this stage.
