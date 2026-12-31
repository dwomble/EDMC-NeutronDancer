from enum import Enum, auto
from config import config  # type: ignore

# Project information
TITLE="Navl's Neutron Dancer"
NAME="NeutronDancer"
GH_USER="dwomble"
GH_PROJECT="EDMC-NeutronDancer"
GH_MAIN="master"
LOCAL_TAG:str = "star-data"  # release tag prefix for the local router's indexes, followed by -v<index format version>

# Check for updates at most once per day
UPDATE_CHECK_INTERVAL:int = (3600 * 24)

# Coriolis Modules GH
GH_MODULES:str = "https://raw.githubusercontent.com/Brighter-Applications/coriolis-data/master/modules"

# Spansh URLs
SPANSH_API:str = "https://spansh.co.uk/api"
SPANSH_ROUTE:str = f"{SPANSH_API}/route"
SPANSH_GALAXY_ROUTE:str = f"{SPANSH_API}/generic/route"
SPANSH_RICHES_ROUTE:str = f"{SPANSH_API}/riches/route"
SPANSH_EXOBIOLOGY_ROUTE:str = f"{SPANSH_API}/exobiology/route"
SPANSH_TRADE_ROUTE:str = f"{SPANSH_API}/trade/route"
SPANSH_TOURIST_ROUTE:str = f"{SPANSH_API}/tourist/route"
SPANSH_FLEETCARRIER_ROUTE:str = f"{SPANSH_API}/fleetcarrier/route"
SPANSH_ENGINEER_ROUTE:str = f"{SPANSH_API}/engineer/route"
SPANSH_ENGINEER_BLUEPRINTS:str = f"{SPANSH_API}/engineer/blueprints"
CORIOLIS_DATA:str = "https://raw.githubusercontent.com/Brighter-Applications/coriolis-data/master/modifications"
SPANSH_RESULTS:str = f"{SPANSH_API}/results"
SPANSH_SYSTEMS:str = f"{SPANSH_API}/systems"
SPANSH_STATIONS_NAME:str = f"{SPANSH_API}/stations"  # station name typeahead; results include system_id64
SPANSH_SYSTEM:str = f"{SPANSH_API}/system"  # /{id64} -> full system record, used to resolve a station's system name
SPANSH_SEARCH_SYSTEMS:str = f"{SPANSH_API}/search/systems"  # richer system search; results include id64, needed by Fleet Carrier
SPANSH_TIMEOUT:int = 30

LOCAL_ROUTE:str = "local"  # route type plotted from the data folder's indexes instead of a web API

INDY_API:str = "https://neutron.indyhost.org/api"
INDY_ROUTE:str = f"{INDY_API}/route"
INDY_SEARCH:str = f"{INDY_API}/search"

# EDGIS, the Elite Dangerous Galactic Information System: a neutron route in one request, no job to poll
EDGIS_API:str = "https://edgis.elitedangereuse.fr"
EDGIS_ROUTE:str = f"{EDGIS_API}/route"
EDGIS_AUTOCOMPLETE:str = f"{EDGIS_API}/systems/autocomplete"
EDGIS_TIMEOUT:int = 180  # Sol to Colonia takes 5 to 15 s to solve, the far side of the galaxy longer

# Directory we store our save data in
DATA_DIR = 'data'
SHIP_DIR = 'ships'
ASSET_DIR = 'assets'
ROUTE_DIR = 'routes'

FLEET_CARRIER_STATS:dict = {'fleet': {'capacity': 25000, 'mass': 25000}, 'squadron': {'capacity': 60000, 'mass': 15000}}

# Font info
FONT:tuple = ("Helvetica", 9, "normal")
BOLD:tuple = ("Helvetica", 9, "bold")

