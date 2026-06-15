# Contributing to Freight-Room

To keep our development smooth and our history readable during the hackathon, please follow these guidelines.

## Development Workflow

- **Branching:** All development must take place on separate branches (e.g., `feature/ais-ingestion` or `fix/websocket-reconnect`).
- **Testing:** Changes and updates must be tested locally prior to being merged into `main`.
- **Pull Requests:** All changes should be merged via Pull Requests. Ensure your PR is linked to a task in `.docs/Day1_Tasks/`.

## Commit Message Prefixes

We use a specific prefix system to categorize changes at a glance.

| Prefix | Meaning |
|--------|---------|
| **BF** | Bug fix |
| **RF** | Refactoring |
| **ENH** | Enhancement/new feature |
| **BW** | Addresses backward-compatibility |
| **OPT** | Optimization (performance improvements) |
| **BK** | Breaks something and/or tests fail |
| **DOC** | For all kinds of documentation related commits |
| **TEST** | For adding or changing tests |
| **MNT** | For administrative/maintenance changes |
| **CI** | For continuous-integration changes |
| **STY** | Commits that do not affect the meaning (white-space, formatting, etc.) |
| **BLD** | Build tool, dependencies, project version changes |
| **OPS** | Infrastructure, deployment, backup, recovery changes |
| **CHORE** | Miscellaneous commits (e.g. modifying .gitignore) |
| **API** | An (incompatible) API change |
| **DEV** | Development tool or utility |
| **REV** | Revert an earlier commit |
| **MERGE**| Merging branches/histories |

> **Note:** Breaking changes should be indicated with an exclamation mark before the colon (e.g., `ENH!: some breaking enhancement`).

## Commit Message Rules

Commit messages should:
- Start with any of the relevant prefixes shown above followed by a colon and space, e.g., `ENH: Added websocket auth`.
- Capitalize the first letter after the ':'.
- **Use past-tense** (e.g., "Added", "Fixed", "Refactored").
- Be concise (8 - 12 words max for the subject line).

**Example:**
`ENH: Implemented the basic FastAPI skeleton with health check`

### Detailed Descriptions
For substantial changes (complex control flow, large multi-file updates), include a more descriptive message body after the subject line, separated by a blank line.

## Code Quality
- **Python:** Use `ruff check .` before committing.
- **Frontend:** Use `npm run lint` before committing.
- **Secrets:** Never commit real keys. Use the `.env.example` as a template.
