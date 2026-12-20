from time import time

from config import config # type: ignore

from .utils.debug import Debug
from .utils.misc import hfplus
from .constants import HEADER_MAP, PROGRESS_DEFAULT, tts, lbls, errs, TRUE

class Route:
    """
        Class to store, maintain, and return current route information
    """
    def __init__(self, hdrs:list = [], route:list = [], offset:int = -1, navroute:dict|None = None, type:str = "Unknown", shipname:str = "") -> None:
        self.hdrs:list = hdrs
        self.route:list = route
        self.jumps:list = []
        self.offset:int = offset
        self.fleetcarrier:bool = False
        self.navroute:dict[str, dict] = navroute or {} # name -> SystemAddress/StarPos/StarClass
        self.type:str = type
        self.shipname:str = shipname
        self.location:str = '' # The commander's system as last located on the route, to tell a waypoint from the systems between two

        self.sc:int|None = None # System column index
        self.nc:int|None = None # System / body column index
        self.jc:int|None = None # Jumps column index
        self.dc:int|None = None # Distance column index
        self.dr:int|None = None # Distance remaining column index

        if hdrs == [] or route == []: return

        # Detect if this route appears to be a fleet carrier loadout (tritium column)
        self.fleetcarrier = any('tritium' in h.lower() for h in hdrs)

        # Imports carry no type, so recognise it from distinctive columns, ours or Spansh's
        cols:set = {h.lower() for h in hdrs}
        marks:tuple = (('Engineer', {'engineer', 'engineering'}), ('Trade', {'commodity'}), ('Exobiology', {'species', 'landmark value'}),
                       ('RtoR', {'body', 'body name', 'est scan value', 'estimated scan value'}),
                       ('Neutron', {'neutron', 'neutron star', 'refuel', 'fuel left', 'fuel used'}))
        if self.type == 'Unknown': self.type = 'FleetCarrier' if self.fleetcarrier else next((t for t, m in marks if cols & m), 'Unknown')

        self.jc = self.colind('Jumps')
        self.dc = self.colind('Distance')

        # If necessary calculate jumps or waypoints remaining and insert into the headers & the route
        if 'Jumps Rem' not in hdrs and 'Waypoints Rem' not in hdrs and self.fleetcarrier == False:
            jr:int = len(hdrs)
            if self.jc != None: jr = self.jc+1

            self.hdrs.insert(jr, 'Jumps Rem' if self.jc != None else 'Waypoints Rem')
            for i in range(0, len(route)):
                self.route[i].insert(jr, self.jumps_remaining(i))

        # Calculate distance remaining if we have a distance column and insert into the headers & the route
        if 'Distance Remaining' not in hdrs and 'Distance Rem' not in hdrs and self.dc != None:
            dr:int = len(hdrs)
            if self.dc != None: dr = self.dc+1

            self.hdrs.insert(dr, 'Distance Remaining')
            for i in range(0, len(route)):
                rem:int = sum(item[self.dc] for item in self.route[i+1:]) if i+1 < len(self.route) else 0
                self.route[i].insert(dr, rem)

        self.sc = self.colind(['System Name', 'system', 'name'])
        self.nc = self.colind()
        self.dr = self.colind('Distance Remaining' if 'Distance Remaining' in self.hdrs else 'Distance Rem')


    def source(self) -> str:
        if self.route == []: return ''
        return self.route[0][self.nc]


    def destination(self) -> str:
        if self.route == []: return ''
        return self.route[-1][self.nc]


    def next_system(self) -> str:
        """ Return systen name of next waypoint """
        if self.route == []: return ''
        if self.offset >= len(self.route)-1: return lbls['route_complete']
        return self.route[self.offset+1][self.sc]

    def next_jump(self, here:str|None = None) -> str:
        """
        The system to jump to next, which goes in the clipboard: the next waypoint's, past the rows of the system we're
        in (by default the current waypoint's), as on body and trade routes. '' when there is none left.
        """
        col:int|None = self.sc if self.sc is not None else self.nc
        if self.route == [] or col is None or self.offset >= len(self.route)-1: return ''
        if here is None: here = str(self.route[self.offset][col]) if self.offset >= 0 else ''
        return next((r[col] for r in self.route[self.offset+1:] if str(r[col]).casefold() != here.casefold()), '')

    def next_stop(self) -> str:
        """ Return system name or body name of the next waypoint """
        if self.route == []: return ''
        if self.offset >= len(self.route)-1: return lbls['route_complete']
        return self.route[self.offset+1][self.nc]


    def next_stop_display(self) -> str:
        """ "<system> <body>" when this route has one """
        system:str = self.next_stop()
        body:str|None = self.next_stop_value('Body')
        if not body: return system
        return body if body.startswith(system) else f"{system} {body}"


    def next_stop_value(self, header:str) -> str|None:
        """ Return the next waypoint's value for a given header """
        if self.route == [] or self.offset >= len(self.route)-1: return None
        ind:int|None = self.colind(header)
        if ind is None: return None
        return self.route[self.offset+1][ind]


    def bodies_at_next_stop(self) -> list[tuple[str, str]]:
        """ (body, species) for every row at the next stop's system """
        if self.route == [] or self.offset >= len(self.route)-1: return []
        bind:int|None = self.colind('Body')
        if bind is None or self.sc is None: return []
        sind:int|None = self.colind('Species')

        system:str = self.route[self.offset+1][self.sc]
        pairs:list[tuple[str, str]] = []
        for r in self.route[self.offset+1:]:
            if r[self.sc] != system: break
            pairs.append((r[bind], r[sind] if sind is not None else ''))
        return pairs


    def sum_value(self, header:str, through:int|None = None) -> float:
        """ Sum a numeric column across route[:through] (default: through the next stop) """
        ind:int|None = self.colind(header)
        if ind is None or self.route == []: return 0
        if through is None: through = self.offset+2
        return sum(r[ind] for r in self.route[:through] if isinstance(r[ind], (int, float)))


    def route_value(self) -> tuple[str, str] | None:
        """ (label, header) of this route's earned-value column, or None for route types that don't track one  """
        if self.colind('Commodity') is not None:
            return (lbls['profit'], 'Profit')

        if self.colind('Species') is not None:
            return (lbls['landmark_value'], 'Landmark Value')

        if self.colind('Estimated Scan Value') is not None:
            from .context import Context
            params:dict = Context.router.route_params.get(Context.router.last_plot, {})
            if params.get('use_mapping_value', False):
                return (lbls['mapping_value'], 'Estimated Mapping Value')
            return (lbls['scan_value'], 'Estimated Scan Value')

        return None


    def next_stop_station(self) -> str:
        """ Return the station of the next waypoint """
        station = self.next_stop_value('Station Name')
        if station: return str(station)

        return ''


    def _neutron_details(self) -> str:
        """ Extra per-route-type details for the next waypoint """
        # Use the template if appropriate.
        fields:dict = {
            # Jumps completed {jc}
            'jc': hfplus(tuple([self.total_jumps() - self.jumps_remaining(), 'int', '-' if self.offset < 0 else '0'])),
            # Jumps remaining {jr}
            'jr': hfplus(tuple([self.jumps_remaining(), 'int', '0'])),
            # Jumps total {jt}
            'jt': hfplus(tuple([self.total_jumps(), 'int'])),

            # Distance to next checkpoint. {dc}
            'dc': hfplus(tuple([self.total_dist() - self.dist_remaining(), 'float', '0'])),
            # Distance remaining {dr}
            'dr': hfplus(tuple([self.dist_remaining(), 'float', '0'])),
            # Distance total {dt}
            'dt': hfplus(tuple([self.total_dist(), 'float', '0'])),

            # Distance per hour {dh}
            'dh': hfplus(tuple([self.dist_per_hour(), 'float', '-'])),
            # Jumps per hour {jh}
            'jh': hfplus(tuple([self.jumps_per_hour(), 'float', '-'])),
            # Time to the end of the route {et}
            'et': hfplus(tuple([self.eta(), 'duration', '-'])),

            # Refuel jumps {rj}
            'rj': hfplus(tuple([self.jumps_to_refuel(), 'int', '-'])),
            # Distance (or jumps) to next refuel {rd}
            'rd': hfplus(tuple([self.dist_to_refuel(), 'float', '-'])),

            # type of next star {st}: ✨ ◄ ⭐ ► ◄ 𐫰 ► 🌀 ⚛
            'st': "⛽" if self.jumps_to_refuel() == 0 else "🌀" if self.is_neutron() else "✨"
        }
        # Refuel message {rs}
        fields['rs'] = lbls["next_refuel"].format(r=fields['rj']) if fields['rj'] != '-' else ""

        try:
            from .context import Context
            progress_display:str = config.get(f"{Context.plugin_name}_progress_display", PROGRESS_DEFAULT)
            details = progress_display.format(**fields)
        except Exception as e:
            Debug.logger.warning(f"Error formatting progress display: {e}")
            details = errs["format_error"]

        return details

    def next_stop_details(self) -> str:
        """ Extra per-route-type details for the next waypoint """

        # If this route tracks refuel/restock or neutron, use the template
        if self.tracks_refuel_or_neutron():
            return self._neutron_details()

        lines:list = []
        commodity = self.next_stop_value('Commodity')
        amount:str = hfplus(tuple([self.next_stop_value('Amount'), 'int', '', 't']))
        Debug.logger.debug(f"Next stop details: {commodity} {amount}")
        if commodity:
            profit:str = hfplus(tuple([self.next_stop_value('Profit'), 'int', '', ' Cr/t']))
            lines.append(f"{amount + ' ' if amount else ''}{commodity} · {profit}")

            cum_profit:str = hfplus(tuple([self.sum_value('Profit'), 'float', '', ' Cr']))
            perhour:str = hfplus(tuple([self.credits_per_hour('Profit'), 'float', '', ' Cr/hr']))
            lines.append(f"{cum_profit} · {perhour}" if perhour != '' else str(cum_profit))

        engineer = self.next_stop_value('Engineer')
        if engineer:
            lines.append(str(engineer))
            lines.extend(str(self.next_stop_value('Engineering') or '').split('; '))

        subtype = self.next_stop_value('Body Type')
        Debug.logger.debug(f"Next stop details: {subtype}")
        if subtype:
            dist:str = hfplus(tuple([self.next_stop_value('Distance To Arrival'), 'float', '', ' ls']))
            lines.append(" · ".join(p for p in (subtype, dist) if p))

        species = self.next_stop_value('Species')
        Debug.logger.debug(f"Next stop details: {species}")
        if species:
            landmark:str = hfplus(tuple([self.next_stop_value('Landmark Value'), 'float', '', ' Cr']))
            lines.append(f"{species}{f' · {landmark}' if landmark else ''}")

            bodies:list[tuple[str, str]] = self.bodies_at_next_stop()
            if len(bodies) > 1:
                lines.append(f"+ {len(bodies) - 1} more here: " + ", ".join(f"{b} ({s})" if s else b for b, s in bodies[1:]))

            cum_landmark:str = hfplus(tuple([self.sum_value('Landmark Value'), 'float', '', ' Cr']))
            perhour:str = hfplus(tuple([self.credits_per_hour('Landmark Value'), 'float', '', ' Cr/hr']))
            lines.append(f"{cum_landmark} · ({perhour})" if perhour != '' else str(cum_landmark))

        scanval = self.next_stop_value('Estimated Scan Value')
        mapval = self.next_stop_value('Estimated Mapping Value')
        Debug.logger.debug(f"Next stop details: {scanval} {mapval}")
        if not species and (scanval or mapval):
            scan:str = hfplus(tuple([scanval, 'float', '', ' Cr']))
            mapping:str = hfplus(tuple([mapval, 'float', '', ' Cr']))
            lines.append(" · ".join(f"{n}: {v}" for n, v in (('Scan', scan), ('Mapping', mapping)) if v))

            from .context import Context
            type:str = 'Scan'
            if Context.router.last_plot in Context.router.route_params and \
                Context.router.route_params[Context.router.last_plot].get('use_mapping_value', False):
                type = 'Mapping'

            cum_scan = hfplus(tuple([self.sum_value(f'Estimated {type} Value'), 'float', '', ' Cr']))
            if cum_scan:
                perhour:str = hfplus(tuple([self.credits_per_hour(f'Estimated {type} Value'), 'float', '', ' Cr/hr']))
                lines.append(f"{cum_scan} · {perhour}" if perhour != '' else str(cum_scan))

        Debug.logger.debug(f"Next stop details: {lines}")
        return "\n".join(lines)


    def tracks_refuel_or_neutron(self) -> bool:
        """ Whether this route has Refuel/Restock/Neutron columns """
        return (self.colind('Refuel') is not None or self.colind('Restock') is not None
                or self.colind('Neutron') is not None or self.colind('Neutron Star') is not None)


    def jumps_to_refuel(self) -> int|None:
        """ Returns how many jumps until the next fuel stop. Returns None if no fuel stops. """
        if self.route == [] or self.offset >= len(self.route): return None

        ind:int|None = self.colind("Refuel") or self.colind("Restock")
        if ind == None: return None
        if self.route[self.offset][ind] in TRUE: return 0

        waypoint_range:list = self.route[self.offset:len(self.route)]
        return next((i for i, wp in enumerate(waypoint_range) if wp[ind] in TRUE), None)


    def dist_to_refuel(self) -> int|None:
        """ Returns distance to the next fuel stop. Returns None if no fuel stops. """
        if self.route == [] or self.offset >= len(self.route) or self.dr == None: return None

        ind:int|None = self.colind("Refuel") or self.colind("Restock")
        if ind == None: return None
        if self.route[self.offset][ind] in TRUE: return 0
        refind:int|None = next((i for i, wp in enumerate(self.route[self.offset:len(self.route)]) if wp[ind] in TRUE), None)
        return self.route[self.offset][self.dr] - self.route[self.offset+refind][self.dr] if refind is not None else None


    def refuel(self, full:bool = False) -> bool:
        """ Return whether we need to refuel at this waypoint, given whether the tanks are already full """
        if full: return False
        ind:int|None = self.colind('Refuel') or self.colind('Restock')
        if ind == None: return False
        return self.route[self.offset][ind] in TRUE


    def is_neutron(self) -> bool:
        """ Return whether the next waypoint is a neutron star """
        ind:int|None = self.colind('Neutron') or self.colind('Neutron Star')

        if ind == None or self.offset+1 >= len(self.route): return False
        return self.route[self.offset+1][ind] in TRUE


    def at_waypoint(self) -> bool:
        """ Whether the commander is in the current waypoint's system, not in one between two waypoints """
        col:int|None = self.sc if self.sc is not None else self.nc
        if col is None or self.offset < 0 or self.offset >= len(self.route) or not self.location: return False
        return str(self.route[self.offset][col]).casefold() == self.location.casefold()


    def boost_here(self) -> bool:
        """
        Whether to supercharge before leaving the system we're in. Every route flags the system boosted from: Spansh
        flags neutron stars, Indy, EDGIS and the local router the system before each supercharged jump.
        """
        ind:int|None = self.colind('Neutron') or self.colind('Neutron Star')

        if ind == None or self.offset+1 >= len(self.route) or not self.at_waypoint(): return False
        return self.route[self.offset][ind] in TRUE


    def jumps_to_wp(self) -> int:
        """ Return the number of jumps to the next waypoint """
        if self.route == [] or self.jc == None: return 0
        if self.offset+1 >= len(self.route): return 0
        return self.route[self.offset+1][self.jc]


    def total_jumps(self) -> int:
        """ Jumps remaining from start of route """
        return self.jumps_remaining(0)


    def jumps_remaining(self, offset:int|None = None) -> int:
        """ Jumps remaining from this point. Either just rows left or sum of jumps column """
        if self.route == []: return 0
        if offset == None: offset = max(0, self.offset)
        if offset+1 >= len(self.route): return 0

        # No jump count column
        j = len(self.route[offset:])-1
        if self.jc == None: return len(self.route[offset:])-1
        return sum([j[self.jc] for j in self.route[offset+1:]])


    def perc_jumps_rem(self, offset:int|None = None) -> float:
        """ Percentage of jumps remaining """
        if self.route == [] or self.total_jumps() == 0: return 0
        return (self.total_jumps() - self.jumps_remaining(offset)) * 100 / self.total_jumps()


    def dist_to_next(self) -> int:
        """ Return the distance to the next waypoint """
        if self.route == []: return 0
        if self.offset+1 >= len(self.route): return 0
        if self.dc:
            return self.route[self.offset+1][self.dc]
        if self.offset >= 0 and self.dr:
            return self.route[self.offset][self.dr]- self.route[self.offset+1][self.dr]
        return 0


    def dist_to_prev(self) -> int:
        """ Return the distance to the previous waypoint """
        if self.route == [] or self.dc == None: return 0
        if self.offset+1 >= len(self.route): return 0
        return self.route[self.offset][self.dc]


    def total_dist(self) -> int:
        """ Total distance of the route """
        return self.dist_remaining(0)


    def _timed_jumps(self) -> list:
        """ return a list of (prev jump, jump, seconds elapsed) for each jump less than 10 minutes """
        return [(p, j, j[0] - p[0]) for p, j in zip(self.jumps, self.jumps[1:]) if j[0] - p[0] <= 600]


    def jumps_per_hour(self) -> float:
        """ Jumps per hour on this route """
        timed:list = self._timed_jumps()
        secs:float = sum(t[2] for t in timed)
        return len(timed) / secs * 3600 if secs > 0 else 0


    def eta(self) -> float:
        """ Seconds to the end of the route, from the average times of refuelling and other jumps so far """
        ind:int|None = self.colind('Refuel')
        stops:set = {r[self.sc] for r in self.route if r[ind] in TRUE} if ind is not None and self.sc is not None else set()
        normal:list = []; refuel:list = []
        for prev, _, secs in self._timed_jumps():
            (refuel if prev[1] in stops else normal).append(secs)
        if not normal: return 0

        avg:float = sum(normal) / len(normal)
        # Until a refuelling jump has been timed, allow two minutes for scooping
        ravg:float = sum(refuel) / len(refuel) if refuel else avg + 120
        left:int = sum(1 for r in self.route[max(self.offset, 0):-1] if r[ind] in TRUE) if ind is not None else 0
        return max(self.jumps_remaining() - left, 0) * avg + left * ravg


    def dist_per_hour(self) -> float:
        """ Ly per hour on this route """
        timed:list = self._timed_jumps()
        secs:float = sum(t[2] for t in timed)
        return sum(t[1][2] for t in timed) / secs * 3600 if secs > 0 else 0

    def credits_per_hour(self, header:str) -> float:
        """ Credits per hour on this route """
        if self.jumps == []: return 0
        i:int|None = self.colind(header)
        if i is None or self.route == []: return 0

        td:float = (int(self.jumps[-1][0]) - int(self.jumps[0][0])) / 3600
        return self.sum_value(header) / td if td > 0 else 0

    def dist_remaining(self, offset:int|None = None) -> int:
        """ Distance remaining if we know it """
        if self.route == [] or self.dr == None: return 0
        if offset == None: offset = max(0, self.offset)
        return self.route[offset][self.dr]


    def perc_dist_rem(self, offset:int|None = None) -> float:
        """ Percentage of distance remaining """
        if self.route == [] or self.total_dist() == 0: return 0
        return (self.total_dist() - self.dist_remaining(offset)) * 100 / self.total_dist()


    def colind(self, which:str|list = '') -> int|None:
        """ Return the index of a given column, by default the system name column """
        if self.hdrs == []: return None

        if which == '':
            for h in ('Body Name', 'body', 'System Name', 'system', 'name'):
                if h in self.hdrs:
                    Debug.logger.debug(f"{h} {self.hdrs.index(h)}")
                    return self.hdrs.index(h)
            return 0
        if isinstance(which, str): which = [which]
        for w in which:
            if w in self.hdrs or w.lower() in self.hdrs:
                return self.hdrs.index(w)

            if w in HEADER_MAP and HEADER_MAP[w] in self.hdrs:
                return self.hdrs.index(HEADER_MAP[w])
        return None


    def get_waypoint(self, inc:int = 0) -> str:
        """ Return the system of a waypoint relative to our current offset, used to get the next waypoint or the previous waypoint."""
        inc += 1 # Offset is our current location, but waypoint needs to show the next not the current
        if self.route == [] or self.offset + inc >= len(self.route) or self.offset+inc < 0: return tts["none"]

        return self.route[self.offset+inc][self.nc]


    def by_body(self) -> bool:
        """ Whether this route has a row per body, so a system can take several rows """
        return self.colind(['Body', 'Body Name']) is not None


    def system_row(self, system:str) -> int|None:
        """
        The row of this system, looking on from the current waypoint first so a route that loops back keeps its progress.
        On a body route, reaching a system visits none of its bodies yet: that's the row before its first one, unless the
        current waypoint is already one of them.
        """
        col:int|None = self.sc if self.sc is not None else self.nc
        if col is None or not system: return None
        name:str = system.casefold()
        start:int = max(0, self.offset)
        for i in [*range(start, len(self.route)), *range(0, start)]:
            if str(self.route[i][col]).casefold() == name:
                return i if i == self.offset or not self.by_body() else i-1
        return None


    def update_route(self, direction:int = 0, system:str = '') -> int:
        """
        Step forwards or backwards through the route.
        With no direction, move to the given system's row; a system that isn't a waypoint, such as one between two
        waypoints of a neutron route, keeps the current one.
        """
        if direction == 0: self.location = system # where the commander was last looked for
        if self.route == []: return -1

        if direction == 0: # Figure out if we're on the route
            row:int|None = self.system_row(system)
            if row is None:
                Debug.logger.debug(f"{system} isn't a waypoint, keeping offset {self.offset}")
                return self.offset
            self.offset = row
            Debug.logger.debug(f"New offset {self.offset} {direction} {self.route[self.offset][self.nc]}")

        # Are we at one end or the other?
        if self.offset + direction < 0:
            self.offset = -1
            return self.offset

        if self.offset + direction >= len(self.route):
            self.offset = len(self.route)-1
            return self.offset

        self.offset += direction
        return self.offset


    def record_jump(self, dest:str, dist:float) -> None:
        """ Add details of an FSD jump """
        self.jumps.append([time(), dest, dist])


    def __repr__(self) -> str:
        if self.route == []: return "No route"
        return f"{self.route[0][self.nc]} to {self.route[-1][self.nc]}"


    def __str__(self) -> str:
        return self.__repr__()


    def as_dict(self) -> list:
        return [self.hdrs, self.route, self.offset, self.navroute, self.type, self.shipname]
