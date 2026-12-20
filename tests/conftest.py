# Sections marked PLUGIN need editing to reuse this file for another plugin; the rest is generic.
import shutil
import threading
import time
from pathlib import Path
from time import monotonic, sleep as real_sleep
from typing import Generator
from unittest.mock import patch

import pytest
from harness import TestHarness, reset_plugin_modules
import tests.edmc.requests as requests_mock

JOIN_S:float = 2

# PLUGIN: markers that make a test use live requests, and the overlay mode when a test has no overlay marker
LIVE_MARKS:tuple = ('live_requests', 'slow')
OVERLAY:str = 'Modern'

# GENERIC: set at teardown to end every worker thread sleeping via _sleep
stop:threading.Event = threading.Event()

# GENERIC: must run in a fixture, as the pool workers are joined before atexit handlers run
@pytest.fixture(scope="session", autouse=True)
def _stop_lookups() -> Generator[None, None, None]:
    """Cancel queued autocompleter lookups at session end so they can't hold up interpreter exit."""
    yield
    TestHarness.stop_lookups()

# GENERIC: keep as is; test files override it
@pytest.fixture
def pre_start():
    """Per-file setup run before the plugin starts; override to return a function taking (request, harness)."""
    return lambda request, harness: None


# GENERIC: for tests of library code that need Tk and the EDMC mocks but not the plugin
@pytest.fixture
def base_harness(request) -> Generator:
    """Fresh harness with all plugin modules unloaded and no plugin started."""
    live:bool = any(request.node.get_closest_marker(m) for m in LIVE_MARKS)
    mark = request.node.get_closest_marker('overlay')
    overlay:bool|str = mark.args[0] if mark else OVERLAY

    TestHarness.reset_instance()
    reset_plugin_modules()
    test_harness:TestHarness = TestHarness(live_requests=live, overlay=overlay)

    yield test_harness
    # GENERIC: no reset here; the next test resets first, and stop_workers needs the harness's thread hook until it ends
    test_harness.assert_no_unhandled_exceptions()

# GENERIC: requests made outside a harness (plain unit tests) stay mocked, and queued responses never leak between tests
@pytest.fixture(autouse=True)
def mock_requests() -> Generator:
    """Mock mode with an empty response queue for every test."""
    previous:bool = requests_mock.live_requests()
    requests_mock.live_requests(False)
    yield
    requests_mock.live_requests(previous)

# PLUGIN: wires TestHarness to your plugin; edit the marked steps, keep the yield
@pytest.fixture
def harness(base_harness, request, pre_start, monkeypatch) -> Generator:
    """Fresh harness with the plugin started and journal events loaded."""
    test_harness:TestHarness = base_harness

    # PLUGIN: delete any data files your plugin saves so no test reads an earlier one's
    # Keep module_data.json, or every test forces a live Coriolis download, not just one.
    data_dir:Path = Path(__file__).parent / "data"
    (data_dir / "route.json").unlink(missing_ok=True)
    shutil.rmtree(data_dir / "ships", ignore_errors=True)

    param = getattr(request, 'param', ('route_init.json', 'ships'))
    init_file, ships_dir = param if isinstance(param, tuple) else (param, None)
    if init_file != 'None' or ships_dir: data_dir.mkdir(exist_ok=True)
    if init_file != 'None': shutil.copy(Path(__file__).parent / "config" / init_file, data_dir / "route.json")
    if ships_dir: shutil.copytree(Path(__file__).parent / "config" / ships_dir, data_dir / "ships")

    pre_start(request, test_harness)

    # PLUGIN: import and start your plugin through its load.py entry points
    import Router.constants
    Router.constants.ASSET_DIR = "../assets"

    from load import plugin_start3, plugin_app, journal_entry, dashboard_entry

    # Decoding the spinner sheet takes seconds on some Tk builds, and every test that pumps the UI would pay for it
    import Router.ui
    ui_cls:type = next(c.cell_contents for c in getattr(Router.ui.UI, '__closure__') if isinstance(c.cell_contents, type))
    monkeypatch.setattr(ui_cls, '_preload_spinner', lambda self: None)
    with patch('load.Updater.check_for_update', return_value=None), patch('load.Notices.check_for_notices', return_value=None):
        plugin_start3(str(test_harness.plugin_dir))
    plugin_app(test_harness.parent)

    import Router.context
    test_harness.plugin = Router.context.Context
    monkeypatch.setattr(test_harness.plugin.spansh, 'start_fetch', lambda ids: None)

    # PLUGIN: your journal events file, and the commander and system to simulate
    test_harness.load_events("journal_events.json")
    test_harness.register_journal_handler(journal_entry, 'Testy', 'Sol', True)
    test_harness.register_dashboard_handler(dashboard_entry, 'Testy', True)

    yield test_harness
    test_harness.plugin.overlay.stop_countdowns()

def _sleep(secs:float) -> None:
    """Sleep, but end a worker thread as soon as stop is set."""
    if threading.current_thread() is threading.main_thread(): return real_sleep(secs)
    if stop.wait(secs): raise SystemExit

# Installed once at import so any later "from time import sleep" binds this; per-test patching would miss them
time.sleep = _sleep

@pytest.fixture(autouse=True)
def stop_workers():
    """Stop and join the workers started during each test."""
    stop.clear()
    before:set = set(threading.enumerate())

    yield

    stop.set()
    # PLUGIN: wake any worker blocked on a queue (e.g. queue.put(None)) so it sees stop

    deadline:float = monotonic() + JOIN_S
    # PLUGIN: your worker threads' name prefix
    for t in set(threading.enumerate()) - before:
        if t.name.startswith(('Neutron Dancer', 'NeutronDancer')): t.join(max(0, deadline - monotonic()))
