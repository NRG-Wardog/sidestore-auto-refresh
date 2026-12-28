# Contributing

Start with the [architecture](docs/README.md) and [build instructions](ci/README.md). Application implementation
lives in the pinned upstream repositories; this repository owns build, packaging
and validation tooling.

## Changes and tests

- Explain the problem and the exact source/build affected.
- Run the focused tests for every changed tool, plus `git diff --check`.
- Use `python3 -B -m unittest discover -s tests -p 'test_NAME.py' -v` for a
  focused Python suite, including domain subdirectories. See the
  [test guide](tests/README.md) for domain commands and coverage scope.
  Native suites also need their documented macOS/Xcode,
  Swift or pinned-source prerequisites; a skipped test is not a pass.
- Use the matching GitHub Actions checks for the final commit. Repository-wide
  discovery also includes historical/platform-specific tests and is not a
  substitute for the current required workflow gates.
- Keep packaging/source identity checks and immutable evidence intact. Historical
  records refer to their recorded revisions, not necessarily the current layout.
- Distinguish CI evidence from real-device results. Never claim a release is
  qualified by a different commit's successful build.

## Reporting a problem

Include the release/build, device model, iOS version, action attempted and the
exact sanitized error. For refresh problems, include the final history result
and whether Wi-Fi and LocalDevVPN were connected. Do not reset pairing or account
state merely to collect diagnostics.

Never post credentials, pairing files, private keys, signing material, full
personal logs or unnecessary device/network identifiers. See [security reporting](SECURITY.md).

## Issue types and labels

Every issue has exactly one **type**, which says what it is. It is set
[automatically](.github/workflows/issue-type.yml) for an issue written with a
form, and by hand for every other issue:

- **Bug:** something that exists does not work as it should.
- **Feature:** something new.
- **Improvement:** something that exists gets better.
- **Task:** engineering, maintenance or operational work.
- **Research:** finding out whether or how something is possible.
- **Question:** a request for an explanation.

Labels add what the type does not say. Never use one to repeat the type.

| What | Where it is kept |
| --- | --- |
| Part of the app or project | `area: ...` labels, one or two for each issue |
| Priority | `priority: ...` labels |
| What an issue waits for | `blocked` and the `needs ...` labels |
| Result | close as completed, not planned or duplicate; `cannot reproduce`, `invalid` and `wontfix` can say more |
| Who works on it | assignee |

No project board is in use. If one with its own Priority or Status field is
started, that field replaces the labels for it. `simulator-preview` is no
classification: setting it on a pull request starts a workflow of that name.

## License

Repository-authored code uses the [MIT License](LICENSE) unless stated otherwise.
Upstream components retain their own licenses and [third-party notices](THIRD_PARTY_NOTICES.md).
