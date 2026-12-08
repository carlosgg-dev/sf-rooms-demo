"""Gate configuration shared by every test session. Protected: only the owner changes it."""

import os
import shutil

import pytest


@pytest.hookimpl(tryfirst=True)
def pytest_configure(config: pytest.Config) -> None:
    """Give each session a base temporary folder of its own, inside the project.

    By default every pytest session shares one base folder outside the project, and two sessions
    that finish at once race to clean the same `pytest-current` link: mutmut runs them in
    parallel, so a mutant randomly fails as suspicious. One folder per process avoids the race and
    keeps what the gates write inside the worktree.
    """
    if config.option.basetemp is None:
        parent = config.rootpath / ".tmp" / "pytest"
        parent.mkdir(parents=True, exist_ok=True)
        config.option.basetemp = str(parent / str(os.getpid()))


def pytest_unconfigure(config: pytest.Config) -> None:
    shutil.rmtree(config.option.basetemp, ignore_errors=True)
