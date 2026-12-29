import pathlib
import sys

import pytest

HERE = pathlib.Path(__file__).parent
SYSTEM = HERE.parent.parent / "system_files"
sys.path.insert(0, str(SYSTEM / "usr/lib/stipple"))
sys.dont_write_bytecode = True


@pytest.fixture
def samples():
    return HERE / "samples"


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    """Every test gets an empty home folder."""
    place = tmp_path / "home" / "tester"
    place.mkdir(parents=True)
    run = tmp_path / "run"; run.mkdir(mode=0o700)
    monkeypatch.setenv("HOME", str(place))
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(run))
    for name in ("XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_STATE_HOME"): monkeypatch.delenv(name, raising=False)
    import stipple
    monkeypatch.setattr(stipple, "SHARE", SYSTEM / "usr/share/stipple")
    for name in ("guard", "winfile"):
        module = __import__(f"stipple.{name}", fromlist=["SHARE"])
        monkeypatch.setattr(module, "SHARE", SYSTEM / "usr/share/stipple")
    return place

