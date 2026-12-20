import json

from .utils.debug import Debug
from .utils.misc import get_by_path
from .context import Context

class Ship:
    def __init__(self, entry:dict) -> None:
        """ Ship details. Used to store ship loadout and calculate attributes for route plotting. """
        self.id:str = '' if entry.get('ShipID') is None else str(entry['ShipID']).strip()
        self.type:str = entry.get('Ship', '').strip()
        self.ident:str = entry.get('ShipIdent', '').strip()
        self.name:str = entry.get('ShipName', '').strip() or self.ident or self.type or '?'

        self.fuel_power:float = 1.0
        self.fuel_multiplier:float = 1.0
        self.max_fuel_per_jump:float = 0.0
        self.base_mass:float = 0.0
        self.optimal_mass:float = 0.0
        self.tank_size:float = 0.0
        self.internal_tank_size:float = 0.0
        self.range_boost:int = 0
        self.range:float = 32.0
        self.supercharge_multiplier:int = 4
        self.injection_multiplier:int = 2
        self.has_scoop:bool = False

        # Last known fuel across all main tanks, saved with the ship since only the current ship's is live
        self.fuel:float|None = entry.get('FuelLevel')

        # Planned engineering, as entries of slot, item, blueprint, grade and effect
        self.plan:list = entry.get('EngineeringPlan', [])

        # The journal loadout entry
        self.loadout:dict = {}

        # If we get an actual entry we can populate the loadout and calculate derived attributes.
        if entry.get('event', None) != 'Loadout':
            Debug.logger.error(f"Not an event {entry}, cannot initialize ship")
            if entry.get('loadout', None) == None:
                Debug.logger.debug(f"Event has no loadout, cannot initialize ship")
                return
            entry = entry['loadout']

        if Context.modules == []:
            Debug.logger.error(f"Modules not loaded, cannot initialize ship.")
            return

        self.loadout = {k: v for k, v in entry.items() if k not in ('FuelLevel', 'EngineeringPlan')}

        # Create Standard Loadout Exchange Format (SLEF)
        self.slef:list = [{
                "header": { "appName": Context.plugin_title, "appVersion": Context.plugin_version.__str__()},
                "data": entry
            }]

        fsd:dict = [m for m in entry.get('Modules', []) if m['Slot'] == 'FrameShiftDrive'][0]
        fsd_type:str = fsd['Item']

        self.supercharge_multiplier = 6 if fsd_type.lower().endswith('overchargebooster_mkii') else 4

        tmp:list = [f for f in Context.modules if f['symbol'].lower() == fsd_type.lower()]
        if tmp == []:
            Debug.logger.error(f"FSD not found in Coriolis data: {fsd_type.lower()} {Context.modules}")
            return
        fsd_info:dict = tmp[0]

        self.fuel_power:float = fsd_info.get('fuelpower', 1.0) # fuelpower
        self.fuel_multiplier:float = fsd_info.get('fuelmul', 1.0) # fuelmul
        self.max_fuel_per_jump:float = fsd_info.get('maxfuel', 0.0) # maxfuel

        self.base_mass:float = round(entry.get('UnladenMass', 0) + get_by_path(entry, ['FuelCapacity', 'Reserve'], 0), 2)

        # Optimal mass, from engineering if mass manager present, else from FSD data
        # @TODO: What about deep charge?
        fsdmods:list = [m['Value'] for m in get_by_path(fsd, ['Engineering', 'Modifiers'], []) if m['Label'] == 'FSDOptimalMass']
        self.optimal_mass:float = round(fsdmods[0] if fsdmods != [] else fsd_info.get('optmass', 0.0), 2) # optmass

        # Main tank
        ft_type:str = [m['Item'] for m in entry.get('Modules', []) if m['Slot'] == 'FuelTank'][0]
        ft:dict = [f for f in Context.modules if f['symbol'].lower() == ft_type.lower()][0]
        self.tank_size:float = ft.get('fuel', 0)

        # Reserve tank
        self.internal_tank_size:float = get_by_path(entry, ['FuelCapacity', 'Reserve'], 0.0) # reserve tank size

        # Additional tanks
        fts:list = [m['Item'] for m in entry.get('Modules', []) if m['Slot'] != 'FuelTank' and m['Item'].startswith('int_fueltank')]
        for ft_type in fts:
            ft:dict = [f for f in Context.modules if f['symbol'].lower() == ft_type.lower()][0]
            self.tank_size += ft.get('fuel', 0)

        # Guardian FSD booster
        gfbs:list = [m['Item'] for m in entry.get('Modules', []) if m['Item'].startswith('int_guardianfsdbooster')]
        if gfbs != []:
            gfb:dict = [f for f in Context.modules if f['symbol'].lower() == gfbs[0].lower()][0]
            self.range_boost = gfb.get('jumpboost', 0.0) # range boost from guardian FSD booster

        self.has_scoop = [m['Item'] for m in entry.get('Modules', []) if m['Item'].startswith('int_fuelscoop')] != []
        self.cargo_capacity:int = get_by_path(entry, ['CargoCapacity'], 0)  # cargo capacity

        # Base range calculation
        self.range:float = self.get_range()


    def get_range(self, cargo:int = 0) -> float:
        """ Return the range of this ship with a given quantity of cargo """
        try:
            return round(self.jump_range(self.tank_size, cargo), 2)
        except Exception:
            return 32.0


    def jump_range(self, fuel:float, cargo:float = 0) -> float:
        """ Longest unboosted jump with this much fuel and cargo aboard """
        mass:float = self.base_mass + fuel + cargo
        return self.optimal_mass / mass * (self.max_fuel_per_jump / self.fuel_multiplier) ** (1 / self.fuel_power) + self.range_boost


    def fuel_cost(self, dist:float, fuel:float, cargo:float = 0, charged:bool = False) -> float:
        """ Fuel used by one jump, or infinity if it's out of reach """
        reach:float = dist / self.supercharge_multiplier if charged else dist
        top:float = self.jump_range(fuel, cargo)
        if reach > top: return float('inf')

        # A Guardian booster's fixed range shrinks the distance the fuel equation sees
        scale:float = 1 - self.range_boost / top if self.range_boost else 1.0
        mass:float = self.base_mass + fuel + cargo
        used:float = min(self.max_fuel_per_jump, self.fuel_multiplier * (reach * mass * scale / self.optimal_mass) ** self.fuel_power)
        return used if used <= fuel else float('inf')


    def fit(self) -> tuple:
        """
        What a refit changes: the modules with their engineering, the range, multiplier, tank and mass worked out from
        them, and the name, which the ship list shows. Health, ammunition and the like change without a refit.
        """
        modules:list = sorted((m.get('Slot', ''), str(m.get('Item', '')).lower(), json.dumps(m.get('Engineering', {}), sort_keys=True))
                              for m in self.loadout.get('Modules', []))
        return (self.name, tuple(modules), self.range, self.supercharge_multiplier, self.tank_size, self.internal_tank_size,
                self.base_mass)


    @property
    def fuel_full(self) -> bool:
        """ Whether the main tanks, including any additional fuel tanks, are full """
        # Refilling the reservoir draws the main tanks down by up to its size straight after refuelling
        return self.fuel is not None and self.fuel >= self.tank_size - self.internal_tank_size


    def __repr__(self) -> str:
        return f"ID {self.id}, name {self.name}, type {self.type}, unladen range {self.range:.2f}ly)"

    def __str__(self) -> str:
        return self.__repr__()

    def as_dict(self) -> dict:
        """ The loadout with the fuel level and engineering plan """
        data:dict = self.loadout if self.fuel is None else {**self.loadout, 'FuelLevel': self.fuel}
        return {**data, 'EngineeringPlan': self.plan} if self.plan else data