# Map from returned data to our header names
HEADER_MAP:dict = {"system": "System Name", "name": "System Name",
                   "distance_jumped": "Distance Jumped", "distance": "Distance",
                   "distance_left": "Distance Rem", "distance_to_destination": "Dist Rem",
                    "fuel_in_tank": "Fuel Left", "fuel_used": "Fuel Used", "must_refuel": "Refuel",
                    "jumps": "Jumps", "neutron_star": "Neutron", "has_neutron": "Neutron", "is_scoopable": "Scoopable",
                    "body_name": "Body", "subtype": "Body Type", "is_terraformable": "Is Terra",
                    "distance_to_arrival": "Dist To Arrival", "estimated_scan_value": "Est Scan Value",
                    "estimated_mapping_value": "Est Mapping Value",
                    "species": "Species", "landmark_value": "Value",
                    "station": "Station Name", "commodity": "Commodity", "amount": "Amount",
                    "profit": "Profit", "total_profit": "Total Profit", "cumulative_profit": "Cumulative Profit",
                    "has_icy_ring": "Icy Ring", "is_system_pristine": "Pristine", "must_restock": "Restock Tritium",
                    "engineer": "Engineer", "engineering": "Engineering",
                    }

# Headers that we accept
HEADERS:list = ["System Name", "Station Name", "Engineer", "Engineering", "Jumps", "Jumps Rem", "Waypoints", "Waypoints Rem", "Neutron",
                "Body", "Body Type", "Is Terra", "Species", "Value", "Commodity", "Amount",
                "Profit", "Total Profit", "Cumulative Profit", "Dist To Arrival", "Est Scan Value",
                "Est Mapping Value", "Distance", "Distance Jumped", "Distance Rem", "Distance Remaining",
                "Fuel Left", "Fuel Used", "Refuel", "Scoopable", "Neutron Star", "Icy Ring", "Pristine", "Restock Tritium"]

# Formatting info for each header
HEADER_TYPES:dict = {"System Name": ["str", ""],
                    "Station Name": ["str", ""],
                    "Engineer": ["str", ""],
                    "Engineering": ["str", ""],
                    "Commodity": ["str", ""],
                    "Amount": ["int", "", " t"],
                    "Profit": ["float", "", " Cr"],
                    "Total Profit": ["float", "", " Cr"],
                    "Cumulative Profit": ["float", "", " Cr"],
                    "Jumps": ["int", ""],
                    "Jumps Rem": ["int", ""],
                    "Waypoints": ["int", ""],
                    "Waypoints Rem": ["int", ""],
                    "Neutron": ["bool", ""],
                    "Body Name": ["str", ""],
                    "Body Subtype": ["str", ""],
                    "Is Terra": ["bool", ""],
                    "Species": ["str", ""],
                    "Landmark Value": ["float", "", " Cr"],
                    "Dist To Arrival": ["float", "", " ls"],
                    "Est Scan Value": ["float", "", " Cr"],
                    "Est Mapping Value": ["float", "", " Cr"],
                    "Value": ["float", "", " Cr"],
                    "Distance": ["float", "", " ly"],
                    "Distance Jumped": ["float", "", " ly"],
                    "Distance Rem": ["float", "", " ly"],
                    "Distance Remaining": ["float", "", " ly"],
                    "Fuel Left": ["float", "", " t"],
                    "Fuel Used": ["float", "", " t"],
                    "Refuel": ["bool", ""],
                    "Scoopable": ["bool", ""],
                    "Neutron Star": ["bool", ""],
                    "Icy Ring": ["bool", ""],
                    "Pristine": ["bool", ""],
                    "Restock Tritium": ["bool", ""]
                }

# Different ways a file might store true/false
TRUE:list = [True, "True", "true", "YES", "Yes", "yes", 1, "1"]
FALSE:list = [False, "False", "false", "NO", "No", "no", 0, "0"]

# Cached file: (url, days before it's fetched again); Coriolis's costs rarely change
SOURCES:dict = {'engineering.json': (SPANSH_ENGINEER_BLUEPRINTS, 7), 'blueprints.json': (f"{CORIOLIS_DATA}/blueprints.json", 30),
                'specials.json': (f"{CORIOLIS_DATA}/specials.json", 30)}

