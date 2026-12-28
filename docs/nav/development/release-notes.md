# Release Notes

## v1.1.2

- [📦 PyPI - Build 1.1.2](https://pypi.org/project/dotflow/1.1.2)
- [🪲 Bug: Behaviour change: background mode calls `on_success` only when every task completed; a broken run calls `on_failure` and the running task is marked `Failed` (#411)](https://github.com/dotflow-io/dotflow/issues/411)
- [🪲 Bug: Behaviour change: `StorageFile`, `StorageS3` and `StorageGCS` keep a plain list returned by a step, so `resume=True` now skips completed steps that returned a list (#412)](https://github.com/dotflow-io/dotflow/issues/412)
- [🪲 Bug: Behaviour change: `StorageFile.post` replaces the value of a key instead of appending to it, and a `post` without `ttl` clears the earlier expiry (#413)](https://github.com/dotflow-io/dotflow/issues/413)
- [🪲 Bug: Behaviour change: `parallel` mode honours `resume=True`, also in the scheduler, which continues an incomplete run on the next tick (#414)](https://github.com/dotflow-io/dotflow/issues/414)
- [🪲 Bug: A step can return an instance of a class without source code (#415)](https://github.com/dotflow-io/dotflow/issues/415)
- [🪲 Bug: Behaviour change: errors that mention `initial_context` or `previous_context` keep their message and are retried; the engine no longer raises `ExecutionWithClassError` (#416)](https://github.com/dotflow-io/dotflow/issues/416)
- [🪲 Bug: Behaviour change: a `TimeoutError` raised by the step is retried and keeps its message; the `@action(timeout=...)` deadline is still not retried (#417)](https://github.com/dotflow-io/dotflow/issues/417)
- [🪲 Bug: Behaviour change: properties are no longer evaluated when looking for class actions, and actions exposed only through `__getattr__` or a property are no longer run (#418)](https://github.com/dotflow-io/dotflow/issues/418)
- [🪲 Bug: Behaviour change: a raising task callback in `parallel` mode is logged and the task keeps its result, so the workflow may end in `on_success` (#419)](https://github.com/dotflow-io/dotflow/issues/419)
- [🪲 Bug: A shared `action(...)` decorator instance no longer runs another function's body across threads; each decorated function keeps its own function and parameters (#420)](https://github.com/dotflow-io/dotflow/issues/420)
- [🪲 Bug: Behaviour change: a raising task callback in `sequential_group` mode or in several groups is logged and the task keeps its result, so the workflow may end in `on_success` (#428)](https://github.com/dotflow-io/dotflow/issues/428)
- [📌 Tests: Behaviour change: `StorageContract` checks list roundtrips, overwrite and TTL reset, which third-party storages may fail (#412, #413)](https://github.com/dotflow-io/dotflow/issues/413)

## v1.1.1

- [📦 PyPI - Build 1.1.1](https://pypi.org/project/dotflow/1.1.1)
- [🪲 Bug: Behaviour change: scheduled workflows run on every tick, not only the first; with `resume=True`, an incomplete run is continued by the next tick of the same scheduler process, and a restart starts a new run (#399)](https://github.com/dotflow-io/dotflow/issues/399)
- [📌 CI: Install Poetry from PyPI with retries (#388)](https://github.com/dotflow-io/dotflow/issues/388)
- [📌 CI: Run the unit tests in parallel and without real retry delays (#401)](https://github.com/dotflow-io/dotflow/issues/401)

## v1.1.0

- [📦 PyPI - Build 1.1.0](https://pypi.org/project/dotflow/1.1.0)
- [⚙️ Feature: Behaviour change: worker processes start with `spawn` on every system; opt back with `Config(mp_context="fork")` or `DOTFLOW_MP_CONTEXT=fork` (#291)](https://github.com/dotflow-io/dotflow/issues/291)
- [⚙️ Feature: Behaviour change: `parallel` mode runs at most as many task processes at a time as there are CPUs by default (#293)](https://github.com/dotflow-io/dotflow/issues/293)
- [⚙️ Feature: `workflow.start(chain_groups=True)` runs the groups in order and passes the context from one to the next (#248)](https://github.com/dotflow-io/dotflow/issues/248)
- [⚙️ Feature: `@action(timeout_mode="process")` stops a step that exceeds its timeout (#233)](https://github.com/dotflow-io/dotflow/issues/233)
- [⚙️ Feature: `DotflowError` exception hierarchy, the common base of the library exceptions (#284)](https://github.com/dotflow-io/dotflow/issues/284)
- [🪲 Bug: Behaviour change: failed tasks write no checkpoint, and a storage error while saving one no longer reruns the step (#286)](https://github.com/dotflow-io/dotflow/issues/286)
- [🪲 Bug: A failed task removes the checkpoint of an earlier run, so `resume=True` does not reuse its output (#376)](https://github.com/dotflow-io/dotflow/issues/376)
- [🪲 Bug: Large task results no longer hang `parallel` and group runs (#365)](https://github.com/dotflow-io/dotflow/issues/365)
- [🪲 Bug: The in-memory storage of the parent process keeps the results of worker processes (#374)](https://github.com/dotflow-io/dotflow/issues/374)
- [🪲 Bug: A result that cannot be unpickled fails only its own task (#377)](https://github.com/dotflow-io/dotflow/issues/377)
- [🪲 Bug: `parallel`, `sequential_group`, multi-group workflows and `dotflow login` work on Windows (#364)](https://github.com/dotflow-io/dotflow/issues/364)
- [🪲 Bug: Runs with 32 or more workers work on Windows (#378)](https://github.com/dotflow-io/dotflow/issues/378)
- [🪲 Bug: `StorageDefault` subclasses with plain attributes reach worker processes (#379)](https://github.com/dotflow-io/dotflow/issues/379)
- [🪲 Bug: CLI output no longer raises `UnicodeEncodeError` when the output encoding lacks emoji (#384)](https://github.com/dotflow-io/dotflow/issues/384)
- [📌 CI: Run the tests on Windows as well as Linux (#364)](https://github.com/dotflow-io/dotflow/issues/364)
- [📌 CI: Cache the virtualenv per operating system and Python version (#386)](https://github.com/dotflow-io/dotflow/issues/386)
- [📌 CI: Remove macOS from the test matrix for now (#390)](https://github.com/dotflow-io/dotflow/issues/390)

## v1.0.8

- [📦 PyPI - Build 1.0.8](https://pypi.org/project/dotflow/1.0.8)
- [⚙️ Feature: `dotflow flow` draws a workflow pipeline in the terminal or as Mermaid (#108)](https://github.com/dotflow-io/dotflow/issues/108)
- [🪲 Bug: `dotflow flow` output survives narrow terminals, groups and unrecognized objects (#359)](https://github.com/dotflow-io/dotflow/issues/359)

## v1.0.7

- [📦 PyPI - Build 1.0.7](https://pypi.org/project/dotflow/1.0.7)
- [🪲 Bug: `dotflow start --storage default` no longer crashes (#341)](https://github.com/dotflow-io/dotflow/issues/341)
- [🪲 Bug: `dotflow start --mode background` waits for the run instead of opening a shell (#342)](https://github.com/dotflow-io/dotflow/issues/342)
- [📘 Docs: The failure notification example defines the functions it calls (#343)](https://github.com/dotflow-io/dotflow/issues/343)
- [📌 CI: Bump `actions/checkout` to 7.0.1 (#348)](https://github.com/dotflow-io/dotflow/pull/348)
- [📌 CI: Bump `actions/setup-python` to 7.1.0 in the package build action (#349)](https://github.com/dotflow-io/dotflow/pull/349)
- [📌 CI: Bump `actions/cache` to 6.1.0 (#350)](https://github.com/dotflow-io/dotflow/pull/350)
- [📌 CI: Bump `actions/setup-python` to 7.1.0 in the Poetry setup action (#351)](https://github.com/dotflow-io/dotflow/pull/351)

## v1.0.6

- [📦 PyPI - Build 1.0.6](https://pypi.org/project/dotflow/1.0.6)
- [⚠️ Security: Lambda API Gateway routes require AWS IAM authorization (#330)](https://github.com/dotflow-io/dotflow/issues/330)
- [⚠️ Security: Least-privilege EventBridge role for ECS schedules and ECR scan on push (#331)](https://github.com/dotflow-io/dotflow/issues/331)
- [⚠️ Security: Redact Telegram token and Discord webhook URL from logs (#332)](https://github.com/dotflow-io/dotflow/issues/332)
- [⚠️ Security: Cache cloud templates in the user directory (#333)](https://github.com/dotflow-io/dotflow/issues/333)
- [⚠️ Security: GitHub Actions deploy skips secret files and refuses public repositories (#334)](https://github.com/dotflow-io/dotflow/issues/334)
- [⚠️ Security: Protect the cloud API token and validate storage keys (#335)](https://github.com/dotflow-io/dotflow/issues/335)
- [⚠️ Security: Harden the publish pipeline (#336)](https://github.com/dotflow-io/dotflow/issues/336)
- [🪲 Bug: `dotflow[sentry]` and `dotflow[otel]` install SDK versions that break the providers (#340)](https://github.com/dotflow-io/dotflow/issues/340)
- [📌 CI: Publish the docs to GitHub Pages through a platform scope (#339)](https://github.com/dotflow-io/dotflow/issues/339)

## v1.0.5

- [📦 PyPI - Build 1.0.5](https://pypi.org/project/dotflow/1.0.5)
- [📌 CI: Publish to PyPI through the platform scopes (#326)](https://github.com/dotflow-io/dotflow/pull/326)
- [📌 CI: Publish the releases cut by the platform (#323)](https://github.com/dotflow-io/dotflow/pull/323)

## v1.0.4

- [📦 PyPI - Build 1.0.4](https://pypi.org/project/dotflow/1.0.4)
- [⚠️ Security: Bump filelock to 4.3.0 (#319)](https://github.com/dotflow-io/dotflow/pull/319)
- [📘 Docs: Adopt Conventional Commits in the guides (#318)](https://github.com/dotflow-io/dotflow/pull/318)

## v1.0.3

- [📦 PyPI - Build 1.0.3](https://pypi.org/project/dotflow/1.0.3)
- [⚠️ Security: Resolve remaining filelock alerts — restrict tox dev dependency to Python >= 3.11 (#315)](https://github.com/dotflow-io/dotflow/pull/316)

## v1.0.2

- [📦 PyPI - Build 1.0.2](https://pypi.org/project/dotflow/1.0.2)
- [⚠️ Security: Patch open Dependabot alerts — bump urllib3, certifi, filelock, virtualenv, pytest, Werkzeug, mkdocs-material, cryptography (#307)](https://github.com/dotflow-io/dotflow/pull/308)
- [⚠️ Security: Bump pylint to 4.0.9+ to fix pickle cache code execution, CVE-2026-114608 (#309)](https://github.com/dotflow-io/dotflow/issues/309)
- [🪲 Bug: `dotflow cloud generate --platform github-actions` fails on nested template path (#311)](https://github.com/dotflow-io/dotflow/issues/311)
- [📌 Sync develop with master version 1.0.1 and fix Telegram example import (#312)](https://github.com/dotflow-io/dotflow/pull/313)

## v1.0.1

- [📦 PyPI - Build 1.0.1](https://test.pypi.org/project/dotflow/1.0.1)
- [⚙️ Feature: Expand Storage ABC with delete, list, TTL, CAS (#287)](https://github.com/dotflow-io/dotflow/pull/297)
- [🪲 Bug: Run background cleanup regardless of config (#246)](https://github.com/dotflow-io/dotflow/pull/296)
- [⚠️ Security: Resolve open Dependabot alerts — bump GitPython, cryptography, pymdown-extensions, aiohttp; drop Python 3.9 (#302)](https://github.com/dotflow-io/dotflow/pull/303)
- [⚠️ Security: Bump vulnerable transitive deps flagged by Dependabot (#300)](https://github.com/dotflow-io/dotflow/pull/301)

## v1.0.0

- [📦 PyPI - Build 1.0.0](https://test.pypi.org/project/dotflow/1.0.0)
- [⚙️ Feature: on_input_change policy for resume workflows (#281)](https://github.com/dotflow-io/dotflow/pull/282)
- [⚙️ Feature: Managed DotFlow with name, idempotent start, and CLI cleanup (#269)](https://github.com/dotflow-io/dotflow/pull/272)
- [⚙️ Feature: Add dotflow login with device flow and config file (#269)](https://github.com/dotflow-io/dotflow/pull/271)
- [⚙️ Feature: Add --resume flag to dotflow start CLI (#267)](https://github.com/dotflow-io/dotflow/pull/268)
- [⚙️ Feature: Add --workflow flag to dotflow start (#259)](https://github.com/dotflow-io/dotflow/pull/260)
- [⚙️ Feature: Managed-mode ServerAPI provider and task numbering (#257)](https://github.com/dotflow-io/dotflow/pull/258)
- [⚙️ Feature: Use background threads for non-blocking server updates (#243)](https://github.com/dotflow-io/dotflow/pull/244)
- [⚙️ Feature: Improve model_dump_json truncation strategy (#252)](https://github.com/dotflow-io/dotflow/pull/254)
- [🪲 Bug: Honour WORKFLOW_ID env var in DotFlow constructor (#264)](https://github.com/dotflow-io/dotflow/pull/265)
- [🪲 Bug: Fix entry point separator to use module.path:attribute format (#262)](https://github.com/dotflow-io/dotflow/pull/263)
- [🪲 Bug: Fix TimeoutError not caught on Python 3.9/3.10 (#245)](https://github.com/dotflow-io/dotflow/pull/253)
- [🪲 Bug: Fix ServerDefault update_task payload and add sequential_group docs (#241)](https://github.com/dotflow-io/dotflow/pull/242)
- [⚠️ Security: Patch 12 Dependabot security vulnerabilities](https://github.com/dotflow-io/dotflow/pull/283)
- [📘 Docs: Change license from MIT to Apache-2.0 (#255)](https://github.com/dotflow-io/dotflow/pull/256)

## v0.15.0

- [📦 PyPI - Build 0.15.0](https://github.com/dotflow-io/dotflow/releases/tag/v0.15.0)
- [🪲 Bug: _serialize_context crashes when storage is a list of non-Context objects](https://github.com/dotflow-io/dotflow/pull/249)
- [🪲 Bug: _crontab_to_aws generates invalid EventBridge cron — */N not supported](https://github.com/dotflow-io/dotflow/pull/251)
- [⚙️ Feature: Add Alibaba Cloud Function Compute deployer](https://github.com/dotflow-io/dotflow/pull/238)
- [⚙️ Feature: Implement Server provider for remote API communication](https://github.com/dotflow-io/dotflow/pull/240)
- [⚙️ Feature: dotflow deploy CLI — cross-cloud infrastructure generation](https://github.com/dotflow-io/dotflow/pull/183)
- [⚙️ Feature: Add warning/debug log levels and workflow-level logging to Log ABC](https://github.com/dotflow-io/dotflow/pull/189)
- [⚙️ Feature: OpenTelemetry integration — traces and spans per workflow/task](https://github.com/dotflow-io/dotflow/pull/190)
- [📌 Remove external dotflow-mongodb package references](https://github.com/dotflow-io/dotflow/pull/200)
- [⚙️ Refactor: Separate Engine from Execution Strategy](https://github.com/dotflow-io/dotflow/pull/202)
- [⚠️ Security: Remove shell injection vulnerability in write_file_system](https://github.com/dotflow-io/dotflow/pull/213)
- [🪲 Bug: Parallel strategy still uses Execution instead of TaskEngine](https://github.com/dotflow-io/dotflow/pull/214)
- [🪲 Bug: StorageFile.get() returns empty list for missing keys — breaks resume=True](https://github.com/dotflow-io/dotflow/pull/223)
- [🪲 Bug: StorageDefault uses ctypes.cast(id) — unsafe memory access](https://github.com/dotflow-io/dotflow/pull/226)
- [🪲 Bug: traceback_error() ignores error parameter — uses sys.exc_info()](https://github.com/dotflow-io/dotflow/pull/225)
- [🪲 Bug: SerializerTask.model_dump_json() mutates self and produces truncated invalid JSON](https://github.com/dotflow-io/dotflow/pull/224)
- [🪲 Bug: Async task execution creates new event loops with asyncio.run()](https://github.com/dotflow-io/dotflow/pull/227)
- [🪲 Bug: Module class uses spec_from_file_location instead of importlib.import_module](https://github.com/dotflow-io/dotflow/pull/229)
- [🪲 Bug: StorageFile.post() crashes with AttributeError on corrupted task files](https://github.com/dotflow-io/dotflow/pull/230)
- [🪲 Bug: InitCommand uses hardcoded TEMPLATE_REPO instead of Settings constant](https://github.com/dotflow-io/dotflow/pull/231)
- [🪲 Bug: CLI --storage s3/gcs crashes with TypeError — missing required bucket argument](https://github.com/dotflow-io/dotflow/pull/232)
- [🪲 Bug: Context setters silently ignore invalid values](https://github.com/dotflow-io/dotflow/pull/234)
- [🪲 Fix PR #202 review issues — duration, executor leak, checkpoint, docstring](https://github.com/dotflow-io/dotflow/pull/222)
- [🪲 Fix deploy scheduled platforms, add ECSScheduledDeployer and ScheduleResolver](https://github.com/dotflow-io/dotflow/pull/236)

## v0.14.1

- [📦 PyPI - Build 0.14.1](https://github.com/dotflow-io/dotflow/releases/tag/v0.14.1)
- [🪲 Fix co_varnames to only include parameters, not local variables](https://github.com/dotflow-io/dotflow/pull/161)
- [🪲 Fix method ordering to use regex matching instead of string search](https://github.com/dotflow-io/dotflow/pull/163)
- [🪲 Fix fork multiprocessing on macOS with OBJC safety flag](https://github.com/dotflow-io/dotflow/pull/165)
- [🪲 Fix timeout thread leak in ThreadPoolExecutor](https://github.com/dotflow-io/dotflow/pull/166)
- [🪲 Add thread-safe lock to Background list append](https://github.com/dotflow-io/dotflow/pull/167)
- [🪲 Fix race condition in queue overlap dispatch](https://github.com/dotflow-io/dotflow/pull/169)
- [🪲 Track and join spawned threads on scheduler stop](https://github.com/dotflow-io/dotflow/pull/170)
- [🪲 Save and restore signal handlers on scheduler start/stop](https://github.com/dotflow-io/dotflow/pull/171)
- [⚠️ Update vulnerable dependencies](https://github.com/dotflow-io/dotflow/pull/156)
- [📌 Add NotifyDiscord provider](https://github.com/dotflow-io/dotflow/pull/185)

## v0.14.0

- [📦 PyPI - Build 0.14.0](https://github.com/dotflow-io/dotflow/releases/tag/v0.14.0)
- [📌 Workflow scheduler — cron-based recurring execution](https://github.com/dotflow-io/dotflow/pull/126)
- [📌 Workflow observability — task.errors and retry tracking](https://github.com/dotflow-io/dotflow/pull/113)
- [📌 Checkpoint-based durable state (resume from failure)](https://github.com/dotflow-io/dotflow/pull/118)
- [📌 StorageS3 provider for AWS S3 persistence](https://github.com/dotflow-io/dotflow/pull/114)
- [📌 StorageGCS provider for Google Cloud Storage persistence](https://github.com/dotflow-io/dotflow/pull/116)
- [📌 Rewrite dotflow init with interactive cookiecutter template](https://github.com/dotflow-io/dotflow/pull/121)
- [📌 Async/await support for actions](https://github.com/dotflow-io/dotflow/pull/122)
- [📌 Thread-safety in Action retry and task status RETRY](https://github.com/dotflow-io/dotflow/pull/99)
- [🪲 Fix backoff mutating retry_delay permanently across calls](https://github.com/dotflow-io/dotflow/pull/100)
- [📘 Fix documentation gaps — incorrect references, missing parameters](https://github.com/dotflow-io/dotflow/pull/120)

## v0.13.2

- [📦 PyPI - Build 0.13.2](https://github.com/dotflow-io/dotflow/releases/tag/v0.13.2)
- [🪲 BUG: Fix Background mode results unreliable](https://github.com/dotflow-io/dotflow/pull/85)
- [🪲 BUG: Fix busy-wait loop and enable multiprocessing on macOS](https://github.com/dotflow-io/dotflow/pull/78)
- [🪲 Fix typo in workflow filename and export WorkflowStatus](https://github.com/dotflow-io/dotflow/pull/91)
- [🪲 Fix typo _excution → _execution in execution.py](https://github.com/dotflow-io/dotflow/pull/94)
- [🪲 Fix TaskBuilder.add() return type annotation](https://github.com/dotflow-io/dotflow/pull/79)
- [⬆️ Configure PyPI publish workflows with OIDC](https://github.com/dotflow-io/dotflow/pull/97)

## v0.13.1

- [📦 PyPI - Build 0.13.1](https://github.com/dotflow-io/dotflow/releases/tag/v0.13.1)
- [⚠️ Update dependencies](https://github.com/dotflow-io/dotflow/pull/61)

## v0.13.0

- [📦 PyPI - Build 0.13.0](https://github.com/dotflow-io/dotflow/releases/tag/v0.13.0)
- [📌 Action with timeout, retry_delay and backoff](https://github.com/dotflow-io/dotflow/pull/56)
- [📌 Notification with Telegram](https://github.com/dotflow-io/dotflow/pull/59)

## v0.12.0

- [📦 PyPI - Build 0.12.0](https://github.com/dotflow-io/dotflow/releases/tag/v0.12.0)
- [📌 Separate tasks into groups](https://github.com/dotflow-io/dotflow/pull/54)
- [📌 Workflow result](https://github.com/dotflow-io/dotflow/pull/52)

## v0.11.1

- [📦 PyPI - Build 0.11.1](https://github.com/dotflow-io/dotflow/releases/tag/v0.11.1)
- [🪲 BUG: Problem with context of type 'pydantic class'](https://github.com/dotflow-io/dotflow/pull/50)

## v0.11.0

- [📦 PyPI - Build 0.11.0](https://github.com/dotflow-io/dotflow/releases/tag/v0.11.0)

## v0.10.0

- [📦 PyPI - Build 0.10.0](https://github.com/dotflow-io/dotflow/releases/tag/v0.10.0)
- [📌 Storage MongoDB](https://github.com/dotflow-io/dotflow/pull/42)
- [📌 ABC Config / Storage](https://github.com/dotflow-io/dotflow/pull/43)
- [📌 Update Documentation](https://github.com/dotflow-io/dotflow/pull/44)

## v0.9.1

- [📦 PyPI - Build 0.9.1](https://github.com/dotflow-io/dotflow/releases/tag/v0.9.1)
- [🪲 BUG: Fixed ImportError NoneType Python 3.9](https://github.com/dotflow-io/dotflow/commit/406d6e57ae2e21476f1e570e83e5be495c844e9a)

## v0.9.0

- [📦 PyPI - Build 0.9.0](https://github.com/dotflow-io/dotflow/releases/tag/v0.9.0)
- [📌 Bulk task inclusion option](https://github.com/dotflow-io/dotflow/pull/40)

## v0.8.2

- [📦 PyPI - Build 0.8.2](https://github.com/dotflow-io/dotflow/releases/tag/v0.8.2)
- [🪲 Fixed class-type step without init](https://github.com/dotflow-io/dotflow/commit/4991f5a61022ac0035c6dcc203458e152bca47e8)

## v0.8.1

- [📦 PyPI - Build 0.8.1](https://github.com/dotflow-io/dotflow/releases/tag/v0.8.1)
- [🪲 Fixed context switching](https://github.com/dotflow-io/dotflow/commit/ca9be8d313d900a90d66e026c57a151f6effc6dc)

## v0.8.0

- [📦 PyPI - Build 0.8.0](https://github.com/dotflow-io/dotflow/releases/tag/v0.8.0)
- [📌 Create CLI to manage workflow](https://github.com/dotflow-io/dotflow/pull/37)

## v0.7.0

- [📦 PyPI - Build 0.7.0](https://github.com/dotflow-io/dotflow/releases/tag/v0.7.0)
- [📌 Communication layer implementation](https://github.com/dotflow-io/dotflow/pull/34)

## v0.6.0

- [📦 PyPI - Build 0.6.0](https://github.com/dotflow-io/dotflow/releases/tag/v0.6.0)

## v0.5.0

- [📦 PyPI - Build 0.5.1](https://github.com/dotflow-io/dotflow/releases/tag/v0.5.0)
- [📌 CLI - Command-Line Interface](https://github.com/dotflow-io/dotflow/pull/29)
- [📌 Step adaptation with class structure](https://github.com/dotflow-io/dotflow/pull/31)

## v0.4.1

- [📦 PyPI - Build 0.4.1](https://github.com/dotflow-io/dotflow/releases/tag/v0.4.1)

## v0.4.0

- [📦 PyPI - Build 0.4.0](https://github.com/dotflow-io/dotflow/releases/tag/v0.4.0)
- [📌 Improvement of the API to start the workflow task](https://github.com/dotflow-io/dotflow/issues/23)
- [📌 Improved API interface for decorators](https://github.com/dotflow-io/dotflow/issues/19)
- [📌 Improvement unit tests](https://github.com/dotflow-io/dotflow/issues/14)

## v0.3.0

- [📦 PyPI - Build 0.3.0](https://github.com/dotflow-io/dotflow/releases/tag/v0.3.0)
- [📌 Improvement of the API to start the workflow task](https://github.com/dotflow-io/dotflow/issues/10)

## v0.2.0

- [📦 PyPI - Build 0.2.0](https://github.com/dotflow-io/dotflow/releases/tag/v0.2.0)
- [📌 Create documentation](https://github.com/dotflow-io/dotflow/issues/6)
- [📌 Import of the context class](https://github.com/dotflow-io/dotflow/issues/9)

## v0.1.0

- [📦 PyPI - Build 0.1.0](https://github.com/dotflow-io/dotflow/releases/tag/v0.1.0)