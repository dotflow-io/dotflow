# Changelog

## v1.1.2 — 2026-12-28

### Bug Fixes
- **core:** give each decorated function its own action (#420) (#433)
- **core:** find class actions without evaluating properties (#418) (#431)
- **core:** retry TimeoutError raised by the step (#417) (#430)
- **core:** keep and retry step errors that mention context names (#416) (#426)
- **core:** keep the task result when a group callback raises (#428) (#429)
- **storage:** replace the stored value on StorageFile post (#413) (#427)
- **core:** keep the task result when a parallel callback raises (#419) (#425)
- **storage:** persist plain lists returned by a step (#412) (#422)
- **core:** honour resume in parallel mode (#414) (#424)
- **core:** return objects whose class has no source (#415) (#423)
- **core:** report a broken background run as failed (#411) (#421)

### Docs
- add the v1.1.2 release notes (#432) (#434)

### Chores
- **platform:** restore platform.toml (#408) (#410)
- **platform:** remove platform.toml (#408) (#409)

## v1.1.1 — 2026-12-27

### Bug Fixes
- **core:** run the workflow on every scheduler tick (#400)

### Docs
- add the v1.1.1 release notes (#403) (#404)

### Tests
- make the unit tests faster (#401) (#402)

### CI
- install Poetry from PyPI with retries (#388) (#389)

## v1.1.0 — 2026-12-27

### Breaking Changes
- **core:** start worker processes with spawn on every system (#291) (#373)

### Features
- **core:** stop a timed-out step with timeout_mode="process" (#233) (#370)
- **core:** add DotflowError exception hierarchy (#367)
- **core:** bound the number of processes in parallel mode (#293) (#369)
- **core:** pass the context from one group to the next (#248) (#368)

### Bug Fixes
- **providers:** pickle StorageDefault subclasses with plain attributes (#382)
- **core:** remove the earlier checkpoint when a task fails (#376) (#383)
- **core:** wait for workers in batches on Windows (#378) (#381)
- **core:** fail only the task whose output cannot be unpickled (#380)
- **cli:** write UTF-8 when the output encoding lacks emoji (#384) (#385)
- **core:** keep worker results in the parent in-memory storage (#375)
- **core:** commit the checkpoint outside the current_context setter (#372)
- **core:** read worker reports while the workers run (#365) (#371)

### Docs
- rename the v1.0.9 release notes to v1.1.0 (#395) (#396)
- add the v1.0.9 release notes (#392) (#393)

### CI
- remove macOS from the test matrix for now (#390) (#391)
- cache the virtualenv per operating system and Python version (#387)
- **test:** run the tests on Windows, macOS and Linux (#364) (#366)

## v1.0.8 — 2026-12-27

### Features
- add dotflow viz — terminal pipeline visualization command (#160)

### Bug Fixes
- **cli:** correct the defects of the dotflow flow diagram (#359) (#360)

## v1.0.7 — 2026-12-27

### Bug Fixes
- **cli:** wait for the background run instead of opening a shell (#342) (#346)
- **cli:** build the default storage without a path (#341) (#345)

### Docs
- add the v1.0.7 release notes (#354) (#355)
- define the functions of the failure notification example (#343) (#347)

### CI
- bump actions/setup-python in /.github/actions/setup-poetry (#351)
- bump actions/cache in /.github/actions/setup-poetry (#350)
- bump actions/setup-python in /.github/actions/build-package (#349)
- bump actions/checkout from 4.4.0 to 7.0.1 (#348)

## v1.0.6 — 2026-12-27

### Bug Fixes
- security audit findings (#337) (#338)

## v1.0.5 — 2026-12-13

### CI
- **deploy:** publish to PyPI through the platform scopes (#326)
- **release:** publish the releases cut by the platform (#323)

## v1.0.4 — 2026-12-13

### Bug Fixes
- **security:** bump filelock to 4.3.0 (#319)

### Docs
- adopt Conventional Commits in the guides (#318)
