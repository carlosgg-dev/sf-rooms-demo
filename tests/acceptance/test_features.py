from pathlib import Path

from pytest_bdd import scenarios

FEATURES = Path(__file__).parents[2] / "features"

# pytest-bdd refuses an empty folder, and the project has no scenario until its first issue.
if any(FEATURES.rglob("*.feature")):
    scenarios(str(FEATURES))
