import json
import math
import re
from requests import Response
from pathlib import Path
from time import time, sleep
from datetime import datetime, timedelta
from threading import Lock, Thread

from config import config # type: ignore
from edmc_data import ship_name_map # type: ignore

from .utils.debug import Debug, catch_exceptions
from .utils.misc import singleton, copy_to_clipboard, save_json

from .constants import (HEADERS, HEADER_MAP, DATA_DIR, SHIP_DIR, GH_MODULES, SPANSH_RESULTS, SPANSH_RICHES_ROUTE,
                        SPANSH_EXOBIOLOGY_ROUTE, SPANSH_TRADE_ROUTE, SPANSH_FLEETCARRIER_ROUTE, SPANSH_ENGINEER_ROUTE, SPANSH_TIMEOUT,
                        SPANSH_SEARCH_SYSTEMS, INDY_ROUTE, EDGIS_ROUTE, EDGIS_TIMEOUT, LOCAL_ROUTE, TRUE, COPY_JUMP, CarrierStates, errs)
from .context import Context
from .ship import Ship
from .route import Route
from .plotters import PLOTTER_SPECS
from .engineering import trim_name
from .local.index import Index
from .local.search import Planner, Cancelled
from .local.index import Combined
from . import api

QUEUE_TIME:int = 120 # seconds a Spansh job may wait for its turn, on top of its max_time, before we give up on it

SAVE_VARS:dict = {'system': '', 'src': '', 'dest': '', 'last_plot': 'Galaxy', 'route_params': {},
                  'ship_id': '', 'cargo': 0, 'shiplist': {}, 'history': [], 'carrier_id': '',
                  'carrier_state': CarrierStates.Idle, 'carrier_location': '', 'carrier_destination': '',
                  'window_geometries' : {}, 'engineers': {}}