# Display names for Coriolis's blueprint modifiers
EFFECTS:dict = {'ammo': 'Ammo Maximum', 'angle': 'Scan Angle', 'boot': 'Boot Time', 'brokenregen': 'Broken Regen Rate',
                'burst': 'Burst', 'burstrof': 'Burst Rate of Fire', 'cargo': 'Cargo Capacity', 'clip': 'Ammo Clip Size',
                'damage': 'Damage', 'distdraw': 'Distributor Draw', 'duration': 'Duration', 'eff': 'Efficiency',
                'engcap': 'Engines Capacity', 'engrate': 'Engines Recharge', 'explres': 'Explosive Resistance',
                'facinglimit': 'Facing Limit', 'falloff': 'Damage Falloff', 'fallofffromrange': 'Falloff From Range',
                'hullboost': 'Hull Boost', 'hullreinforcement': 'Hull Reinforcement', 'integrity': 'Integrity', 'jitter': 'Jitter',
                'kinres': 'Kinetic Resistance', 'mass': 'Mass', 'optmass': 'Optimal Mass', 'optmul': 'Optimal Multiplier',
                'pgen': 'Power Capacity', 'piercing': 'Armour Piercing', 'power': 'Power Draw', 'proberadius': 'Probe Radius',
                'protection': 'Damage Protection', 'range': 'Range', 'ranget': 'Maximum Range', 'rate': 'Rate',
                'reload': 'Reload Time', 'rof': 'Rate of Fire', 'scantime': 'Scan Time', 'shieldboost': 'Shield Boost',
                'shieldreinforcement': 'Shield Reinforcement', 'shotspeed': 'Shot Speed', 'spinup': 'Spin-up Time',
                'syscap': 'Systems Capacity', 'sysrate': 'Systems Recharge', 'thermload': 'Thermal Load',
                'thermres': 'Thermal Resistance', 'wepcap': 'Weapons Capacity', 'weprate': 'Weapons Recharge'}

# Coriolis material names whose journal names differ by more than case and spacing
MATERIALS:dict = {'Aberrant Shield Pattern Analysis': 'shieldpatternanalysis',
                  'Abnormal Compact Emissions Data': 'compactemissionsdata', 'Adaptive Encryptors Capture': 'adaptiveencryptors',
                  'Adaptive Encyptors Capture': 'adaptiveencryptors', 'Anomalous Bulk Scan Data': 'bulkscandata',
                  'Anomalous FSD Telemetry': 'fsdtelemetry', 'Atypical Disrupted Wake Echoes': 'disruptedwakeechoes',
                  'Atypical Encryption Archives': 'encryptionarchives', 'Classified Scan Databanks': 'scandatabanks',
                  'Classified Scan Fragment': 'classifiedscandata', 'Core Dynamics Composites': 'fedcorecomposites',
                  'Cracked Industrial Firmware': 'industrialfirmware', 'Datamined Wake Exceptions': 'dataminedwake',
                  'Distorted Shield Cycle Recordings': 'shieldcyclerecordings', 'Divergent Scan Data': 'encodedscandata',
                  'Eccentric Hyperspace Trajectories': 'hyperspacetrajectories',
                  'Exceptional Scrambled Emission Data': 'scrambledemissiondata', 'Flawed Focus Crystals': 'uncutfocuscrystals',
                  'Inconsistent Shield Soak Analysis': 'shieldsoakanalysis', 'Irregular Emission Data': 'archivedemissiondata',
                  'Modified Consumer Firmware': 'consumerfirmware', 'Modified Embedded Firmware': 'embeddedfirmware',
                  'Open Symmetric Keys': 'symmetrickeys', 'Peculiar Shield Frequency Data': 'shieldfrequencydata',
                  'Proprietary Composites': 'fedproprietarycomposites', 'Security Firmware Patch': 'securityfirmware',
                  'Specialised Legacy Firmware': 'legacyfirmware', 'Strange Wake Solutions': 'wakesolutions',
                  'Tagged Encryption Codes': 'encryptioncodes', 'Unexpected Emission Data': 'emissiondata',
                  'Unidentified Scan Archives': 'scanarchives', 'Untypical Shield Scans': 'shielddensityreports',
                  'Unusual Encrypted Files': 'encryptedfiles'}

# Overlay progress display default
PROGRESS_DEFAULT = "{st} refuel in {rj} jumps\n{jc} / {jt} jumps, {dc} / {dt} ly, {dr} ly remaining\n{jh} jumps/hr, {dh} ly/hr, ETA {et}"
# Bits of the copy_on option: when the next system to jump to goes in the clipboard
COPY_JUMP:int = 1
COPY_GALMAP:int = 2

