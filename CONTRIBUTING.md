# Contributing to Dotflow

## Getting Help

We use GitHub issues for tracking bugs and feature requests and have limited bandwidth to address them. If you need anything, I ask you to please follow our templates for opening issues or discussions.

- 🐛 [Bug Report](https://github.com/dotflow-io/dotflow/issues/new/choose)
- 📕 [Documentation](https://github.com/dotflow-io/dotflow/issues/new/choose)
- 🚀 [Feature Request](https://github.com/dotflow-io/dotflow/issues/new/choose)
- 💬 [General Question](https://github.com/dotflow-io/dotflow/issues/new/choose)

## Git Workflow

This project follows a **Git Flow** branching model. Work starts from the `develop` branch — never commit directly to `master` or `develop`.

```mermaid
---
config:
  gitGraph:
    mainBranchName: master
---
gitGraph
    commit id: "v0.14.0"
    branch develop
    checkout develop
    commit id: "start dev"
    branch feature/173
    checkout feature/173
    commit id: "feat: deployer"
    commit id: "style: format"
    checkout develop
    merge feature/173 id: "PR #183"
    branch bugfix/143
    checkout bugfix/143
    commit id: "fix: retry"
    checkout develop
    merge bugfix/143 id: "PR #159"
    branch docs/95
    checkout docs/95
    commit id: "docs: readme"
    checkout develop
    merge docs/95 id: "PR develop"
    checkout master
    merge develop id: "Release v0.15.0" tag: "v0.15.0"
```

### Branch Naming

Branches follow `<kind>/<code>[-slug]`, where `code` is the issue number:

| Kind | Example | Created from | Merged into |
|------|---------|--------------|-------------|
| `feature` | `feature/173` | `develop` | `develop` |
| `bugfix` | `bugfix/143` | `develop` | `develop` |
| `docs` | `docs/95` | `develop` | `develop` |
| `chore`, `refactor`, `test`, `ci`, `perf` | `refactor/201-storage` | `develop` | `develop` |
| `release` | `release/1.0.0` | `develop` | `master` and `develop` |
| `hotfix` | `hotfix/316` | `master` | `master` and `develop` |
| `support` | `support/0.15` | `master` | not merged |

### Creating a Branch

```bash
git checkout develop
git pull origin develop
git checkout -b feature/123
```

## Commit Style

Every commit follows [Conventional Commits 1.0.0](https://www.conventionalcommits.org/en/v1.0.0/):

```
type(scope)!: description
```

The scope is optional and `!` marks a breaking change. Git hooks (`action-platform install`) and CI enforce the format.

| Type       | Description                                  |
|------------|----------------------------------------------|
| `feat`     | New feature                                  |
| `fix`      | Bug fix                                      |
| `docs`     | Documentation changes                        |
| `style`    | Formatting only, no change in behavior       |
| `refactor` | Code change that neither fixes nor adds      |
| `perf`     | Performance improvement                      |
| `test`     | Automated tests                              |
| `build`    | Build system, packaging or dependencies      |
| `ci`       | Continuous integration and delivery          |
| `chore`    | Maintenance that fits no other type          |
| `revert`   | Revert of an earlier commit                  |

### Examples

```
feat(deploy): add GitHub Actions deployer with PyGithub SDK
fix(retry): run the task once when retry=0
docs: add documentation section and references to README
style(cli): apply ruff format to the commands
test(deploy): cover every Lambda variant deployer
build(deps): restrict tox dev dependency to Python >= 3.11
feat(storage)!: require a TTL on every stored context
```

## Pull Requests

### Target Branch

- `feature`, `bugfix`, `docs`, `chore`, `refactor`, `test`, `ci` and `perf` branches → open PR against **`develop`**
- `release` and `hotfix` branches → open PR against **`master`**, then bring the change back to `develop`

### PR Guidelines

When opening a PR, fill out the provided template:

1. **Description** — Summarize the changes and link the related issue
2. **Type of change** — Check the appropriate box (bug fix, feature, breaking change, docs)
3. **Checklist** — Confirm code quality, tests, and documentation

### Before Opening a PR

- [ ] Code follows the project style guidelines
- [ ] Self-review completed
- [ ] Tests added/updated and passing locally
- [ ] No new warnings introduced
- [ ] Documentation updated (if applicable)

## Releases

Releases are cut by [Action Platform](https://cloud.actionplatform.io), never by hand:

- Promote `develop` to `master` with a pull request.
- Release from `master`. The platform computes the version from the Conventional Commits, updates `LAST_VERSION`, `pyproject.toml`, `dotflow/__init__.py` and `CHANGELOG.md`, tags and publishes the GitHub release.
- A release from any other branch is a pre-release (`X.Y.Z-rc.N`).
- Deploy the release to a scope on the platform. It runs the publish workflow on the tag, which checks and publishes the package.

| Scope | Takes | Publishes to |
|---|---|---|
| `pypi` | stable releases | PyPI |
| `testpypi` | pre-releases and stable releases | TestPyPI |

## Code Quality

### Linting & Formatting

This project uses **ruff** for formatting and **flake8** + **pylint** for linting.

```bash
# Format code
ruff format .

# Check linting
flake8
pylint dotflow/
```

### Tests

Run the test suite with:

```bash
pytest
```

To run it on several CPUs, as the CI does:

```bash
pytest -n 4 --dist worksteal
```

## Project Structure

```
dotflow/
├── dotflow/          # Main library
│   ├── abc/          # Abstract base classes
│   ├── cli/          # CLI commands
│   ├── cloud/        # Cloud deployers
│   ├── core/         # Core pipeline engine
│   ├── providers/    # Storage/queue providers
│   └── utils/        # Utility functions
├── tests/            # Test suite
├── docs/             # MkDocs documentation source
├── docs_src/         # Documentation examples
├── examples/         # Usage examples
└── scripts/          # Build/utility scripts
```

## Development Setup

```bash
# Clone the repository
git clone https://github.com/dotflow-io/dotflow.git
cd dotflow

# Install dependencies with Poetry
poetry install --all-extras

# Activate the virtual environment
poetry shell
```

## Summary

1. **Branch from `develop`** using the naming convention
2. **Commit** with Conventional Commits
3. **Open a PR** against `develop` (or `master` for releases)
4. **Pass all checks** — linting, tests, and self-review
5. Wait for code review and approval before merging
