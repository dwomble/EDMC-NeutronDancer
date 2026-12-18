
from pathlib import Path
from semantic_version import Version
import json
import tkinter as tk

import myNotebook as nb  # type: ignore
from config import config, user_agent  # type: ignore
from monitor import monitor # type: ignore
import edmc_data # type: ignore

from Router.constants import GH_USER, GH_PROJECT, GH_MAIN, NAME, TITLE, DATA_DIR, COPY_JUMP, COPY_GALMAP, errs, CarrierStates
from Router.utils.debug import Debug, catch_exceptions
from Router.utils.updater import Notices, Updater, read_version_file
from Router.utils.misc import copy_to_clipboard

from Router.context import Context
from Router.route_manager import Router
from Router.csv import CSV
from Router.ui import UI
from Router.overlay import Overlay
from Router.hotkeys import Hotkeys
from Router.prefs import Prefs
from Router.spansh_data import SpanshData
from Router.local.data import LocalData
from Router.engineering import Catalogue
import Router.api as api

VERSION:str = "0.0.0-dev" # For the plugin browser

def plugin_start3(plugin_dir: str) -> str:
    global VERSION
    Debug(plugin_dir, True)

    Context.plugin_name = NAME
    Context.plugin_title = TITLE
    Context.plugin_dir = Path(plugin_dir).resolve()

    version:Version = read_version_file(str(Context.plugin_dir), "0.0.0-dev")
    Context.plugin_version = version
    VERSION = version.__str__() # For the plugin browser
    Context.plugin_useragent = f'{user_agent} {NAME}-{VERSION}'
    Context.updater = Updater(str(Context.plugin_dir), GH_USER, GH_PROJECT)
    Context.updater.accept_prerelease = config.get_bool(f"{NAME}_install_prereleases", False)

    Context.localdata = LocalData(Path(Context.plugin_dir) / DATA_DIR, Path(Context.plugin_dir) / 'updates' / 'star-data')

    Context.updater.check_for_update(Context.plugin_version, interval=(6 * 3600), extra=refresh_data)

    Context.notices = Notices(GH_USER, GH_PROJECT, GH_MAIN)
    Context.notices.check_for_notices()

    return NAME

@catch_exceptions
def plugin_start(plugin_dir: str) -> None:
    """EDMC calls this function when running in Python 2 mode."""
    raise EnvironmentError(errs["required_version"])


@catch_exceptions
def plugin_stop() -> None:
    Context.router.save()
    Context.overlay.stop_countdowns()
    if Context.updater.install_update:
        Context.updater.install(["data"])

def plugin_app(parent:tk.Widget) -> tk.Frame:
    Context.prefs = Prefs()
    Context.csv = CSV()
    Context.spansh = SpanshData() # before Router(), which may load a saved route and trigger a fetch
    Context.router = Router()
    Context.ui = UI(parent)

    # A missing or unfinished local data download starts straight away rather than waiting for the daily check
    if not (Context.localdata.ready() and Context.localdata.installed()): Context.localdata.check_local_data()
    Context.hotkeys = Hotkeys()
    Context.overlay = Overlay()
    if Context.route.route != []:
        Context.overlay.show_frame('Default')

    if Context.route.route:
        parent.after_idle(api.emit_event, Context.route.fleetcarrier)

    parent.after(1000, Context.overlay.update_overlays)
    return Context.ui.frame

def refresh_data() -> None:
    """ Refresh downloaded data on the update check's schedule, which starts once the UI exists to show progress """
    if Context.ui: Context.localdata.check_local_data()
    Catalogue.fetch()