class CarrierStates(Enum):
    Idle = auto()
    Jumping = auto()
    Cooldown = auto()

"""
Output strings
"""

# Headers
hdrs:dict = {
    "restock_tritium": "Restock Tritium",
    "jumps": "Jumps",
    "system_name": "System Name",
    "body_subtype": "Body Subtype",
    "body_name": "Body Name"
}

# Text labels
lbls:dict = {
    "help": "Help",
    "route": "Route",
    "plot_title": "I'm just burnin'…",
    "plotter": "Neutron Dancer v{version}",
    "no_route": "No route planned",
    "jumps_remaining": "Remaining",
    "body_count": "Bodies to scan at",
    "restock_tritium": "Time to restock Tritium",
    "source_system": "Source System",
    "dest_system": "Destination System",
    "final_dest": "Final Destination",
    "supercharge_label": "Supercharge Multiplier",
    "standard_supercharge": "Standard (x4)",
    "overcharge_supercharge": "Overcharge (x6)",
    "neutron_boost": "Neutron boosts",
    "wd_boost": "White dwarf boosts",
    "edgis_fuel": "Check fuel",
    "clear_route_yesno": "Are you sure you want to clear the current route?",
    "route_complete": "End of the road!",
    "update_available": "Version {v} will be installed on exit. Click to cancel.",
    "local_download": "Downloading local route data: {s}",
    "local_updated": "Local route data updated",
    "local_failed": "Local route data download failed, see the log",
    "jump": "jump",
    "jumps": "jumps",
    "range": "Ship Range",
    "waypoints": "waypoints",
    "distance": "distance",
    "total_distance": "Total Distance",
    "neutron_router": "Neutron Plotter",
    "galaxy_router": "Galaxy Plotter",
    "cargo": "Cargo",
    "cargo_cap": "Cargo Capacity",
    "fuel_reserve": "Fuel Reserve",
    "radius": "Search Radius",
    "max_results": "Max Systems",
    "min_landmark_value": "Min Value",
    "station": "Station",
    "starting_capital": "Start Cap",
    "max_cargo": "Max Cargo",
    "max_hops": "Max Hops",
    "max_hop_distance": "Max Dist",
    "max_distance": "Max Arrival",
    "max_price_age": "Max Age",
    "destination": "Destination",
    "via_system": "Via System",
    "add_hop": "+",
    "remove_hop": "-",
    "carrier_type": "Carrier Type",
    "fleet_carrier": "Fleet Carrier",
    "squadron_carrier": "Squadron Carrier",
    "capacity_used": "Cargo/Module Space Used",
    "requires_large_pad": "Requires Large Pad",
    "allow_prohibited": "Allow Prohibited",
    "allow_planetary": "Allow Planetary",
    "allow_player_owned": "Allow Player Owned",
    "allow_restricted_access": "Allow Restricted Access",
    "unique": "Avoid Loops",
    "permit": "Allow Permit Systems",
    "is_supercharged": "Already Supercharged",
    "use_supercharge": "Use Supercharge",
    "use_injections": "Use FSD Injections",
    "exclude_secondary": "Exclude Secondary Stars",
    "refuel_every_scoopable": "Refuel Every scoopable",
    "use_mapping_value": "Use Mapping Value",
    "avoid_thargoids": "Avoid Thargoids",
    "loop": "Loop",
    "cooldown_complete": "Carrier cooldown completed",
    "plotting": "Plotting route, please wait ...",
    "progress": "Progress",
    "speed": "Speed",
    "jumps_per_hour": " jumps/hr",
    "dist_per_hour": " ly/hr",
    "profit": "Profit",
    "scan_value": "Scan Value",
    "mapping_value": "Mapping Value",
    "landmark_value": "Landmark Value",
    "refuel": "Refuel",
    "carrier_jumping": "Carrier Jump Scheduled",
    "carrier_cooldown": "Carrier Cooldown",
    "next_refuel": "Refuel in {r} jumps",
    "refuel_now": "Refuel now!",
    "overlays": "Overlays",
    "router": "Router",
    "boxel_name": "Boxel",
    "start_num": "Start",
    "end_num": "End",
    "plan_title": "Engineering plan for {ship}",
    "plan_count": "{n} to engineer",
    "module": "Module",
    "size": "Size",
    "type": "Type",
    "current": "Current",
    "planned": "Planned",
    "hardpoint": "Hardpoint",
    "utility": "Utility",
    "core": "Core",
    "optional": "Optional",
    "blueprint": "Blueprint",
    "grade": "Grade",
    "effect": "Experimental",
    "engineers": "Possible Engineers",
    "pre_engineered": "Pre-engineered",
    "materials": "Materials",
    "cost_unknown": "Cost unknown",
    "have": "have {n}",
    "full_plan": "Full Plan",
    "effects": "Blueprint Effects",
    "description": "Experimental Description",
    "bp_and_fx": "Blueprint and Experimental",
    "unknown_count": "+ {n} with unknown costs",
    "plan_short": ", short of materials",
    "plan_ready": ", materials ready",
    "all_regions": "All regions",
    "bubble": "Bubble",
    "colonia": "Colonia"
}

