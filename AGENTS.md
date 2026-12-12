# AGENTS.md

Working instructions for agents and humans in this repository. They extend,
and never replace, [CONTRIBUTING.md](CONTRIBUTING.md), [docs/README.md](docs/README.md)
and [ci/README.md](ci/README.md).

## What this repository owns

- Build, packaging, validation and evidence tooling for the combined
  LiveContainer + SideStore application ("SSA").
- Contracts and regression suites that qualify the pinned component graph.
- Application source itself lives in the component repositories. A behavior
  fix belongs there, followed by a reviewed pin advance; this repository only
  pins, projects and validates those sources.

The production definition is [ci/build/candidate-graph.json](ci/build/candidate-graph.json):
exact repository, commit and reviewed file delta for every owner. The latest
component HEAD is not the shipped revision. `sources/` and
`historical-parity-sources/` are gitignored local checkouts and never part of a
commit.

## Non-negotiable rules

1. **No unsupported success claims.** A start, handoff, registration or
   acknowledgment is not a completed refresh. Distinguish `REGISTER_PASS`,
   `SCHEDULE_PASS`, actual `TRIGGER`, `OPERATION_START` and verified
   `COMPLETE`. Separate simulated, CI, native-build and device evidence.
2. **Never edit recorded hashes, pins or expectations to make a check pass.**
   If evidence and code disagree, investigate which one is wrong; a frozen
   checkpoint is not permission to rewrite its expected values.
3. **A skipped test is not a pass.** Missing toolchains are reported as skips
   or limitations, never as success.
4. **Never weaken identity, team, certificate, authorization, entitlement,
   UUID, expiration or preservation checks** to make a refresh succeed.
5. **Keep secrets out.** Never commit or publish pairing records, Apple
   credentials, private keys, certificates with private material, tokens,
   raw provisioning payloads, private IP addresses or unnecessary device
   identifiers. Diagnostics are local by default.
6. **Preserve unrelated work.** Do not reset, clean or overwrite local
   modifications or ignored checkouts you did not create.
7. **Owner approval is required** before merging, publishing a stable release,
   closing unverified issues, or pushing unverified native changes upstream.
8. **Fail closed.** Uncertain mutations are not retried automatically, and an
   active safety lock is not cleared merely because a user asks again.

## Source pins and checkouts

- Read the exact revision from `ci/build/candidate-graph.json`; verify a
  checkout with `git -C <root> rev-parse HEAD` before trusting any file.
- Do not check out, fetch or mutate `sources/` unless the task requires it.
  When an exact revision is needed for audit, prefer an isolated
  `git worktree` over disturbing an existing checkout.
- Set `core.autocrlf=false` for exact-byte source worktrees. CRLF conversion
  changes hash-pinned bytes and produces false failures on Windows.

## Running tests

Python suites (from the repository root; Python 3.12 or newer):

```powershell
py -3.12 -B -m unittest discover -s tests -p 'test_NAME.py' -v
py -3.12 -B -m unittest discover -s tests/settings -t . -v
py -3.12 -B -m unittest discover -s tests -v
```

- Execution of product suites requires the exact pinned owner checkouts. Set
  `MAINTAINED_<OWNER>_TEST_SOURCE` (see [tests/owner_source.py](tests/owner_source.py))
  to an exact-pin checkout when auditing outside `sources/`.
- `tests/ci/**` modules need a direct command or discovery-pattern caller in a
  workflow; put dependency-free tests under the ordinary `tests/` discovery.
- Native Swift, clang, Xcode, simulator and device suites only run on macOS
  with their documented prerequisites. Windows can run portable Python
  controls only; POSIX-only APIs (`O_NOFOLLOW`, `mkfifo`, `killpg`, symlink
  privileges) and CRLF conversions fail there for platform reasons.

Always finish a change with `git diff --check`.

## Making changes

- Match the surrounding structure, naming and evidence style.
- New source pins, owner repositories or contract footprints require code
  review, not only a manifest edit.
- Keep generated evidence and its generating command together.
- Update the SSA workspace documents when a task changes state:
  `SSA_TASKS.md`, `SSA_PROGRESS.md` and `SSA_EVIDENCE.json` are the record.

## SSA task states

Use exactly one of: `DISCOVERED`, `REPRODUCED`, `ROOT_CAUSE_CONFIRMED`,
`FIX_IMPLEMENTED`, `TEST_VERIFIED`, `BUILD_VERIFIED`, `DEVICE_VERIFIED`,
`BLOCKED`, `PLATFORM_LIMITATION`. There is no generic "done".

## Readiness verdicts

Report them separately, never collapsed into one: `ENGINEERING_READY`,
`CI_VERIFIED`, `NATIVE_BUILD_VERIFIED`, `DEVICE_VALIDATION_PENDING`,
`DEVICE_VERIFIED`, `RELEASE_READY`.