@catch_exceptions
def journal_entry(cmdr:str, is_beta:bool, system:str, station:str, entry:dict, state:dict) -> None:
    if Context.router == None: return
    if state.get('StarPos'): Context.router.star_pos = tuple(state['StarPos'])
    if state.get('SystemAddress'): Context.router.address = state['SystemAddress']
    materials:dict = {k: v for c in ('Raw', 'Manufactured', 'Encoded') for k, v in state.get(c, {}).items()}
    if materials != Context.router.materials:
        Context.router.materials = materials
        Context.ui.plotters['Engineer'].update_summary()

    match entry['event']:
        case 'Startup' | 'StartUp':
            Context.router.carrier_state = CarrierStates.Idle
            if Context.route.route != [] and not Context.route.fleetcarrier:
                Context.route.update_route(0, system)
                Context.route.jumps = []
                Context.ui.update_progress()
                Context.overlay.update_overlays()
        case 'FSDJump' | 'Location' | 'SupercruiseExit' if entry.get('StarSystem', system) != Context.router.system:
            arrived:str = entry.get('StarSystem', system)
            Context.router.jumped(system, entry)
            # Reaching a waypoint's system puts the next system to jump to in the clipboard
            nxt:str = Context.route.next_jump(arrived)
            if (entry['event'] == 'FSDJump' and nxt and Context.route.system_row(arrived) is not None
                    and getattr(Context.prefs, 'copy_on', COPY_JUMP) & COPY_JUMP):
                Debug.logger.info(f"Jumped to {arrived}, copying next waypoint: {nxt}")
                copy_to_clipboard(Context.ui.parent, nxt)
        case 'CarrierJumpRequest' | 'CarrierLocation' | 'CarrierJumpCancelled' | 'CarrierStats':
            Context.router.carrier_event(entry)
        case 'Loadout':
            Context.router.add_loadout(entry)
            Context.ui.plotters['Engineer'].update_summary()
        case 'EngineerProgress':
            Context.router.engineer_progress(entry)
        case 'Music' if entry.get('MusicTrack', '') == 'GalaxyMap' and Context.ui.parent and Context.route.jumps_remaining() \
                and getattr(Context.prefs, 'copy_on', COPY_GALMAP) & COPY_GALMAP and Context.route.next_jump(system):
            copy_to_clipboard(Context.ui.parent, Context.route.next_jump(system))
        case 'ShipyardSwap':
            Context.router.swap_ship(entry.get('ShipID', ''))
        case 'SendText' if Context.route.route != []:
            if entry.get('Message', '').startswith("!nd "):
                match entry.get('Message', '')[4:].strip().lower():
                    case "prev" | "previous":
                        Context.router.update_route(-1, copy=True)
                    case "next":
                        Context.router.update_route(1, copy=True)
                    case _ if Context.route.next_jump(system):
                        copy_to_clipboard(Context.ui.parent, Context.route.next_jump(system))
        case 'Shutdown':
            if Context.route.route != []: Context.route.jumps = []
            Context.router.save()

    # EDMC is annoying. the ship() object doesn't include all the details of the ship so have to either parse
    # the internal slef string or add elements from state.
    if entry['event'] in ('Commander', 'LoadGame', 'StartUp'):
        loadout:dict = make_loadout(state)
        if loadout:
            Context.router.add_loadout(loadout)

    if system != Context.router.system:
        previous:str|None = Context.router.system
        Context.router.system = system
        Context.ui.follow_system(previous, system)
        for p in Context.ui.plotters.values(): p.refresh_menus()

    cargo:int = sum(state.get('Cargo', {}).values())
    if cargo != Context.router.cargo:
        Context.router.cargo = cargo
        Context.ui.update_cargo(cargo)


def make_loadout(state:dict) -> dict:
    """ Build a loadout event to identify a ship """
    loadout:dict = {}
    if monitor.slef:
        Debug.logger.debug(f"Making loadout from monitor.slef")
        slef:list = json.loads(monitor.slef)
        loadout = slef[0]['data']

    if not loadout and monitor.ship():
        Debug.logger.debug(f"Making loadout from monitor.ship() and state")
        loadout = monitor.ship()

    # Add any missing values that we can
    if loadout:
        for f in ('UnladenMass', 'ShipID', 'ShipType', 'HullValue', 'ModulesValue', 'UnladenMass', 'CargoCapacity', 'MaxJumpRange',   'FuelCapacity', ):
            if f not in loadout:
                loadout[f] = state.get(f)

    if loadout:
        loadout['event'] = 'Loadout'

    return loadout

@catch_exceptions
def dashboard_entry(cmdr:str, is_beta:bool, entry:dict) -> None:
    if Context.router and 'FuelMain' in entry.get('Fuel', {}):
        Context.router.fuel_event(entry['Fuel']['FuelMain'])

    # Status.json changes many times while the galaxy map is open: only opening it copies, so a copy made there stays
    focus:int|None = entry.get("GuiFocus")
    opened:bool = focus == edmc_data.GuiFocusGalaxyMap and Context.router is not None and Context.router.gui_focus != focus
    if Context.router is not None and focus is not None: Context.router.gui_focus = focus
    nxt:str = Context.route.next_jump(Context.router.system) if opened else ''
    if nxt and Context.ui.parent and getattr(Context.prefs, 'copy_on', COPY_GALMAP) & COPY_GALMAP:
        copy_to_clipboard(Context.ui.parent, nxt)

    if Context.overlay:
        Context.overlay.dashboard_entry(cmdr, is_beta, entry)

@catch_exceptions
def plugin_prefs(parent:tk.Frame, cmdr: str, is_beta: bool) -> nb.Frame:
    return Context.prefs.prefs_frame(parent)

@catch_exceptions
def prefs_changed(cmdr: str, is_beta: bool) -> None:
    Context.prefs.save_prefs()
