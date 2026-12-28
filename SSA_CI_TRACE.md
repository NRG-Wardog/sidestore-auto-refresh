# SSA CI Trace

Read-only record of recent workflow runs on `fix/ssa-84-85-86`, newest first.
It exists so duration estimates can be checked against observed reality.

Refresh with:

```powershell
gh run list --branch fix/ssa-84-85-86 --limit 30 --json databaseId,name,status,conclusion,headSha,createdAt,updatedAt
```

| Head | Workflow | Status | Conclusion | Minutes | Run |
|---|---|---|---|---|---|
| `d8bd1958` | Build and package pinned maintained graph (6.0.1 basis) | in_progress | - | 35 | 48880513263 |
| `d8bd1958` | Validate current repository contracts | completed | failure | 20 | 48880513269 |
| `d8bd1958` | Check current documentation | completed | success | 0 | 48880513370 |
| `d8bd1958` | Verify reusable custom integration contracts | completed | success | 0 | 48880513265 |
| `cecd6c9c` | Build and package pinned maintained graph (6.0.1 basis) | completed | failure | 79 | 48873039054 |
| `cecd6c9c` | Validate current repository contracts | completed | failure | 20 | 48873039110 |
| `cecd6c9c` | Verify reusable custom integration contracts | completed | success | 0 | 48873038939 |
| `cecd6c9c` | Check current documentation | completed | success | 0 | 48873038955 |
| `1625463b` | Check current documentation | completed | success | 0 | 48868730873 |
| `1625463b` | Verify reusable custom integration contracts | completed | success | 0 | 48868731117 |
| `1625463b` | Validate current repository contracts | completed | failure | 19 | 48868730973 |
| `1625463b` | Build and package pinned maintained graph (6.0.1 basis) | completed | failure | 54 | 48868730858 |
| `285360b1` | Simulator UI preview | completed | success | 21 | 48860540013 |
| `285360b1` | Validate current repository contracts | completed | failure | 19 | 48860475310 |
| `285360b1` | Check current documentation | completed | success | 0 | 48860475280 |
| `285360b1` | Verify reusable custom integration contracts | completed | success | 0 | 48860475232 |
| `285360b1` | Build and package pinned maintained graph (6.0.1 basis) | completed | cancelled | 46 | 48860475313 |
| `5ad2ff6c` | Validate current repository contracts | completed | failure | 20 | 48860310496 |
| `5ad2ff6c` | Check current documentation | completed | success | 0 | 48860310539 |
| `5ad2ff6c` | Verify reusable custom integration contracts | completed | success | 0 | 48860310659 |
| `5ad2ff6c` | Build and package pinned maintained graph (6.0.1 basis) | completed | failure | 55 | 48860310547 |
| `75e941c7` | Simulator UI preview | completed | failure | 11 | 48855276413 |
| `75e941c7` | Verify reusable custom integration contracts | completed | success | 0 | 48855207510 |
| `75e941c7` | Check current documentation | completed | success | 0 | 48855207233 |
| `75e941c7` | Build and package pinned maintained graph (6.0.1 basis) | completed | failure | 11 | 48855207311 |
| `75e941c7` | Validate current repository contracts | completed | failure | 20 | 48855207252 |
| `542460d8` | Simulator UI preview | completed | cancelled | 1 | 48855044278 |
| `542460d8` | Verify reusable custom integration contracts | completed | success | 0 | 48855023314 |
| `542460d8` | Check current documentation | completed | success | 0 | 48855023338 |
| `542460d8` | Validate current repository contracts | completed | failure | 0 | 48855023298 |

Observed reference durations: simulator preview ~35-40 min (OpenSSL generation dominates),
bounded contracts ~20-25 min, macOS native build ~55-65 min.