# Tooltips
tts:dict = {
    "edgis_source_system": "Source System or coordinates (x, y, z)",
    "edgis_dest_system": "Destination System or coordinates (x, y, z)",
    'plot_route': "Open the route plotter",
    'cancel': "Cancel and collapse",
    'route_type': "The route type to plot",
    'neutron_plotter': "Spansh Neutron Plotter",
    'galaxy_plotter': "Spansh Exact/Galaxy Plotter",
    'help': "Help and user guide",
    'source_system': "Source system name, right click for menu",
    'dest_system': "Destination system name, right click for menu",
    "range": "Ship jump range in light years, right click for menu",
    "efficiency": "Routing efficiency (%)",
    "standard_multiplier": "Standard range increase (4x), right click for menu",
    "overcharge_multiplier": "Caspian range increase (6x), right click for menu",
    "neutron_boost": "Use neutron star supercharges",
    "wd_boost": "Use white dwarf supercharges",
    "copy_to_clipboard": "Click to copy to clipboard",
    "jump": "{j} jumps {d}remaining.",
    "waypoints": "{j} waypoints {d}remaining.",
    "speed": "{j} jumps per hour, {d} Ly/hour",
    "releasenotes": "Release notes:\n{c}",
    "select_ship": "Select ship for which to plot route",
    "edgis_ship": "Ship to plot for: its range, and its fuel when Check fuel is ticked",
    "edgis_fuel": "Send EDGIS the ship's modules, fuel and cargo so it checks every jump's fuel and adds the scoop stops the route needs. Untick it to plot without fuel, sending no loadout",
    "galaxy_options": "Galaxy plotter options (see help page for details)",
    "cargo": "Tonnes of cargo carried",
    "calc_time": "How long to spend calculating route",
    "select_algorithm": "Select routing algorithm, see help window (? icon) or spansh.co.uk for details",
    "fuel_reserve": "Amount of fuel (in Tonnes) to keep in reserve before refueling",
    "radius": "Search radius in light years, right click for menu",
    "max_results": "Maximum number of systems to include in the route",
    "min_body_value": "Minimum value to look for",
    "min_species_value": "Minimum species value to look for, in millions of credits",
    "station": "Departure station -- start typing to search",
    "starting_capital": "Credits available to spend on cargo",
    "max_cargo": "Maximum cargo capacity in tonnes",
    "max_hops": "Maximum number of trade hops in the route",
    "max_hop_distance": "Maximum jump distance per hop, in light years",
    "max_distance": "Maximum distance from arrival point, in light seconds",
    "max_price_age": "Ignore market prices older than this many days. Leave blank for no limit",
    "final_destination": "System to end the route at, right click for menu",
    "destination": "Stop system name, right click for menu",
    "via_system": "Intermediate system to route through",
    "add_hop": "Add another stop after this one",
    "remove_hop": "Remove this stop",
    "carrier_type": "Fleet carriers have more cargo/module space but less jump range than squadron carriers",
    "capacity_used": "Cargo and installed module space already in use, in tonnes",
    "requires_large_pad": "Only include stations with a large landing pad",
    "allow_prohibited": "Allow commodities prohibited by the destination's superpower",
    "allow_planetary": "Allow planetary stations",
    "allow_player_owned": "Allow player-owned fleet carriers as stops",
    "allow_restricted_access": "Allow stations with restricted access (e.g. engineer bases)",
    "unique": "Only visit each station once",
    "permit": "Allow systems that require a permit",
    "loop": "Prefer a route that loops back on itself rather than a straight line",
    "progress": "Progress",
    "none": "None",
    "boxel_name": "Boxel name including its mass-code letter, right click for menu",
    "start_num": "First sequence number to survey",
    "end_num": "Last sequence number to survey",
    "edit_plan": "Choose the blueprint, grade and experimental effect for each module",
    "region": "Only visit engineers in this region"
}

