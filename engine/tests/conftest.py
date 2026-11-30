import shutil
import sys
from datetime import date
from pathlib import Path

import pytest

ENGINE = Path(__file__).resolve().parent.parent
if str(ENGINE) not in sys.path:
    sys.path.insert(0, str(ENGINE))

FIXTURES = Path(__file__).resolve().parent / "fixtures"
TODAY = date(2026, 10, 16)


@pytest.fixture
def mini_root(tmp_path):
    """A copy of the miniature corpus in a temporary folder root."""
    dest = tmp_path / "mini"
    shutil.copytree(FIXTURES / "mini", dest)
    return dest


@pytest.fixture
def resettable(tmp_path):
    """A copy of the resettable corpus: returns the folder holding its site-config.yaml."""
    dest = tmp_path / "resettable"
    shutil.copytree(FIXTURES / "resettable", dest)
    return dest


@pytest.fixture
def manifest(mini_root):
    from aimsite.documents import link_targets
    from aimsite.manifest import load_manifest

    m = load_manifest(mini_root / "aims-site" / "manifest.yaml")
    link_targets(m)
    return m


@pytest.fixture
def built(mini_root):
    """The mini corpus built once: (root, site folder, report)."""
    from build import run_build

    report = run_build(mini_root, all=True, today=TODAY)
    return mini_root, mini_root / "aims-site" / "site", report


def read(path: Path) -> str:
    return Path(path).read_text(encoding="utf-8")