@singleton
class Router():
    """
    Class to manage routes, all the route data and state information.
    """

    def __init__(self, test:bool = False) -> None:

        # Location data and settings
        self.system:str = ""
        self.star_pos:tuple|None = None # current system's coordinates, from EDMC's journal state
        self.address:int|None = None # current system's id64, from EDMC's journal state
        self.src:str = ''
        self.dest:str = ''

        # Ship data
        self.ship_id:str = ""
        self.cargo:int = 0
        self.ship:Ship|None = None
        self.menu_ship:Ship|None = None # The ship currently selected in the UI, which may not be the current ship

        # Local routing planner over the neutron and kgbfoam indexes, loaded on first use since they're large
        self.local:Planner|None = None
        self.local_lock:Lock = Lock() # a preload and a plot can both try to load the indexes
        self.plot_lock:Lock = Lock() # the planner holds one plot's state, so plots take turns
        self.plots:int = 0

        # Record of used ships and shipyard
        self.shiplist:dict = {}
        self.history:list = []

        # Info about the last route plotted
        self.last_plot:str = "Galaxy"
        self.route_types = {name: spec.label for name, spec in PLOTTER_SPECS.items()}
        self.route_params:dict = {}
        for r in self.route_types.keys():
            self.route_params[r] = {}
        self.cancel_plot:bool = False

        # Carrier
        self.carrier_id:str = ''
        self.carrier_state:CarrierStates = CarrierStates.Idle
        self.carrier_location:str = ''
        self.carrier_destination:str = ''
        self.carrier_departure:datetime|None = None

        self.window_geometries:dict = {}
        self.gui_focus:int|None = None # The game's last GuiFocus, so opening the galaxy map copies once

        # Engineer name to journal progress ("Unlocked" etc)
        self.engineers:dict = {}
        self.materials:dict = {} # Journal material name to count held, from EDMC's state

        self._load()

        if Context.route.route == []:
            return

        if not Context.route.fleetcarrier:
            Context.route.update_route(0, self.system)
            return

        if Context.route.fleetcarrier and self.carrier_location != '':
            Context.route.update_route(0, self.carrier_location)

    def shipnames(self) -> list:
        """ Return the names of known ships """
        names:list = list(dict.fromkeys(self.shiplist.values()))
        names.reverse()
        return names

    def shipid(self, name:str) -> str:
        """ Get a ship's id from its name """
        for id, ship in self.shiplist.items():
            if name == ship:
                return id
        return ""

    def shiplabel(self, ship:Ship) -> str:
        """ The ship's label in the ship menus """
        return self.shiplist.get(ship.id, ship.name)

    def _label_ships(self) -> None:
        """
        Label ships by name, then ident, type and id, adding parts to any label that isn't unique.
        Seems some people don't name their ships nor ensure their idents are unique.
        """
        parts:dict = {}
        for id, label in self.shiplist.items():
            file:Path = self._ship_file(id)
            entry:dict = json.loads(file.read_text()) if file.exists() else {}
            # Ships saved before the module data loaded have no loadout
            if not entry.get('Ship'): entry = {'ShipName': label}
            type:str = str(entry.get('Ship') or '').strip()
            names:tuple = (entry.get('ShipName'), entry.get('ShipIdent'), ship_name_map.get(type.lower(), type))
            parts[id] = [p for p in (str(n or '').strip() for n in names) if p] + [id]

        depth:dict = {id: 1 for id in parts}
        while True:
            labels:dict = {id: ' '.join(parts[id][:depth[id]]) for id in parts}
            clash:list = [id for id in parts if list(labels.values()).count(labels[id]) > 1 and depth[id] < len(parts[id])]
            if not clash: break
            for id in clash: depth[id] += 1
        self.shiplist.update(labels)


    def swap_ship(self, ship_id:str) -> None:
        """
        Called on a ship swap event to update our current ship information
        On a ship swap we don't get the full loadout so we have to rely on our shipyard and hope we've seen this ship before
        """
        # Keep the outgoing ship's fuel level for plotting from it later
        if self.ship: self.save_ship(self.ship)

        ship = self.load_ship(ship_id)
        if not ship or not ship.id or ship.base_mass == 0.0:
            Debug.logger.info(f"ShipID {ship_id} not found (or corrupt) in shipyard")
            self.ship_id = ""
            self.ship = None
            return

        self.ship = ship
        self.ship_id = str(ship.id)

        # Re-add so keys are in reverse order
        if ship.id in self.shiplist:
            del self.shiplist[ship.id]
        self.shiplist[ship.id] = ship.name
        self._label_ships()

        # Context.ui may be None in headless/test environments; guard the call.
        if getattr(Context, 'ui', None) is None or not hasattr(Context.ui, 'switch_ship'):
            return

        Context.ui.switch_ship(ship)


    def add_loadout(self, entry:dict) -> None:
        """ Save ship details on loadout event and maybe update the UI """
        ship:Ship = Ship(entry)
        if not ship.id:
            Debug.logger.debug(f"Ship {ship.name} has no id yet, not adding loadout")
            return
        if ship.base_mass == 0.0:
            Debug.logger.error(f"Ship {ship.name} has no base mass, cannot add loadout")
            return

        # The game sends the loadout of the ship we're in far more often than it's refitted: keep the one we have unless
        # its fit changed
        if self.ship and ship.id == self.ship.id == self.ship_id and ship.fit() == self.ship.fit():
            Debug.logger.debug(f"Loadout of {ship.name} unchanged")
            return

        if self.ship and ship.id == self.ship.id: ship.fuel = self.ship.fuel
        saved:Ship|None = self.load_ship(ship.id)
        if saved: ship.plan = saved.plan
        self.save_ship(ship)

        # The ship we're in was refitted: use its new loadout from now on, or the old one gets saved back over it
        if ship.id == self.ship_id:
            self.ship = ship
            self.shiplist[ship.id] = ship.name
            self._label_ships()
            if getattr(Context, 'ui', None) is not None and hasattr(Context.ui, 'switch_ship'):
                Context.ui.switch_ship(ship)
            return

        # If we always get a swap_ship() when switching this will be redundant.
        self.swap_ship(ship.id)


    def engineer_craft(self, entry:dict) -> None:
        """ Update the module just engineered, as the game may not send a new loadout until later """
        if not self.ship: return
        keys:tuple = ('Engineer', 'EngineerID', 'BlueprintID', 'BlueprintName', 'Level', 'Quality', 'ExperimentalEffect',
                      'ExperimentalEffect_Localised', 'Modifiers')
        done:dict = {'Engineering': {k: entry[k] for k in keys if k in entry}}
        fitted:tuple = (entry['Slot'], entry['Module'].lower())
        modules:list = [{**m, **done} if (m['Slot'], m['Item'].lower()) == fitted else m for m in self.ship.loadout.get('Modules', [])]
        self.add_loadout({**self.ship.loadout, 'event': 'Loadout', 'Modules': modules})


    def engineer_progress(self, entry:dict) -> None:
        """ Note each engineer's progress, from the full list at login or a single change """
        for e in entry.get('Engineers', [entry]):
            if 'Engineer' in e: self.engineers[e['Engineer']] = e.get('Progress', '')


    def jumped(self, system:str, entry:dict) -> None:
        """ Called after a jump in order to update the route, the UI etc."""

        if self.ship and 'FuelLevel' in entry: self.ship.fuel = entry['FuelLevel']
        if Context.route.route == [] or Context.route.fleetcarrier == True: return
        Context.route.record_jump(entry.get('StarSystem', system), entry.get('JumpDist', 0))

        # End of the line?
        if Context.router.system == Context.route.destination():
            self._store_history()

        # Refresh even when the offset doesn't move, so the waypoint shown is always the one a copy puts in the clipboard
        Context.route.update_route(0, entry.get('StarSystem', system))
        Debug.logger.debug(f"Updating route {system} {Context.route.get_waypoint()}")
        Context.ui.update_progress()
        Context.overlay.update_overlays()


    def update_route(self, i:int, copy:bool = False) -> None:
        """
        Called to move forward or backward along the route 1 == forward, -1 == back.
        Copy is for the in-game commands, which put the new waypoint in the clipboard as a jump does.
        """
        Context.route.update_route(i)
        Context.ui.update_progress()
        Context.overlay.update_overlays()
        if copy and getattr(Context.prefs, 'copy_on', COPY_JUMP) & COPY_JUMP: self.copy_next()


    def copy_next(self, here:str|None = None) -> None:
        """ Copy the next system to jump to from here, by default the current system; nothing at the route's end """
        system:str = Context.route.next_jump(here or self.system or None)
        if system and Context.ui.parent: copy_to_clipboard(Context.ui.parent, system)


    @catch_exceptions
    def carrier_event(self, entry:dict) -> None:
        """ Note carrier jumps for a cooldown notification """
        #if Context.route.route == [] or Context.route.fleetcarrier == False: return

        match entry.get('event'):
            case 'CarrierJumpRequest': # if entry.get('SystemName', '') == Context.route.next_stop():
                self.carrier_id = entry.get('CarrierID', '')
                self.carrier_state = CarrierStates.Jumping
                self.carrier_dest:str = entry.get('SystemName', '')
                end:datetime = datetime.fromisoformat(entry.get("DepartureTime", ''))
                self.carrier_departure = end

                Context.overlay.display_carrier(entry.get('CarrierType', ''), end, self.carrier_dest)
                rem:timedelta = end - datetime.now(tz=end.tzinfo)
                Context.ui.frame.after((rem.seconds + 2) * 1000, self.jump_complete)

            case 'CarrierJumpCancelled' if self.carrier_id == entry.get('CarrierID', ''):
                self.carrier_state = CarrierStates.Cooldown
                Context.overlay.display_carrier('Cooldown', 60)
                Context.ui.frame.after(60000, self.cooldown_complete)
                api.emit_event(carrier=True, clear=True)

            case 'CarrierLocation' if self.carrier_state == CarrierStates.Jumping and self.carrier_id == entry.get('CarrierID', ''):
                if self.carrier_departure == None: return

                end:datetime =  self.carrier_departure
                delta:timedelta = end - datetime.now(tz=end.tzinfo) + \
                    (timedelta(minutes=1, seconds=300 - end.second) if end.second >= 30 else timedelta(seconds=300 - end.second))

                self.carrier_location = entry.get('StarSystem', '')
                if Context.route.fleetcarrier == True:
                    Context.route.update_route(0, self.carrier_location)
                    Context.route.record_jump(entry.get('StarSystem', self.carrier_location), Context.route.dist_to_prev())
                    Context.ui.update_progress()

                if delta.total_seconds() < 0:
                    self.carrier_state = CarrierStates.Idle
                    return

                self.carrier_state = CarrierStates.Cooldown
                Context.ui.frame.after(delta.microseconds, self.cooldown_complete)
                Context.overlay.display_carrier('Cooldown', delta.seconds)

            case 'CarrierLocation' if self.carrier_id == entry.get('CarrierID', ''):
                self.carrier_location = entry.get('StarSystem', '')

            case 'CarrierStats':
                self.carrier_id = self.carrier_id or entry.get('CarrierID', '')
                if 'FleetCarrier' not in self.route_params: self.route_params['FleetCarrier'] = {}
                usage:dict = entry.get('SpaceUsage', {})
                self.route_params['FleetCarrier']['capacity_used'] = usage.get('Crew', 0) + usage.get('Cargo', 0) + \
                                                                    usage.get('ShipPacks', 0) + usage.get('ModulePacks', 0)

    @catch_exceptions
    def fuel_event(self, fuel:float) -> None:
        """
        Note the fuel level Status.json reports. Refuelling and scooping change it there, as the journal has no event
        for them all; filling the tanks, or no longer having them full, shows or hides the refuel notification.
        """
        if self.ship is None: return
        was:bool = self.ship.fuel_full
        self.ship.fuel = fuel
        if self.ship.fuel_full != was and Context.route.jumps_remaining() > 0:
            Context.ui.update_progress()
            Context.overlay.update_overlays()


    def jump_complete(self) -> None:
        """ If we didn't get a notification of the carrier jump completion complete it """
        if self.carrier_state != CarrierStates.Jumping: return

        self.carrier_location = self.carrier_destination
        if Context.route.fleetcarrier == True:
            Context.route.update_route(0, self.carrier_location)
            Context.ui.update_progress()
        self.carrier_state = CarrierStates.Cooldown
        Context.ui.frame.after(300000, self.cooldown_complete)
        Context.overlay.display_carrier('Cooldown', 300)


    def cooldown_complete(self) -> None:
        """ Show an informational messagebox indicating a carrier cooldown has completed """
        self.carrier_state = CarrierStates.Idle
        self.carrier_departure = None
        Context.ui.cooldown_complete()


    def _store_history(self) -> None:
        """ Upon route completion store src, dest and ship data """
        if self.dest != '' and self.dest not in self.history:
            self.history.insert(0, self.dest)
        if self.src != '' and self.src:
            self.history.insert(0, self.src)
        if "" in self.history:
            self.history.remove("")
        self.history = list(dict.fromkeys(self.history))[:10] # Keep only last 10 unique entries


    def plot_route(self, type:str, params:dict) -> bool:
        """ Initiate Spansh route plotting """

        spec = PLOTTER_SPECS.get(type)
        if spec is None:
            Debug.logger.error(f"Unknown route type {type}")
            return False

        self.src = params[spec.src_key]
        self.dest = params.get(spec.dest_key, '')
        self.route_params[type] = params

        self.last_plot = type
        self._store_history()

        Debug.logger.info(f"Plotting route {type} {spec.url} {params}")
        # Numbered here rather than in the worker, so a plot cancelled or replaced while it waits on the network
        # can't take the next one's place, nor clear a cancel made before its worker started
        self.plots += 1
        self.cancel_plot = False
        Thread(target=self._plotter, args=(type, spec.url, params, self.plots), daemon=True,
               name="Neutron Dancer route plotting worker").start()
        return True


    def _stale(self, plot:int) -> bool:
        """ Whether a plot was cancelled or replaced by a newer one, or EDMC is closing: nobody waits for it any more """
        return config.shutting_down or self.cancel_plot or self.plots != plot


    def _flatten_bodies_result(self, systems:list) -> list:
        """ Flatten Spansh's nested result """
        rows:list = []
        for system in systems:
            bodies:list = system.get('bodies', [])
            if bodies == []:
                rows.append({
                    'system': system.get('name', ''), 'jumps': system.get('jumps', 0),
                    'body_name': '', 'subtype': '', 'is_terraformable': False,
                    'distance_to_arrival': 0, 'estimated_scan_value': 0,
                    'estimated_mapping_value': 0, 'species': '', 'landmark_value': 0
                })
            for body in bodies:
                row:dict = {
                    'system': system.get('name', ''), 'jumps': system.get('jumps', 0),
                    'body_name': body.get('name', ''), 'subtype': body.get('subtype', ''),
                    'is_terraformable': body.get('is_terraformable', False),
                    'distance_to_arrival': body.get('distance_to_arrival', 0),
                    'estimated_scan_value': body.get('estimated_scan_value', 0),
                    'estimated_mapping_value': body.get('estimated_mapping_value', 0)
                }
                landmarks:list = body.get('landmarks', [])
                if landmarks:
                    top:dict = max(landmarks, key=lambda l: l.get('value', 0))
                    row['species'] = top.get('subtype', '')
                    row['landmark_value'] = body.get('landmark_value', 0)
                rows.append(row)
        return rows


    def _flatten_trade_result(self, hops:list) -> list:
        """ Flatten Spansh's trade route """
        rows:list = []
        for hop in hops:
            dest:dict = hop.get('destination', {})
            for commodity in hop.get('commodities', []):
                rows.append({
                    'system': dest.get('system', ''), 'station': dest.get('station', ''),
                    'distance': hop.get('distance', 0),
                    'commodity': commodity.get('name', ''), 'amount': commodity.get('amount', 0),
                    'profit': commodity.get('profit', 0), 'total_profit': commodity.get('total_profit', 0),
                    'cumulative_profit': hop.get('cumulative_profit', 0)
                })
        return rows

    def _plotter(self, type:str, url:str, params:dict, plot:int) -> None:
        """ Async function to run the Spansh query """

        try:
            if url == INDY_ROUTE:
                resp:Response = Context.session.get(url, params=params, headers={'User-Agent': Context.plugin_useragent}, timeout=SPANSH_TIMEOUT)
                data:dict = resp.json() if resp.status_code == 200 else {}
                if self._stale(plot): return
                if not data.get('found'):
                    self.plot_error(type, params, data.get('error') or resp, plot)
                    return

                hops:list = data.get('hops', [])
                res:list = [{'system': h['name'], 'distance_jumped': h['jumpDist'], 'distance_left': h['remainingDist'],
                             'jumps': h['plainJumps'], 'neutron_star': i + 1 < len(hops) and hops[i + 1]['boosted']}
                            for i, h in enumerate(hops)]

            elif url == EDGIS_ROUTE:
                edgis:list|None = self._edgis_result(type, params, plot)
                if edgis is None: return
                res = edgis

            elif url == LOCAL_ROUTE:
                local:list|None = self._local_result(type, params, plot)
                if local is None: return
                res = local

            elif url == SPANSH_ENGINEER_ROUTE:
                body:dict = {k: params[k] for k in ('source', 'blueprints', 'engineers') if k in params}
                posted:Response = Context.session.post(url, json=body, timeout=SPANSH_TIMEOUT,
                                                       headers={'User-Agent': Context.plugin_useragent})
                spansh:list|None = self._spansh_result(type, url, params, posted, plot)
                if spansh is None: return
                res = spansh

            else:
                posted = Context.session.post(url, data=params, timeout=SPANSH_TIMEOUT,
                                              headers={'User-Agent': Context.plugin_useragent,
                                                       'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8'})
                spansh = self._spansh_result(type, url, params, posted, plot)
                if spansh is None: return
                res = spansh

            if res == []:
                Debug.logger.info(f"No results for {type}, {params}")
                self.plot_error(type, params, None, plot)
                return

            cols:list = []; hdrs:list = []; h:str; k:str
            for h in HEADERS:
                for k in res[0].keys():
                    if HEADER_MAP.get(k, '') == h:
                        hdrs.append(h)
                        cols.append(k)

            rte:list = []
            for waypoint in res:
                r:list = []
                for c in cols:
                    if re.match(r"^(\d+)$", str(waypoint.get(c, ''))):
                        r.append(round(int(waypoint.get(c, 0)), 2))
                        continue
                    if re.match(r"^\d+\.(\d+)?$", str(waypoint.get(c, ''))):
                        r.append(round(float(waypoint.get(c, 0)), 2))
                        continue
                    r.append(waypoint.get(c, ''))
                rte.append(r)

            # SystemAddress/StarPos ride along in the route response for free; StarClass is a
            # Neutron/Scoopable-flag guess, not a real spectral type, to avoid a per-system fetch.
            navroute:dict[str, dict] = {}
            for row in res:
                name:str = row.get('system') or row.get('name') or ''
                if not name: continue
                has_xyz:bool = all(k in row for k in ('x', 'y', 'z'))
                neutron:bool = row.get('has_neutron') in TRUE or row.get('neutron_star') in TRUE
                scoopable:bool = row.get('is_scoopable') in TRUE
                navroute[name] = {
                    'SystemAddress': row.get('id64'),
                    'StarPos': [row['x'], row['y'], row['z']] if has_xyz else None,
                    'StarClass': 'N' if neutron else 'M' if scoopable else '',
                }

            if self._stale(plot): return
            shipname:str = self.shiplabel(self.menu_ship) if self.menu_ship else ""
            Context.route = Route(hdrs, rte, navroute=navroute, type=type, shipname=shipname)
            Context.route.offset = 0

            # Until we're found on the new route the next waypoint is its first system
            if Context.route.fleetcarrier and self.carrier_location != '':
                Context.route.offset = -1
                Context.route.update_route(0, self.carrier_location)
            if not Context.route.fleetcarrier:
                Context.route.offset = -1
                Context.route.update_route(0, self.system)

            Context.ui.show_frame('Route')
            Context.overlay.update_overlays()
            self.save()

            # Signal API users that a route has been plotted
            api.emit_event(type == "FleetCarrier")

        except Exception as e:
            Debug.logger.error(f"Failed to plot route {type}, {params}\nexception info:", exc_info=e)
            self.plot_error(type, params, None, plot)


    def _coords(self, name:str) -> tuple|None:
        """ Spansh's exact name, coordinates and id64 for a system, or None if it isn't found """
        if name.casefold() == self.system.casefold() and self.star_pos: return self.system, self.star_pos, self.address
        resp:Response = Context.session.get(SPANSH_SEARCH_SYSTEMS, params={'q': name}, headers={'User-Agent': Context.plugin_useragent},
                                            timeout=SPANSH_TIMEOUT)
        hits:list = resp.json().get('results', []) if resp.status_code == 200 else []
        hit:dict|None = next((h for h in hits if h.get('name', '').casefold() == name.casefold()), None)
        return (hit['name'], (hit['x'], hit['y'], hit['z']), hit.get('id64')) if hit else None


    def _edgis_result(self, which:str, params:dict, plot:int) -> list|None:
        """ Plot with EDGIS in one request, as rows of every jump after the source's; None once an error is shown """
        body:dict = {'from': params['from'], 'to': params['to'], 'range': float(params['range']),
                     'supercharge': params.get('supercharge', 4), 'cargo': params.get('cargo', 0)}
        ship:Ship|None = self.load_ship(params['ship']) if params.get('ship') and params.get('fuel', True) else None
        if ship and ship.loadout:
            # With a loadout EDGIS gives each jump's fuel, and adds the scoop stops the route needs
            body['loadout'] = json.dumps([{'header': {'appName': Context.plugin_title, 'appVersion': str(Context.plugin_version)},
                                           'data': self._edgis_loadout(ship.loadout)}])

        resp:Response = Context.session.post(EDGIS_ROUTE, json=body, headers={'User-Agent': Context.plugin_useragent},
                                             timeout=EDGIS_TIMEOUT)
        if self._stale(plot): return None
        data:dict = resp.json() if resp.status_code == 200 else {}
        jumps:list = data.get('jumps') or []
        if jumps == []:
            self.plot_error(which, params, self._edgis_error(resp), plot)
            return None
        fuel:dict = data.get('fuel') or {}
        # EDGIS counts refuels at scoopable stars as safe even for a ship that can't scoop
        scoopless:bool = fuel.get('has_scoop') is False and bool(fuel.get('refuels'))
        if fuel.get('stranded') or fuel.get('over_range') or fuel.get('safe') is False or scoopless:
            Debug.logger.warning(f"EDGIS route strands the ship: {fuel}")
            self.plot_error(which, params, self._edgis_unsafe(fuel, jumps), plot)
            return None

        src:dict = data.get('source_coords') or {}
        rows:list = [{'system': data.get('source') or params['from'], 'distance_jumped': 0,
                      'distance_left': data.get('straight_line_ly', 0), 'jumps': 0, 'id64': data.get('source_id64'),
                      **({k: src[k] for k in ('x', 'y', 'z')} if all(k in src for k in ('x', 'y', 'z')) else {})}]
        if fuel: rows[0].update({'fuel_in_tank': fuel.get('tank_size', 0), 'fuel_used': 0, 'must_refuel': False})

        for j in jumps:
            row:dict = {'system': j.get('system') or '', 'distance_jumped': j.get('distance_jumped', 0),
                        'distance_left': j.get('distance_left', 0), 'jumps': 1, 'id64': j.get('id64'),
                        'x': j.get('x'), 'y': j.get('y'), 'z': j.get('z')}
            if fuel:
                row.update({'fuel_in_tank': j.get('fuel_in_tank') or 0, 'fuel_used': j.get('fuel_used') or 0,
                            'must_refuel': bool(j.get('must_refuel'))})
            rows.append(row)

        # A row is a neutron when the jump leaving it is supercharged, as for Indy's routes
        for i, row in enumerate(rows):
            row['neutron_star'] = i < len(jumps) and jumps[i].get('type') == 'boost'
        return rows


    def _edgis_loadout(self, loadout:dict) -> dict:
        """
        The part of a loadout EDGIS's fuel check needs: the hull, masses, tanks and the modules with their engineering.
        Not the ship's name, ident or values, nor the modules' health and ammunition.
        """
        ship:dict = {k: loadout[k] for k in ('event', 'Ship', 'UnladenMass', 'CargoCapacity', 'MaxJumpRange', 'FuelCapacity')
                     if k in loadout}
        ship['Modules'] = [{k: m[k] for k in ('Slot', 'Item', 'On', 'Engineering') if k in m} for m in loadout.get('Modules', [])]
        return ship


    def _edgis_unsafe(self, fuel:dict, jumps:list) -> str:
        """ Why EDGIS's route isn't safe to fly: the ship runs dry, a jump is beyond its range, or it can't scoop """
        if not fuel.get('stranded') and not fuel.get('over_range') and fuel.get('safe') is not False:
            return errs['edgis_no_scoop'].format(n=fuel.get('refuels'))

        over:bool = bool(fuel.get('over_range')) and not fuel.get('stranded')
        at = fuel.get('over_range_at' if over else 'stranded_at')
        # EDGIS gives the jump's number in the route rather than its system
        if isinstance(at, int) and not isinstance(at, bool) and 0 <= at < len(jumps): at = jumps[at].get('system')
        name = (at.get('system') or at.get('name')) if isinstance(at, dict) else at if isinstance(at, str) else None
        return errs['edgis_over_range' if over else 'edgis_stranded'].format(at=f" at {name}" if name else "")


    def _edgis_error(self, resp:Response) -> str|Response:
        """ EDGIS's own message for a failed plot, else the response for a generic one """
        try:
            detail = resp.json().get('detail')
        except Exception:
            return resp
        if isinstance(detail, str) and detail: return detail
        if isinstance(detail, list) and detail:
            return '; '.join(str(d.get('msg', d)) if isinstance(d, dict) else str(d) for d in detail)
        return resp


    @catch_exceptions
    def load_local(self) -> Planner|None:
        """ Load the local indexes once, whether for a preload or a plot; None if they aren't available """
        with self.local_lock:
            if self.local is not None or not Context.localdata.ready(): return self.local

            # Weekly add-ons carry neutrons and fuel stars found since the last full rebuild
            folder:Path = Path(Context.plugin_dir) / DATA_DIR
            idx:dict = {}
            for kind in ('neutron', 'kgbfoam'):
                idx[kind] = Index.load(folder / kind)
                if (folder / f'{kind}_add' / 'meta.json').exists(): idx[kind] = Combined(idx[kind], Index.load(folder / f'{kind}_add'))
            self.local = Planner(idx['neutron'], idx['kgbfoam'])
            return self.local


    def _local_result(self, which:str, params:dict, plot:int) -> list|None:
        """ Plot from the local indexes with the selected ship, as Spansh-style rows; None once an error is shown """
        ship:Ship|None = self.load_ship(params.get('ship', ''))
        if ship is None:
            self.plot_error(which, params, 'ship_not_found', plot)
            return None
        if params['reserve_size'] > ship.tank_size - ship.max_fuel_per_jump:
            self.plot_error(which, params, 'reserve_too_big', plot)
            return None

        planner:Planner|None = self.load_local()
        if planner is None:
            self.plot_error(which, params, 'no_local_data', plot)
            return None

        src:tuple|None = self._coords(params['from'])
        dest:tuple|None = self._coords(params['to'])
        if src is None or dest is None:
            self.plot_error(which, params, 'no_system_id', plot)
            return None

        if self._stale(plot): return None

        try:
            with self.plot_lock:
                steps:list = planner.plot(ship, src[1], dest[1], params['fuel'], params['cargo'], params['reserve_size'],
                                          lambda: self._stale(plot))
        except Cancelled:
            return None

        if steps and steps[-1].kind == 'fail':
            self.plot_error(which, params, f"Local route stopped after {len(steps) - 1} jumps: {steps[-1].name}", plot)
            return None

        # Spansh flags a neutron on the system you boost from, which is the one before each boosted jump.
        # x, y, z and id64 give each star's StarPos and SystemAddress to API users, as Spansh's own rows do.
        x, y, z = src[1]
        rows:list = [{'system': src[0], 'distance_jumped': 0, 'jumps': 0, 'distance_left': round(math.dist(src[1], dest[1]), 2),
                      'neutron_star': bool(steps) and steps[0].kind == 'boost', 'is_scoopable': False, 'must_refuel': False,
                      'fuel_in_tank': round(params['fuel'], 2), 'x': x, 'y': y, 'z': z, 'id64': src[2]}]
        for i, s in enumerate(steps):
            x, y, z = s.pos
            rows.append({'system': dest[0] if s.name == '<dest>' else s.name, 'distance_jumped': round(s.dist, 2), 'jumps': 1,
                         'distance_left': round(math.dist(s.pos, dest[1]), 2),
                         'neutron_star': i + 1 < len(steps) and steps[i + 1].kind == 'boost',
                         'is_scoopable': s.scoop, 'must_refuel': s.refuel, 'fuel_in_tank': round(s.fuel, 2), 'x': x, 'y': y, 'z': z,
                         'id64': dest[2] if s.name == '<dest>' else s.id64})
        return rows


    def _spansh_result(self, which:str, url:str, params:dict, results:Response, plot:int) -> list|None:
        """ Poll the Spansh job a route request queued, then flatten its result; None on failure or cancel """
        if results.status_code != 202:
            self.plot_error(which, params, results, plot)
            return None

        # max_time is how long Spansh may search once the job starts; it may wait in Spansh's queue before that
        job:str = json.loads(results.content)["job"]
        deadline:float = time() + int(params.get('max_time', 20)) + QUEUE_TIME
        while True:
            if self._stale(plot): return None
            route_response:Response = Context.session.get(f"{SPANSH_RESULTS}/{job}", headers={'User-Agent': Context.plugin_useragent},
                                                          timeout=SPANSH_TIMEOUT)
            if route_response.status_code != 202 or time() > deadline: break
            sleep(1)

        if self._stale(plot): return None
        if route_response.status_code != 200:
            Debug.logger.debug(f"Spansh job {job} ended with status code {route_response.status_code}")
            self.plot_error(which, params, 'plot_timeout' if route_response.status_code == 202 else route_response, plot)
            return None

        raw_result = json.loads(route_response.content)["result"]
        if url in (SPANSH_RICHES_ROUTE, SPANSH_EXOBIOLOGY_ROUTE):
            # Every "systems containing bodies" route (Road to Riches and its body_types-filtered
            # variants, plus Exobiology) returns this same nested shape.
            return self._flatten_bodies_result(raw_result)

        if url == SPANSH_TRADE_ROUTE:
            return self._flatten_trade_result(raw_result)

        if url == SPANSH_ENGINEER_ROUTE:
            rows:list = []
            for j in raw_result.get('jumps', []):
                mods:dict = {}
                for b in j.get('blueprints', []):
                    mods.setdefault(b['module_name'], []).append(f"G{b['grade']} {trim_name(b['module_name'], b['name'])}")
                for e in j.get('effects', []): mods.setdefault(e['module_name'], []).append(trim_name(e['module_name'], e['name']))
                rows.append({'system': j['system'], 'engineer': j.get('engineer', ''),
                             'engineering': '; '.join(f"{m}: {' + '.join(v)}" for m, v in mods.items()),
                             'distance': j.get('distance', 0), 'x': j.get('x'), 'y': j.get('y'), 'z': j.get('z'), 'id64': j.get('id64')})
            return rows

        if url == SPANSH_FLEETCARRIER_ROUTE:
            # distance == 0 marks bookkeeping rows -- the initial source, and each
            # requested stop's leg-restart duplicate -- not real jumps. Every other row,
            # including every intermediate hop of a long single-leg route, is a real jump.
            return [j for j in raw_result.get('jumps', []) if j.get('distance', 0) != 0]

        return raw_result.get('jumps', raw_result.get('system_jumps', []))

    @catch_exceptions
    def plot_error(self, which:str, params:dict, response:Response|str|None, plot:int|None = None) -> None:
        """ Parse the response from Spansh on a failed route query; a plot cancelled or replaced shows nothing """

        Debug.logger.info(f"Plot error: {which}, {params}\n{response}")
        if plot is not None and self._stale(plot): return
        err = errs["plot_error"] # Generic error
        if response is None:
            err = errs["no_response"]
        if isinstance(response, str):
            err = errs.get(response, response)
        if isinstance(response, Response) and response.status_code in (400, 500):
            err = str(response.status_code)
            # A proxy in front of the server answers with an HTML page, and the spinner mustn't stay for it
            try:
                detail = json.loads(response.content).get('error') if response.content else None
            except (ValueError, AttributeError):
                detail = None
            if detail:
                Debug.logger.info(f"Server response: {detail}")
                err = str(detail)

        Context.ui.show_frame(Context.router.last_plot) # Return to the plot gui
        Context.ui.show_error(err)

    def clear_route(self) -> None:
        """ Clear the current route """
        Context.route = Route([], [], -1)
        if Context.spansh is not None:
            Context.spansh.clear()
        if Context.overlay:
            Context.overlay.update_overlays()
        api.emit_event(False, clear=True)
        self.save()

    @catch_exceptions
    def import_route(self, filename:str = '') -> bool:
        """ Load a route from a CSV """
        try:
            Debug.logger.info("Importing route")
            if Context.csv == None or Context.csv.read(filename) == False:
                Debug.logger.info(f"Failed to load route")
                Context.ui.show_error(errs['no_filename'] if not Context.csv else Context.csv.error)
                return False

            Context.route = Route(Context.csv.headers, Context.csv.route, navroute=Context.csv.navroute)
            self.src = Context.route.source()
            self.dest = Context.route.destination()

            Context.route.update_route(0, self.system)
            Context.overlay.update_overlays()
            Context.overlay.show_frame('Default')
            api.emit_event(Context.route.fleetcarrier)
            return True

        except Exception as e:
            Debug.logger.error("Failed to load route:", exc_info=e)
            Context.ui.show_error(errs['parse_error'])
            return False


    def export_route(self) -> bool:
        """ Save a route to a CSV file """
        try:
            if Context.csv == None or Context.csv.write(Context.route) == False:
                Debug.logger.error(f"Failed to save route")
                Context.ui.show_error(errs['no_filename'])
                return False
            return True

        except Exception as e:
            Debug.logger.error("Failed to save route:", exc_info=e)
            Context.ui.show_error(errs['export_error'])
            return False


    def _get_module_data(self) -> None:
        """ Download module data from Coriolis """
        try:
            modules:list = []
            for key, url  in {"fsd": f"{GH_MODULES}/standard/frame_shift_drive.json",
                              "gfsb": f"{GH_MODULES}/internal/guardian_fsd_booster.json",
                              "ft": f"{GH_MODULES}/standard/fuel_tank.json"}.items():
                r:Response = Context.session.get(url, headers={'User-Agent': Context.plugin_useragent}, timeout=10)
                if r.status_code != 200:
                    Debug.logger.info(f"Could not download FSD data (status code {r.status_code}): {r.text}")
                    return

                data:dict = json.loads(r.content)
                if data.get(key, []) == []:
                    Debug.logger.error(f"No {key} found {json.loads(r.content)} {r.content}")
                    return
                modules = modules + data.get(key, [])

            Context.modules = modules
            Debug.logger.debug(f"Downloaded {len(Context.modules)} FSD entries from Coriolis")

            dir:Path = Path(Context.plugin_dir) / DATA_DIR
            dir.mkdir(parents=True, exist_ok=True)
            file:Path = Path(Context.plugin_dir) / DATA_DIR / 'module_data.json'

            save_json(file, Context.modules)

        except Exception as e:
            Debug.logger.error("Failed to download FSD data, exception info:", exc_info=e)


    @catch_exceptions
    def load_ship(self, which:str = "") -> Ship|None:
        """ Load a ship """
        if which == self.ship_id and self.ship: return self.ship
        if which in self.shiplist.values(): which = self.shipid(which)

        file:Path = self._ship_file(which)
        if file.exists():
            with open(file) as json_file:
                return Ship(json.load(json_file))


    @catch_exceptions
    def save_ship(self, ship:Ship) -> None:
        """ Save a ship's loadout and engineering plan """
        save_json(self._ship_file(ship.id), ship.as_dict(), indent=4)


    def _ship_file(self, ship_id:str) -> Path:
        """ Where a ship's details are saved """
        dir:Path = Path(Context.plugin_dir) / DATA_DIR / SHIP_DIR
        dir.mkdir(parents=True, exist_ok=True)
        return dir / f"{ship_id}.json"


    @catch_exceptions
    def _load(self) -> None:
        """ Load state from files """

        # Get the FSD data from Coriolis' github repo
        Context.modules = []
        file = Path(Context.plugin_dir) / DATA_DIR / 'module_data.json'
        if file.exists():
            with open(file) as json_file:
                Context.modules = json.load(json_file)
                Debug.logger.debug(f"Loaded {len(Context.modules)} modules from local file")

        # We need this so do it synchronously
        if Context.modules == []:
            self._get_module_data()

        if not file.exists() or file.stat().st_mtime < time() - 86400:
            Debug.logger.debug("Module data is more than a day old, downloading fresh data")
            thread:Thread = Thread(target=self._get_module_data, args=[], name="Neutron Dancer FSD data downloader")
            thread.start()

        file:Path = Path(Context.plugin_dir) / DATA_DIR / 'route.json'
        if file.exists():
            with open(file) as json_file:
                self._from_dict(json.load(json_file))

        # Clean up the shiplist of any ships that no longer have a saved file
        for ship_id in self.shiplist.keys():
            f:Path = Path(Context.plugin_dir) / DATA_DIR / SHIP_DIR / f"{ship_id}.json"
            if not f.exists():
                self.shiplist.pop(ship_id)

    @catch_exceptions
    def save(self) -> None:
        """ Save state to file """
        if self.ship: self.save_ship(self.ship)

        dir:Path = Path(Context.plugin_dir) / DATA_DIR
        dir.mkdir(parents=True, exist_ok=True)
        file:Path = dir / 'route.json'
        save_json(file, self._as_dict(), indent=4)


    def _as_dict(self) -> dict:
        """ Return a Dictionary representation of our data, suitable for serializing """

        save:dict = {k: getattr(self, k, v) for k, v in SAVE_VARS.items()}
        save['carrier_state'] = self.carrier_state.name # Need to convert to
        save['carrier_departure'] = self.carrier_departure.isoformat() if self.carrier_departure else None
        save['ship'] = self.ship.as_dict() if self.ship else {}
        save['menu_ship'] = self.menu_ship.as_dict() if self.menu_ship else {}
        if Context.route != None:
            save['route'] = Context.route.as_dict()
        return save

    def _from_dict(self, data:dict) -> None:
        """ Populate our data from a Dictionary that has been deserialized """

        if 'carrier_state' in data and isinstance(data['carrier_state'], str):
            data['carrier_state'] = CarrierStates[data['carrier_state']]
        # Migration, remove later: older saves wrote the departure under a mistyped key
        departure:str|None = data.get('carrier_departure') or data.get('self.carrier_departure')
        self.carrier_departure = datetime.fromisoformat(departure) if departure else None
        [setattr(self, k, data.get(k, v)) for k, v in SAVE_VARS.items()]

        r = data.get('route', ([], [], -1, {}))
        (hdrs, route, offset) = r[0:3]
        navroute:dict = r[3] if len(r) > 3 else {}
        type:str = r[4] if len(r) > 4 else "Unknown"
        shipname:str = r[5] if len(r) > 5 else ""
        Context.route = Route(hdrs, route, offset, navroute, type, shipname)

        self.ship = Ship(data.get('ship', {}))
        self.menu_ship = Ship(data['menu_ship']) if data.get('menu_ship') else None

        # Migration, remove later: plans used to be kept here rather than with each ship
        for ship_id, plan in data.get('plans', {}).items():
            saved:Ship|None = self.load_ship(ship_id)
            if not plan or not saved or saved.plan: continue
            saved.plan = plan
            self.save_ship(saved)
        ships = {k: Ship(data) for k, data in data.get('ships', {}).items()}

        # Migrate
        if data.get('neutron_params'):
            self.route_params['Neutron'] = data.get('neutron_params', {})
            self.route_params['Galaxy'] = data.get('galaxy_params', {})
            self.save()

        if isinstance(self.shiplist, list):
            Debug.logger.info(f"Migrating save data to new structure")
            self.shiplist = {}
            for ship in ships.values(): self.shiplist[ship.id] = ship.name
            [self.save_ship(ship) for ship in ships.values()]
            self.save()
        self._label_ships()
