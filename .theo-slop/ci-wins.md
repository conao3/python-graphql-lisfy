# CI execution time

One measured opportunity in ci.yml lines 28-31 saves a median 0.407747395 seconds per suite invocation in the Cloud VM. The paired differences in baseline.json include process startup and both REPL subprocesses. They exclude runner queueing, environment setup and installation. All 20 tests passed in each arm of ten pairs.

With POETRY_VIRTUALENVS_IN_PROJECT=true set for the job on a fresh runner, keep the locked Poetry install and run `.venv/bin/python -m unittest discover -s tests -v` directly. The VM comparison uses the same activated environment for both commands, with CPython 3.12.14 and Poetry 2.5.3. Confirm the interpreter path and savings on CI's Python 3.14 before adoption.

The single job cancels superseded runs per ref and has a 15-minute timeout. Checkout and setup-python use release tags matching actions.lock. There is no duplicate build, forced single-job setting, Nix or Cargo step, or explicit source build. pipx installs Poetry on each runner and no dependency cache is configured. Cache restore and save costs on hosted runners are unmeasured, so caching contributes no claimed savings.

WORKFLOW_ACTIONS_LOCK_NEEDED: no