# Button names
btns:dict = {
    "prev": "⋖",
    "next": "⋗",
    "next_wp": "Next waypoint ?",
    "plot_route": "do the neutron dance",
    "import_route": "Import",
    "calculate_route": "Calculate",
    "cancel": "Cancel",
    "import_file": "Import file",
    "export_route": "Export for TCE",
    "clear_route": "Clear",
    "show_route": "Show",
    "edit_plan": "Plan…",
    "save_plan": "Done",
    "export_route": "Export"
}

# Error messages
errs:dict = {
    "plot_error": "Error while trying to plot a route, please try again.",
    "required_version": "This plugin requires EDMC version 4.0 or later.",
    "invalid_range": "Invalid range",
    "no_response": "No response from server",
    "plot_timeout": "The server is taking too long, please try again later.",
    "no_file": "No file selected",
    "no_route": "No current route",
    "no_scoop": "This ship has no fuel scoop, it can't neutron boost.",
    "empty_file": "File is empty or doesn't have a header row",
    "invalid_file": "File is corrupt or of unsupported format",
    "no_filename": "No filename given",
    "parse_error": "Error parsing route file",
    "no_ships": "You must have switched ships for the plotter to receive your ship details",
    "no_ship": "No ship selected",
    "no_local_data": "Local route data isn't downloaded",
    "ship_not_found": "Ship not found in shipyard",
    "reserve_too_big": "Fuel reserve leaves no room in the tank for a full jump",
    "no_system_id": "Could not resolve that system, please try again",
    "format_error": "Error formatting progress display",
    "invalid_boxel": "Enter valid boxel and start/end numbers",
    "boxel_impossible": "Invalid mass code",
    "no_catalogue": "Couldn't get the engineering blueprints from Spansh",
    "no_plan": "Nothing to engineer: choose some blueprints in the plan first",
    "no_engineers": "No unlocked engineers in that region",
    "edgis_stranded": "EDGIS: this ship would run out of fuel{at} on this route. Fit a fuel scoop or carry less cargo",
    "edgis_over_range": "EDGIS: a jump{at} is beyond this ship's range with its fuel and cargo",
    "edgis_no_scoop": "EDGIS: this route needs {n} refuels from stars, and this ship has no fuel scoop"
}

cnf:dict = {
    "version": "Version",
    "overlays": "Overlays",
    "overlay_opts": "Overlay Options",
    "enable": "Enable",
    "foreground": "Foreground",
    "controller": "To change overlay frame positions, set backgrounds etc. use Modern Overlay's controller",
    "default_overlay": "Default Overlay Options",
    "progress_bar": "Progress Bar",
    "progress_display": "Progress Display",
    "options": "Neutron Dancer Options",
    "select": "Select",
    "show_carrier_cooldown": "Show Carrier Cooldown Popup",
    "routes_directory": "Default Route File Directory",
    "copy_on": "Copy next waypoint system to clipboard",
    "copy_choices": ["Never", "After an FSD jump", "On opening the galaxy map", "Both"],
    "install_prereleases": "Install pre-release versions of Neutron Dancer",
    "local_router": "Safety Dancer, the local router (downloads about 1.1 GB of data)",
    "hidden_routers": "Routers offered in the Route menu",
    "local_delete": "Delete the local route data ({s:.1f} GB)?"
}

ovr:dict = {
    "idle": "Next jump: {d}",
    "jump": "Carrier jump to {d} in {t}",
    "cooldown": "Carrier cooldown {t}",
    "neutron": "Neutron Boost Here",
    "refuel": "Refuel Here"
}