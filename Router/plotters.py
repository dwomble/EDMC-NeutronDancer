"""
Plotter classes for different route plotting strategies.

Each plotter is responsible for creating its UI frame and handling its plotting logic.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
import re
import tkinter as tk
from theme import theme # type: ignore

from .utils import th
from .utils.debug import Debug, catch_exceptions

from .constants import (lbls, btns, tts, errs, SPANSH_ENGINEER_ROUTE, SPANSH_ROUTE, SPANSH_GALAXY_ROUTE, SPANSH_RICHES_ROUTE,
                        SPANSH_EXOBIOLOGY_ROUTE, SPANSH_TRADE_ROUTE, SPANSH_TOURIST_ROUTE, SPANSH_FLEETCARRIER_ROUTE, SPANSH_SYSTEMS,
                        INDY_ROUTE, EDGIS_ROUTE, LOCAL_ROUTE, FLEET_CARRIER_STATS)
from .context import Context
from .route import Route
from .ship import Ship
from .engineering import Catalogue, PlanWindow, short_mats
from threading import Thread

WIDTH3:int = 7
WIDTH2:int = 17

GLYPH_HELP:str = "\u2754"  #  question mark
#GLYPH_HELP:str = "\u24D8" # i in a circle

@dataclass
class PlotterSpec:
    """ Everything that describes one route-plotting type. """
    label:str
    plotter_class:type
    url:str
    src_key:str = 'from'
    dest_key:str = 'to'
    neutron:bool = False
    options:list = field(default_factory=list)
    body_types:list|None = None  # riches-family body_types filter, e.g. ["Ammonia world"]
    min_value:int|None = None    # min_value threshold: fixed always-sent value, or the slider's
                                  # initial position (raw credits) when min_value_slider is True
    min_value_slider:bool = False  # show an actual "Minimum Landmark Value" slider (Exobiology & Riches only --
                                    # the other riches-family types fix min_value with no UI control)

class Plotter(ABC):
    """Base class for all route plotters."""

    # Where this plotter's routes start, which fills in its source field: the commander's system, or the carrier's
    starts_from:str = 'commander'

    def __init__(self, route_type:str) -> None:
        """ Initialize the plotter. """
        self.frame:th.Frame|None = None
        self.src_ac:th.Autocompleter|None = None
        self.dest_ac:th.Autocompleter|None = None
        self.route_type = route_type
        self.options:list = PLOTTER_SPECS[route_type].options
        self.neutron:bool = PLOTTER_SPECS[route_type].neutron
        self.last_plotter:str = ''

        # Declared for subclasses that use the shared hop-list widget; each sets these in its
        # own create_frame() before calling _rebuild_hop_rows() (see _create_hop_row etc.)
        self.hop_label:str = ''
        self.hop_tooltip:str = ''
        self.hops_frame:th.Frame
        self.hop_rows:list[dict] = []

    @abstractmethod
    def create_frame(self, parent:th.Frame) -> th.Frame:
        """ Create and return the plotter's UI frame. """
        pass

    @abstractmethod
    def plot(self) -> None:
        """Execute the plotting logic for this plotter."""
        pass

    def get_frame(self) -> th.Frame|None:
        """Get the plotter's frame."""
        return self.frame

    # Shared UI creation methods
    def _create_system_entry(self, parent:th.Frame, row:int, col:int, label:str, tooltip:str, *,
                              name:str = '', menu:dict|None = None, initial:str = '',
                              add_cmd=None, remove_cmd=None, pady:int = 5) -> th.Autocompleter:
        """ An autocompleter system entry widget """
        kw:dict = {'width': 30, 'func': Context.ui.query_systems}
        if menu:
            kw['menu'] = menu
        if name:
            kw['name'] = name

        ac:th.Autocompleter = th.Autocompleter(parent, label, **kw)
        th.Tooltip(ac, tooltip)
        if initial:
            Context.ui.set_entry(ac, initial)
        ac.grid(row=row, column=col, columnspan=3, padx=5, pady=pady)

        spwidth:int = 0
        if add_cmd is not None: # + button
            add_btn:th.Button = th.Button(parent, text=lbls['add_hop'], width=2, command=add_cmd)
            th.Tooltip(add_btn, tts['add_hop'])
            add_btn.grid(row=row, column=col+3, padx=2, pady=2, sticky=tk.W)
            spwidth = add_btn.winfo_reqwidth()

        if remove_cmd is not None: # - button
            rb:th.Button = th.Button(parent, text=lbls['remove_hop'], width=2, command=remove_cmd)
            th.Tooltip(rb, tts['remove_hop'])
            rb.grid(row=row, column=col+4, padx=2, pady=2)

        if add_cmd is remove_cmd is None: # blank space to maintain alignment
            sp:th.Frame = th.Frame(parent, width=spwidth, height=1)
            sp.grid_propagate(False)
            sp.grid(row=row, column=col+4, padx=2, pady=2)

        return ac

    def _sys_menu(self, field:str) -> dict:
        """ Current system (source only), carrier location, then recent history """
        systems:list = [Context.router.system if field == 'src' else '', Context.router.carrier_location, *Context.router.history]
        if lbls["source_system"] in systems: systems.remove(lbls["source_system"])
        if lbls["dest_system"] in systems: systems.remove(lbls["dest_system"])
        return {s: [Context.ui.menu_callback, field] for s in dict.fromkeys(systems) if s}

    def refresh_menus(self) -> None:
        """ Rebuild the system menus, which go stale as the current system and history change """
        if self.src_ac: self.src_ac.set_menu(self._sys_menu('src'))
        if self.dest_ac: self.dest_ac.set_menu(self._sys_menu('dest'))
        for hop in self.hop_rows: self._set_hop_menu(hop['ac'])

    def _set_hop_menu(self, ac:th.Autocompleter) -> None:
        """ The destination menu's systems, filling this hop's own entry """
        ac.set_menu({s: [Context.ui.set_entry, ac] for s in self._sys_menu('dest')})

    def start(self) -> str:
        """ Where a route of this plotter starts unless the commander types another source """
        return Context.router.carrier_location if self.starts_from == 'carrier' else Context.router.system

    def _create_source(self, parent:th.Frame, row:int, col:int, add_cmd=None, tooltip:str = tts["source_system"]) -> None:
        """Create source system autocompleter widget."""
        self.src_ac = self._create_system_entry(parent, row, col, lbls["source_system"], tooltip,
                                                name="source_ac", menu=self._sys_menu('src'),
                                                initial=self.start() or Context.router.src, add_cmd=add_cmd)

    def _create_dest(self, parent:th.Frame, row:int, col:int, placeholder:str = '', tooltip:str = tts["dest_system"]) -> None:
        """Create destination system autocompleter widget."""
        if placeholder == '': placeholder = lbls["dest_system"]
        self.dest_ac = self._create_system_entry(parent, row, col, placeholder, tooltip,
                                                 name="dest_ac", menu=self._sys_menu('dest'), initial=Context.router.dest)

    def _create_options(self, parent:th.Frame, row:int, col:int, options:list, params:dict) -> None:
        """Create options listbox widget."""
        lb:th.Listbox = th.Listbox(parent, [lbls[v] for v in options], name="options")
        th.Tooltip(lb, tts['galaxy_options'])

        for i, item in enumerate(options):
            if params.get(item, False) == True:
                lb.selection_set(i)

        lb.grid(row=row, column=col, rowspan=int(len(options) / 2)+1, padx=5, pady=5)

    # def _create_range(self, parent:th.Frame, row:int, col:int, range_val:str = "32.0", width:int=9) -> th.Spinbox:
    #     """Create range entry widget."""
    #     range_entry:th.Spinbox = th.Spinbox(parent, placeholder=lbls['range'], from_=5.0, to=120.0, increment=5.0,
    #                                         width=width-2, menu=Context.ui._ship_dict(), justify=tk.CENTER, name="range_entry")
    #     range_entry.set_text(str(range_val), False)
    #     range_entry.grid(row=row, column=col, padx=5, pady=(15,5), sticky=tk.W)

    #     th.Tooltip(range_entry, tts["range"])
    #     return range_entry

    # def _create_multiplier(self, parent:th.Frame, row:int, value:int) -> None:
    #     """ Supercharge multiplier radio buttons """
    #     self.multiplier:tk.IntVar = tk.IntVar(value=value)
    #     th.Label(parent, text=lbls["supercharge_label"]).grid(row=row, column=0, padx=5, pady=5)

    #     for col, (v, lbl, tt) in enumerate(((4, 'standard_supercharge', 'standard_multiplier'),
    #                                         (6, 'overcharge_supercharge', 'overcharge_multiplier')), 1):
    #         rb:th.Radiobutton = th.Radiobutton(parent, text=lbls[lbl], variable=self.multiplier, value=v)
    #         rb.bind('<Button-3>', lambda e: Context.ui.show_menu(e, self.route_type))
    #         th.Tooltip(rb, tts[tt])
    #         rb.grid(row=row, column=col, columnspan=1 if col == 1 else 4, padx=5, pady=5)

    def _create_ship(self, parent:th.Frame, tooltip:str = 'select_ship') -> th.Frame:
        """ A ship dropdown and cargo entry, in a frame for the caller to place """
        ship_fr:th.Frame = th.Frame(parent)
        names:list = Context.router.shipnames()
        ship:Ship|None = Context.router.menu_ship or Context.router.ship
        self.shipvar:tk.StringVar = tk.StringVar(ship_fr, value=Context.router.shiplabel(ship) if ship else names[0] if names else '')
        self.shipvar.trace_add("write", Context.ui.ship_selected)
        self.shipdd:th.ComboBox = th.ComboBox(ship_fr, self.shipvar, values=names, width=WIDTH2)
        th.Tooltip(self.shipdd, tts[tooltip])
        self.shipdd.grid(row=0, column=0, padx=5, pady=5)

        cargo_entry:th.Spinbox = th.Spinbox(ship_fr, placeholder=lbls['cargo'], from_=0, to=1500, increment=2,
                                            width=WIDTH3, justify=tk.CENTER, name="cargo_entry")
        Context.ui.set_entry(cargo_entry, str(Context.router.cargo))
        th.Tooltip(cargo_entry, tts["cargo"])
        cargo_entry.grid(row=0, column=1, padx=5, pady=5)
        return ship_fr

    def _ship_range(self, neutron:bool = False) -> tuple|None:
        """ The chosen ship's range with its cargo, and its supercharge multiplier; None if there's no ship """
        ship:Ship|None = Context.router.load_ship(self.shipvar.get()) if self.shipvar.get() else None
        if not ship or not self.frame:
            Context.ui.show_error(errs["no_ships"])
            return None

        if neutron and not ship.has_scoop: Context.ui.show_error(errs['no_scoop'])

        cargo:str = self.frame.nametowidget("cargo_entry").get().strip()
        return f"{ship.get_range(int(cargo) if cargo.isdigit() else 0):.2f}", ship.supercharge_multiplier

    # Shared hop-list widget: a caller-placed "+" beside the source field starts the list
    # (_add_hop_row(-1)); each row then gets its own "-"/"+" to remove itself or insert below.

    def _row_value(self, ac:th.Autocompleter) -> str:
        """ An empty Autocompleter's .get() returns its placeholder text, not "". Treat that as blank. """
        text:str = ac.get().strip()
        return '' if text == ac.placeholder else text

    def _create_hop_row(self, parent:th.Frame, row:int, index:int, value:str) -> dict:
        """ One hop row: entry spans cols 0-2 (matching the source field above), -/+ in cols 3/4. """
        row_fr:th.Frame = th.Frame(parent)
        ac:th.Autocompleter = self._create_system_entry(row_fr, 0, 0, self.hop_label, self.hop_tooltip,
                                                          initial=value, pady=2,
                                                          remove_cmd=lambda: self._remove_hop_row(index),
                                                          add_cmd=lambda: self._add_hop_row(index))
        self._set_hop_menu(ac)
        row_fr.grid(row=row, column=0, sticky=tk.W)

        # Rows rebuilt after EDMC applied the theme are only registered, not coloured
        theme.update(row_fr)
        return {'frame': row_fr, 'ac': ac}

    def _rebuild_hop_rows(self, values:list[str]) -> None:
        """ Destroy and recreate every hop row from `values` (empty is valid -- no forced
        minimum). Rebuilt from scratch so each row's -/+ closes over the right index. """
        for hop in self.hop_rows:
            hop['ac'].popup.destroy()  # the typeahead popup is a Toplevel, not a row child
            hop['frame'].destroy()

        # Tk's grid geometry manager only recomputes hops_frame's requested size while it still
        # has at least one slave -- dropping the last row leaves the container's reqheight stuck
        # at its old (non-empty) size even though grid_bbox correctly reports zero slaves. Forcing
        # an explicit size here resets that stale value; grid_propagate (on by default) then
        # immediately overrides it again once/if new rows are gridded below.
        self.hops_frame.configure(width=1, height=1)

        self.hop_rows = [self._create_hop_row(self.hops_frame, i, i, value) for i, value in enumerate(values)]

    def _add_hop_row(self, index:int) -> None:
        """ Insert a blank hop row immediately after `index` (-1 to insert as the very first
        hop, via the source field's own + button). """
        values:list = [self._row_value(hop['ac']) for hop in self.hop_rows]
        values.insert(index + 1, '')
        self._rebuild_hop_rows(values)

    def _remove_hop_row(self, index:int) -> None:
        """ Remove the hop row at `index`. """
        values:list = [self._row_value(hop['ac']) for i, hop in enumerate(self.hop_rows) if i != index]
        self._rebuild_hop_rows(values)

    def _plot_switcher(self, fr:th.Frame, row:int, col:int) -> None:
        """Create the route plotter type switcher."""
        routers:dict = Context.router.route_types

        @catch_exceptions
        def on_combo_change(e):
            which:str = next((k for k, v in routers.items() if v == self.routedd.get()), '')
            Context.ui.show_frame(which)

        sfr:th.Frame = th.Frame(fr, width=Context.ui.frwidth)

        th.Label(sfr, text=lbls['route'], justify=tk.LEFT).grid(row=0, column=0, padx=5, pady=5)

        types:list = list(Context.ui.route_types().values())
        self.routedd:th.ComboBox = th.ComboBox(sfr, Context.ui.router, values=types, width=25)
        self.routedd.bind("<<ComboboxSelected>>", on_combo_change)
        th.Tooltip(self.routedd, tts["route_type"])
        self.routedd.grid(row=0, column=1, padx=5, pady=5)

        #r3:th.Button = th.Button(sfr, image=Context.ui.help_img, command=Context.ui._show_help)
        r3:th.Button = th.Button(sfr, text=GLYPH_HELP, width=3, command=Context.ui._show_help)
        th.Tooltip(r3, tts['help'])
        r3.grid(row=0, column=2, padx=5, pady=5)

        sfr.grid(row=row, column=col, columnspan=5, sticky=tk.EW)

    def _validate_system(self, inp:str, widget:th.Autocompleter) -> str|None:
        """ Validate and return the exact system name. """
        validated = next((x for x in Context.ui.query_systems(inp) if x.casefold() == inp.casefold()), None)
        if validated is None:
            widget.set_text(inp, False)
            widget.set_error_style()
        return validated

    def _create_buttons(self, parent:th.Frame, row:int, col:int) -> None:
        """Create standard plotting buttons (import, calculate); the UI places its collapse button as Cancel."""
        self.btn_frame:th.Frame = th.Frame(parent)
        self.btn_frame.grid(row=row, column=col, columnspan=5, sticky=tk.EW, pady=(5, 0))
        btn_frame:th.Frame = self.btn_frame

        row = 0; col = 0
        self.import_route_btn:th.Button = th.Button(btn_frame, text=btns["import_route"], command=Context.ui.import_route)
        self.import_route_btn.grid(row=row, column=col, padx=5, sticky=tk.W)

        col += 1
        self.plot_route_btn:th.Button = th.Button(btn_frame, text=btns["calculate_route"], command=self.plot)
        self.plot_route_btn.grid(row=row, column=col, padx=5, sticky=tk.W)


class NeutronPlotter(Plotter):
    """Plotter for neutron star routes."""

    def create_frame(self, parent:th.Frame) -> th.Frame:
        """Create the neutron plotter frame."""
        plot_fr:th.Frame = th.Frame(parent, width=Context.ui.frwidth)
        row:int = 0; col:int = 0

        params:dict = Context.router.route_params.get('Neutron', {})
        self._plot_switcher(plot_fr, row, col)

        # Source, via-point hops, and destination all live in their own frame -- their column
        # layout stays self-contained instead of fighting range/efficiency/supercharge for
        # columns on shared rows.
        row += 1; col = 0
        route_fr:th.Frame = th.Frame(plot_fr)
        self._create_source(route_fr, 0, 0, add_cmd=lambda: self._add_hop_row(-1))

        self.hop_label = lbls['via_system']; self.hop_tooltip = tts['via_system']
        self.hops_frame = th.Frame(route_fr)
        self.hop_rows = []
        self._rebuild_hop_rows(params.get('via', []))
        self.hops_frame.grid(row=1, column=0, columnspan=5, sticky=tk.W)

        self._create_dest(route_fr, 2, 0)
        route_fr.grid(row=row, column=col, columnspan=4, sticky=tk.W)

        # Range and efficiency
        col2_fr:th.Frame = th.Frame(plot_fr)
        # Prototype: range and multiplier come from the ship dropdown
        # self._create_range(col2_fr, 0, 0, str(params.get('range', "32.0")), 13)

        col2_fr.grid_rowconfigure(0, weight=1)
        self.efficiency_slider:th.Scale = th.Scale(col2_fr, from_=0, to=100, resolution=5, orient=tk.HORIZONTAL)
        th.Tooltip(self.efficiency_slider, tts["efficiency"])
        self.efficiency_slider.grid(row=1, column=0, padx=5, pady=5, sticky=tk.SW)
        self.efficiency_slider.set(params.get('efficiency', 60))
        col2_fr.grid(row=row, column=4, rowspan=2, sticky=tk.NSEW)

        row += 1
        # self._create_multiplier(plot_fr, row, params.get('supercharge_multiplier', 4))
        self._create_ship(plot_fr).grid(row=row, column=0, columnspan=5, sticky=tk.W)

        # Buttons
        row += 1; col = 0
        self._create_buttons(plot_fr, row, col)
        #debug_grid(plot_fr)
        self.frame = plot_fr
        return plot_fr

    @catch_exceptions
    def plot(self) -> None:
        """Perform neutron route plotting."""
        if not self.frame:
            return

        Context.ui.hide_error()

        src_ac = self.frame.nametowidget("source_ac")
        dest_ac = self.frame.nametowidget("dest_ac")

        params:dict = {}

        # frm:str = src_ac.get().strip()
        # params["from"] = self._validate_system(frm, src_ac)
        # if params['from'] is None:
        #     Context.ui.show_frame('Neutron')
        #     return

        # to:str = dest_ac.get().strip()
        # params["to"] = self._validate_system(to, dest_ac)
        # if params['to'] is None:
        #     Context.ui.show_frame('Neutron')
        #     return

        params['from'] = src_ac.get().strip()
        params['to'] = dest_ac.get().strip()
        params['efficiency'] = int(self.efficiency_slider.get())
        # params['supercharge_multiplier'] = self.multiplier.get()
        # range_entry = self.frame.nametowidget("range_entry")
        # params['range'] = range_entry.var.get()

        # if not re.match(r"^\d+(\.\d+)?$", params['range']):
        #     Debug.logger.info(f"Invalid range entry {params['range']}")
        #     Context.ui.show_frame('Neutron')
        #     range_entry.set_error_style()
        #     return
        ship:tuple|None = self._ship_range(True)
        if not ship: return
        params['range'], params['supercharge_multiplier'] = ship

        # No pre-validation per via system -- Spansh errors on a bad name regardless.
        params['via'] = [v for hop in self.hop_rows if (v := self._row_value(hop['ac'])) != '']

        Context.router.plot_route('Neutron', params)
        Context.ui._show_busy_gui(True)


class IndyPlotter(Plotter):
    """Plotter for neutron.indyhost.org neutron and white dwarf routes."""

    def create_frame(self, parent:th.Frame) -> th.Frame:
        """Create the Indy neutron plotter frame."""
        plot_fr:th.Frame = th.Frame(parent, width=Context.ui.frwidth)
        row:int = 0; col:int = 0

        params:dict = Context.router.route_params.get('Indy', {})
        self._plot_switcher(plot_fr, row, col)

        row += 1
        route_fr:th.Frame = th.Frame(plot_fr)
        self._create_source(route_fr, 0, 0)
        self._create_dest(route_fr, 1, 0)
        for ac in (self.src_ac, self.dest_ac):
            if ac: ac.func = Context.ui.query_indy
        route_fr.grid(row=row, column=col, columnspan=4, sticky=tk.W)

        col2_fr:th.Frame = th.Frame(plot_fr)

        # self._create_range(col2_fr, 0, 0, str(params.get('laden', "32.0")), 13)

        self.boosts:dict = {k: tk.IntVar(value=params.get(k, d)) for k, d in (('neutron', 1), ('wd', 0))}
        for i, (k, lbl) in enumerate((('neutron', 'neutron_boost'), ('wd', 'wd_boost')), 1):
            cb:th.Checkbutton = th.Checkbutton(col2_fr, text=lbls[lbl], variable=self.boosts[k])
            th.Tooltip(cb, tts[lbl])
            cb.grid(row=i, column=0, padx=5, sticky=tk.W)
        col2_fr.grid(row=row, column=4, sticky=tk.NW)

        row += 1
        # self._create_multiplier(plot_fr, row, 6 if params.get('caspian') else 4)
        self._create_ship(plot_fr).grid(row=row, column=0, columnspan=5, sticky=tk.W)

        row += 1
        self._create_buttons(plot_fr, row, col)
        self.frame = plot_fr
        return plot_fr

    @catch_exceptions
    def plot(self) -> None:
        """Perform Indy neutron route plotting."""
        if not self.frame: return

        Context.ui.hide_error()
        # range_entry = self.frame.nametowidget("range_entry")
        # params:dict = {'start': self.frame.nametowidget("source_ac").get().strip(),
        #                'dest': self.frame.nametowidget("dest_ac").get().strip(),
        #                'laden': range_entry.var.get(), **{k: v.get() for k, v in self.boosts.items()},
        #                'caspian': int(self.multiplier.get() == 6)}

        # if not re.match(r"^\d+(\.\d+)?$", params['laden']):
        #     Debug.logger.info(f"Invalid range entry {params['laden']}")
        #     range_entry.set_error_style()
        #     return
        ship:tuple|None = self._ship_range(True)
        if not ship: return

        params:dict = {'start': self.frame.nametowidget("source_ac").get().strip(),
                       'dest': self.frame.nametowidget("dest_ac").get().strip(),
                       'laden': ship[0], **{k: v.get() for k, v in self.boosts.items()}, 'caspian': int(ship[1] == 6)}

        Context.router.plot_route('Indy', params)
        Context.ui._show_busy_gui(True)


class EdgisPlotter(Plotter):
    """Plotter for EDGIS (edgis.elitedangereuse.fr) neutron routes: every jump, with fuel checked against a ship's loadout."""

    def create_frame(self, parent:th.Frame) -> th.Frame:
        """Create the EDGIS plotter frame."""
        plot_fr:th.Frame = th.Frame(parent, width=Context.ui.frwidth)
        params:dict = Context.router.route_params.get('EDGIS', {})
        ship:Ship|None = Context.router.ship
        self._plot_switcher(plot_fr, 0, 0)

        route_fr:th.Frame = th.Frame(plot_fr)
        self._create_source(route_fr, 0, 0, tooltip=tts['edgis_source_system'])
        self._create_dest(route_fr, 1, 0, tooltip=tts['edgis_dest_system'])
        for ac in (self.src_ac, self.dest_ac):
            if ac: ac.func = Context.ui.query_edgis
        route_fr.grid(row=1, column=0, columnspan=4, sticky=tk.W)

        # col2_fr:th.Frame = th.Frame(plot_fr)
        # rng:str = f"{ship.get_range(Context.router.cargo):.2f}" if ship else str(params.get('range', "32.0"))
        # self._create_range(col2_fr, 0, 0, rng, 13)
        # col2_fr.grid(row=1, column=4, sticky=tk.NW)

        # self._create_multiplier(plot_fr, 2, ship.supercharge_multiplier if ship else params.get('supercharge', 4))

        # The fuel check is optional: without it EDGIS plots the same route, only without fuel, and gets no loadout
        ship_fr:th.Frame = self._create_ship(plot_fr)

        self.fuel_check:tk.IntVar = tk.IntVar(value=1 if params.get('fuel', True) else 0)
        fuel_cb:th.Checkbutton = th.Checkbutton(ship_fr, text=lbls['edgis_fuel'], variable=self.fuel_check)
        th.Tooltip(fuel_cb, tts['edgis_fuel'])
        fuel_cb.grid(row=0, column=2, padx=5, pady=5, sticky=tk.W)
        ship_fr.grid(row=3, column=0, columnspan=5, sticky=tk.W)

        self._create_buttons(plot_fr, 4, 0)
        self.frame = plot_fr
        return plot_fr

    @catch_exceptions
    def plot(self) -> None:
        """Perform EDGIS neutron route plotting."""
        if not self.frame or not self.src_ac or not self.dest_ac: return

        Context.ui.hide_error()
        ship:tuple|None = self._ship_range(True)
        if not ship: return
        cargo:str = self.frame.nametowidget("cargo_entry").get().strip()
        params:dict = {'from': self._row_value(self.src_ac), 'to': self._row_value(self.dest_ac),
                       'range': ship[0], 'supercharge': ship[1],
                       'cargo': int(cargo) if re.match(r"^\d+$", cargo) else 0,
                       'ship': Context.router.shipid(self.shipvar.get()), 'fuel': bool(self.fuel_check.get())}

        for ac, v in ((self.src_ac, params['from']), (self.dest_ac, params['to'])):
            if not v: ac.set_error_style()
        # if not re.match(r"^\d+(\.\d+)?$", params['range']):
        #     Debug.logger.info(f"Invalid range entry {params['range']}")
        #     range_entry.set_error_style()
        #     return
        if not params['from'] or not params['to']: return

        Context.router.plot_route('EDGIS', params)
        Context.ui._show_busy_gui(True)


class LocalPlotter(Plotter):
    """Plotter for offline neutron routes from the data folder's indexes."""

    def create_frame(self, parent:th.Frame) -> th.Frame:
        """Create the local plotter frame: range, tank and fuel all come from the selected ship."""
        plot_fr:th.Frame = th.Frame(parent, width=Context.ui.frwidth)
        self._plot_switcher(plot_fr, 0, 0)

        if Context.router.shiplist == {}:
            Context.ui.show_error(errs["no_ships"])

        route_fr:th.Frame = th.Frame(plot_fr)
        row:int = 0; col:int = 0
        self._create_source(route_fr, row, col)
        row += 1
        self._create_dest(route_fr, row, col)
        row += 1

        names:list = Context.router.shipnames()
        params:dict = Context.router.route_params.get('Local', {})
        init:str = params.get('ship_build', {}).get('ShipName', '')
        if init == "" and names != []:
            init = names[0]
        if Context.router.menu_ship:
            init = Context.router.shiplabel(Context.router.menu_ship)

        self.shipvar:tk.StringVar = tk.StringVar(route_fr, value=init)
        self.shipvar.trace_add("write", Context.ui.ship_selected)
        self.shipdd:th.ComboBox = th.ComboBox(route_fr, self.shipvar, values=names, width=WIDTH2)
        th.Tooltip(self.shipdd, tts["select_ship"])
        self.shipdd.grid(row=row, column=col, padx=5, pady=5)
        col += 1

        cargo_entry:th.Spinbox = th.Spinbox(route_fr, placeholder=lbls['cargo'], from_=0, to=1500, increment=2, width=WIDTH3,
                                            justify=tk.CENTER, name="cargo_entry")
        Context.ui.set_entry(cargo_entry, str(Context.router.cargo))
        cargo_entry.grid(row=row, column=col, padx=5, pady=5)
        th.Tooltip(cargo_entry, tts["cargo"])
        col += 1

        reserve:int = round(Context.router.route_params.get('Local', {}).get('reserve_size', 0), 0)
        self.fuel_res:th.Spinbox = th.Spinbox(route_fr, lbls['fuel_reserve'], width=WIDTH3, from_=0, to=64, justify=tk.CENTER)
        if reserve != 0: Context.ui.set_entry(self.fuel_res, str(reserve))
        th.Tooltip(self.fuel_res, tts["fuel_reserve"])
        self.fuel_res.grid(row=row, column=5, padx=5, pady=5, sticky=tk.W)

        route_fr.grid(row=1, column=0, columnspan=4, sticky=tk.W)

        self._create_buttons(plot_fr, 2, 0)
        self.frame = plot_fr
        return plot_fr

    @catch_exceptions
    def plot(self) -> None:
        """Perform local neutron route plotting."""
        if not self.frame or not self.src_ac or not self.dest_ac: return

        Context.ui.hide_error()
        ship_id:str = Context.router.shipid(self.shipvar.get())
        if ship_id == '':
            Context.ui.show_frame('Local')
            Context.ui.show_error(errs['no_ship'])
            return
        ship:Ship|None = Context.router.load_ship(ship_id)
        if not ship:
            Context.ui.show_frame('Local')
            Context.ui.show_error(errs['ship_not_found'])
            return

        if not ship.has_scoop:
            Context.ui.show_frame('Local')
            Context.ui.show_error(errs['no_scoop'])

        cargo:str = self.frame.nametowidget("cargo_entry").get().strip()
        reserve:str = self.fuel_res.get().strip()
        params:dict = {'from': self._row_value(self.src_ac), 'to': self._row_value(self.dest_ac), 'ship': ship_id,
                       'cargo': int(cargo) if re.match(r"^\d+$", cargo) else 0,
                       'reserve_size': int(round(float(reserve), 0)) if re.match(r"^\d+(\.\d+)?$", reserve) else 0}

        params['fuel'] = ship.tank_size
        # Use live fuel if we reliably know it.
        if ship.id == Context.router.ship_id and Context.router.system and \
           params['from'].casefold() == Context.router.system.casefold() and ship.fuel:
            params['fuel'] = ship.fuel

        for ac, v in ((self.src_ac, params['from']), (self.dest_ac, params['to'])):
            if not v: ac.set_error_style()
        if not params['from'] or not params['to']: return

        # Busy first, so it's drawn before the worker starts loading or searching; its label needs the systems now
        Context.router.src, Context.router.dest = params['from'], params['to']
        Context.ui._show_busy_gui(True)
        Context.router.plot_route('Local', params)


class EngineerPlotter(Plotter):
    """Plotter for Spansh's engineer route: which unlocked engineers to visit, and in what order, for a ship's plan."""

    plan_win:PlanWindow|None = None

    def create_frame(self, parent:th.Frame) -> th.Frame:
        """Create the engineer plotter frame: source, ship and region here, the plan itself in its own window."""
        plot_fr:th.Frame = th.Frame(parent, width=Context.ui.frwidth)
        self._plot_switcher(plot_fr, 0, 0)
        params:dict = Context.router.route_params.get('Engineer', {})

        route_fr:th.Frame = th.Frame(plot_fr)
        self._create_source(route_fr, 0, 0)

        self.regions:dict = {lbls['all_regions']: '', lbls['bubble']: 'bubble', lbls['colonia']: 'colonia'}
        self.regionvar:tk.StringVar = tk.StringVar(route_fr)
        region_dd:th.ComboBox = th.ComboBox(route_fr, self.regionvar, values=list(self.regions), width=WIDTH2)
        th.Tooltip(region_dd, tts["region"])
        region_dd.grid(row=0, column=4, padx=5, pady=5, sticky=tk.W)
        self.regionvar.set(next((k for k, v in self.regions.items() if v == params.get('region', '')), lbls['all_regions']))

        names:list = Context.router.shipnames()
        self.shipvar:tk.StringVar = tk.StringVar(route_fr)
        self.shipdd:th.ComboBox = th.ComboBox(route_fr, self.shipvar, values=names, width=WIDTH2)
        th.Tooltip(self.shipdd, tts["select_ship"])
        self.shipdd.grid(row=1, column=0, padx=5, pady=5, sticky=tk.W)
        self.shipvar.set(Context.router.shiplabel(Context.router.menu_ship) if Context.router.menu_ship else names[0] if names else '')
        self.shipvar.trace_add("write", Context.ui.ship_selected)
        self.shipvar.trace_add("write", lambda *_: self.update_summary())

        edit:th.Button = th.Button(route_fr, text=btns["edit_plan"], command=self.edit, width=WIDTH3)
        th.Tooltip(edit, tts["edit_plan"])
        edit.grid(row=1, column=1, padx=5, sticky=tk.W)

        self.summary:th.Label = th.Label(route_fr, text='')
        self.summary.grid(row=1, column=4, padx=5, pady=5, sticky=tk.W)
        route_fr.grid(row=1, column=0, columnspan=4, sticky=tk.W)

        self._create_buttons(route_fr, 2, 0)

        self.frame = plot_fr
        self.update_summary()
        return plot_fr

    def _ship(self) -> Ship|None:
        """The ship chosen in the menu, showing why if there isn't one."""
        ship:Ship|None = Context.router.load_ship(Context.router.shipid(self.shipvar.get()))
        if ship is None:
            Context.ui.show_frame('Engineer')
            Context.ui.show_error(errs['no_ship'])
        return ship

    def update_summary(self) -> None:
        """Show how many modules the chosen ship's plan still has to engineer, and whether you have the materials."""
        if not self.frame: return
        if self.plan_win and self.plan_win.window.winfo_exists():
            shown:Ship|None = Context.router.load_ship(self.plan_win.ship.id)
            if shown: self.plan_win.refresh(shown)

        shipname:str = ''
        if hasattr(self, 'shipvar') and self.shipvar.get():
            shipname = self.shipvar.get()
        ship:Ship|None = Context.router.load_ship(Context.router.shipid(shipname))
        cat:Catalogue|None = Catalogue.load()
        if not ship or not cat:
            self.summary['text'] = ''
            return

        plan:list = ship.plan
        allowed:set = set(self._allowed(cat))
        n:int = len(cat.request(ship, plan, allowed))
        need, unknown = cat.total(ship, plan, allowed)
        status:str = lbls['plan_short'] if short_mats(need) else '' if unknown else lbls['plan_ready']
        self.summary['text'] = lbls['plan_count'].format(n=n) + status if n else ''

    @catch_exceptions
    def edit(self) -> None:
        """Open the plan window, once the catalogue is fetched off the UI thread."""
        Context.ui.hide_error()
        ship:Ship|None = self._ship()
        if ship is None: return

        def fetch() -> None:
            Catalogue.fetch()
            cat:Catalogue|None = Catalogue.load()
            Context.ui.frame.after(0, lambda: self._open(cat, ship))
        Thread(target=fetch, daemon=True, name="Neutron Dancer engineering catalogue").start()

    def _open(self, cat:Catalogue|None, ship:Ship) -> None:
        """Open the plan window for the ship, or say why not."""
        if cat is None:
            Context.ui.show_error(errs['no_catalogue'])
            return
        allowed:list = self._allowed(cat)
        if not allowed:
            Context.ui.show_error(errs['no_engineers'])
            return
        self.plan_win = PlanWindow(Context.ui.frame.winfo_toplevel(), cat, ship, set(allowed), self.update_summary)

    def _allowed(self, cat:Catalogue) -> list:
        """Unlocked engineers in the chosen region, or all its engineers before the journal reports progress."""
        known:dict = Context.router.engineers
        return [n for n in cat.region(self.regions.get(self.regionvar.get(), '')) if not known or known.get(n) == 'Unlocked']

    @catch_exceptions
    def plot(self) -> None:
        """Ask Spansh which engineers to visit for the plan, limited to unlocked ones in the region."""
        if not self.frame or not self.src_ac: return
        Context.ui.hide_error()
        ship:Ship|None = self._ship()
        src:str = self._row_value(self.src_ac)
        if not src: self.src_ac.set_error_style()
        if ship is None or not src: return

        cat:Catalogue|None = Catalogue.load()
        if cat is None:
            Context.ui.show_error(errs['no_catalogue'])
            return
        allowed:list = self._allowed(cat)
        if not allowed:
            Context.ui.show_error(errs['no_engineers'])
            return
        blueprints:list = cat.request(ship, ship.plan, set(allowed))
        if not blueprints:
            Context.ui.show_error(errs['no_plan'])
            return

        region:str = self.regions.get(self.regionvar.get(), '')
        params:dict = {'source': src, 'ship': ship.id, 'region': region, 'blueprints': blueprints}
        if Context.router.engineers or region: params['engineers'] = allowed

        Context.router.src = src
        Context.ui._show_busy_gui(True)
        Context.router.plot_route('Engineer', params)


class GalaxyPlotter(Plotter):
    """Plotter for galaxy-wide routes."""

    def create_frame(self, parent:th.Frame) -> th.Frame:
        """Create the galaxy plotter frame."""
        plot_fr:th.Frame = th.Frame(parent, width=Context.ui.frwidth)
        row:int = 0; col:int = 0

        params:dict = Context.router.route_params.get('Galaxy', {})

        self._plot_switcher(plot_fr, row, col)

        # First row: source and options
        row += 1; col = 0
        self._create_source(plot_fr, row, col)
        col += 3

        self._create_options(plot_fr, row, col, self.options, params)

        # Row two: destination
        row += 1; col = 0
        self._create_dest(plot_fr, row, col)

        # Row three: ship selection and cargo
        row += 1; col = 0
        if Context.router.shiplist == {}:
            Context.ui.show_error(errs["no_ships"])

        self._create_ship(plot_fr).grid(row=row, column=col, columnspan=5, sticky=tk.W)

        # Row 4: algorithm and fuel reserve
        row += 1; col = 0
        # Spansh takes the names lowercased with underscores, which is how they're saved
        algorithms:list = ['Beam', 'Fuel', 'Fuel Jumps', 'Guided', 'Optimistic', 'Pessimistic']
        self.algorithm:tk.StringVar = tk.StringVar(plot_fr, value=params.get('algorithm', 'beam').replace('_', ' ').title())
        algodd:th.ComboBox = th.ComboBox(plot_fr, self.algorithm, values=algorithms, width=WIDTH2)
        th.Tooltip(algodd, tts["select_algorithm"])
        algodd.grid(row=row, column=col, padx=5, pady=5)

        col += 1
        #self.fuel_res:th.Placeholder = th.Placeholder(plot_fr, lbls['fuel_reserve'], width=WIDTH3, justify=tk.CENTER)
        self.fuel_res:th.Spinbox = th.Spinbox(plot_fr, lbls['fuel_reserve'], width=WIDTH3, from_=0, to=64, justify=tk.CENTER)
        if params.get('reserve_size', 0) != 0:
            Context.ui.set_entry(self.fuel_res, str(params.get('reserve_size')))
        th.Tooltip(self.fuel_res, tts["fuel_reserve"])
        self.fuel_res.grid(row=row, column=col, padx=5, pady=5)

        # Row 5: buttons
        row += 1; col = 0
        self._create_buttons(plot_fr, row, col)

        self.frame = plot_fr
        return plot_fr

    @catch_exceptions
    def plot(self) -> None:
        """Perform galaxy route plotting."""
        if not self.frame:
            return

        Context.ui.hide_error()
        gal_fr:th.Frame = self.frame

        src_ac = gal_fr.nametowidget("source_ac")
        dest_ac = gal_fr.nametowidget("dest_ac")

        if src_ac:
            src_ac.hide_list()
        if dest_ac:
            dest_ac.hide_list()

        ship_id:str = Context.router.shipid(self.shipvar.get())
        if ship_id == '':
            Context.ui.show_frame('Galaxy')
            Context.ui.show_error(errs['no_ship'])
            return

        ship:Ship|None = Context.router.load_ship(ship_id)
        if not ship:
            Context.ui.show_frame('Galaxy')
            Context.ui.show_error(errs['ship_not_found'])
            return

        if not ship.has_scoop:
            Context.ui.show_frame('Galaxy')
            Context.ui.show_error(errs['no_scoop'])

        options = gal_fr.nametowidget("options")

        params:dict = {
            'cargo':int(gal_fr.nametowidget("cargo_entry").get().strip()) if re.match(r"^\d+$", gal_fr.nametowidget("cargo_entry").get().strip()) else 0,
            'max_time': 60,
            'algorithm': self.algorithm.get().lower().replace(' ', '_'),
            'reserve_size':int(round(float(self.fuel_res.get().strip()), 0)) if re.match(r"^\d+(\.\d+)?$", self.fuel_res.get().strip()) else 0,
            'is_supercharged': 1 if options.selection_includes(self.options.index('is_supercharged')) else 0,
            'use_supercharge': 1 if options.selection_includes(self.options.index('use_supercharge')) else 0,
            'use_injections': 1 if options.selection_includes(self.options.index('use_injections')) else 0,
            'exclude_secondary': 1 if options.selection_includes(self.options.index('exclude_secondary')) else 0,
            'refuel_every_scoopable': 1 if options.selection_includes(self.options.index('refuel_every_scoopable')) else 0,
            'fuel_power': ship.fuel_power,
            'fuel_multiplier': ship.fuel_multiplier,
            'optimal_mass': ship.optimal_mass,
            'base_mass': ship.base_mass,
            'tank_size': ship.tank_size,
            'internal_tank_size': ship.internal_tank_size,
            'max_fuel_per_jump': ship.max_fuel_per_jump,
            'range_boost': ship.range_boost,
            'supercharge_multiplier': ship.supercharge_multiplier,
            'injection_multiplier': ship.injection_multiplier
        }

        # src:str = gal_fr.nametowidget("source_ac").get().strip()
        # params["source"] = self._validate_system(src, gal_fr.nametowidget("source_ac"))
        # if params['source'] is None:
        #     Context.ui.show_frame('Galaxy')
        #     return

        # dest:str = gal_fr.nametowidget("dest_ac").get().strip()
        # params['destination'] = self._validate_system(dest, gal_fr.nametowidget("dest_ac"))
        # if params['destination'] is None:
        #     Context.ui.show_frame('Galaxy')
        #     return

        params['source'] = src_ac.get().strip()
        params['destination'] = dest_ac.get().strip()
        Context.router.plot_route('Galaxy', params)
        Context.ui._show_busy_gui(True)


class RichesPlotter(Plotter):
    """Plotter for the "systems containing bodies" route family: Road to Riches and its
    body-type-filtered variants (Ammonia World, Earth-like World, Rocky/HMC World) on
    /api/riches/route, plus Exobiology (Expressway to Exomastery) on /api/exobiology/route."""

    def create_frame(self, parent:th.Frame) -> th.Frame:
        """Create the riches-family plotter frame."""
        plot_fr:th.Frame = th.Frame(parent, width=Context.ui.frwidth)
        row:int = 0; col:int = 0

        params:dict = Context.router.route_params.get(self.route_type, {})
        spec = PLOTTER_SPECS[self.route_type]

        self._plot_switcher(plot_fr, row, col)

        row += 1; col = 0

        # Row 1: source and options
        self._create_source(plot_fr, row, col)

        col2_fr:th.Frame = th.Frame(plot_fr)
        self._create_options(col2_fr, 0, 0, self.options, params)

        # Exobiology's real filtering criterion
        r:int = int(len(self.options) / 2)+2
        if spec.label == "Expressway to Exomastery" and spec.min_value_slider:
            min_value_slider:th.Scale = th.Scale(col2_fr, from_=0, to=20, resolution=1, orient=tk.HORIZONTAL, name="min_value_entry")
            th.Tooltip(min_value_slider, tts["min_species_value"])
            min_value_slider.grid(row=r, column=0, padx=5, pady=5)
            min_value_slider.set(int(params.get('min_value', spec.min_value or 0)) // 1_000_000)
        elif spec.label == "Road to Riches" and spec.min_value_slider:
            min_value_slider:th.Scale = th.Scale(col2_fr, from_=0, to=3_500_000, resolution=50_000, orient=tk.HORIZONTAL, name="min_value_entry")
            th.Tooltip(min_value_slider, tts["min_body_value"])
            min_value_slider.grid(row=r, column=0, padx=5, pady=5)
            min_value_slider.set(int(params.get('min_value', spec.min_value or 5000)))
        col2_fr.grid(row=row, column=4, columnspan=2, rowspan=3, sticky=tk.N)

        # Row 2: destination
        row += 1; col = 0
        self._create_dest(plot_fr, row, col)

        # Row 3: ship
        row += 1; col = 0
        # range:th.Spinbox = self._create_range(plot_fr, row, col, str(params.get('range', "32.0")), 11)
        # range.grid(pady=5)
        self._create_ship(plot_fr).grid(row=row, column=col, columnspan=3, sticky=tk.W)

        row += 1; col = 2
        max_distance_entry:th.Spinbox = th.Spinbox(plot_fr, lbls['max_distance'], from_=0, to=500_000, increment=100, width=WIDTH3, justify=tk.CENTER, name="max_distance_entry")
        Context.ui.set_entry(max_distance_entry, str(params.get('max_system_distance', 5_000)))
        th.Tooltip(max_distance_entry, tts["max_distance"])
        max_distance_entry.grid(row=row, column=col, padx=5, pady=5)

        col = 0
        radius_entry:th.Spinbox = th.Spinbox(plot_fr, lbls['radius'], width=WIDTH3, from_=1, to=99, justify=tk.CENTER,
                                             name="radius_entry")
        Context.ui.set_entry(radius_entry, str(params.get('radius', 25)))
        th.Tooltip(radius_entry, tts["radius"])
        radius_entry.grid(row=row, column=col, padx=5, pady=5, sticky=tk.W)

        col += 1
        #max_results_entry:th.Placeholder = th.Placeholder(plot_fr, lbls['max_results'], width=WIDTH3, justify=tk.CENTER, name="max_results_entry")
        max_results_entry:th.Spinbox = th.Spinbox(plot_fr, lbls['max_results'], from_=1, to=999, width=WIDTH3, justify=tk.CENTER,
                                                  name="max_results_entry")
        Context.ui.set_entry(max_results_entry, str(params.get('max_results', 100)))
        th.Tooltip(max_results_entry, tts["max_results"])
        max_results_entry.grid(row=row, column=col, padx=5, pady=5)

        # Buttons
        row += 1; col = 0
        self._create_buttons(plot_fr, row, col)

        self.frame = plot_fr
        return plot_fr

    @catch_exceptions
    def plot(self) -> None:
        """Perform riches-family route plotting."""
        if not self.frame:
            return

        Context.ui.hide_error()

        src_ac = self.frame.nametowidget("source_ac")
        dest_ac = self.frame.nametowidget("dest_ac")
        options = self.frame.nametowidget("options")

        params:dict = {}

        params['from'] = src_ac.get().strip()

        # Leave destination out entirely for a circular tour starting and ending at the source
        to:str = self._row_value(dest_ac)
        if to != '':
            params['to'] = to
        # range_entry = self.frame.nametowidget("range_entry")
        # params['range'] = range_entry.var.get()
        # if not re.match(r"^\d+(\.\d+)?$", params['range']):
        #     Debug.logger.info(f"Invalid range entry {params['range']}")
        #     Context.ui.show_frame(self.route_type)
        #     range_entry.set_error_style()
        #     return
        ship:tuple|None = self._ship_range()
        if not ship: return
        params['range'] = ship[0]

        radius_entry = self.frame.nametowidget("radius_entry")
        params['radius'] = radius_entry.get().strip()
        if not re.match(r"^\d+(\.\d+)?$", params['radius']):
            Debug.logger.info(f"Invalid radius entry {params['radius']}")
            Context.ui.show_frame(self.route_type)
            radius_entry.set_error_style()
            return

        max_results_entry = self.frame.nametowidget("max_results_entry")
        params['max_results'] = max_results_entry.get().strip()
        if not re.match(r"^\d+$", params['max_results']):
            Debug.logger.info(f"Invalid max results entry {params['max_results']}")
            Context.ui.show_frame(self.route_type)
            max_results_entry.set_error_style()
            return

        for opt in self.options:
            params[opt] = 1 if options.selection_includes(self.options.index(opt)) else 0

        # Body-type-filtered variants (Ammonia/Earth-like/Rocky-metal) fix a body_types filter;
        # Exobiology instead has a real "Minimum Landmark Value" slider (its filtering criterion,
        # since there's no body type to filter by there); plain Road to Riches sends neither, so
        # Spansh finds any valuable body.
        spec = PLOTTER_SPECS[self.route_type]
        if spec.body_types:
            params['body_types'] = spec.body_types
        if spec.min_value_slider:
            min_value_slider = self.frame.nametowidget("min_value_entry")
            params['min_value'] = int(min_value_slider.get()) * (1_000_000 if spec.label == "Expressway to Exomastery" else 1)
        elif spec.min_value is not None:
            params['min_value'] = spec.min_value

        Context.router.plot_route(self.route_type, params)
        Context.ui._show_busy_gui(True)


class TradePlotter(Plotter):
    """Plotter for /api/trade/route. Unlike every other route type, this starts from a
    specific station (not just a system) and has no destination or ship range -- it's a
    closed loop of up to max_hops trade legs, each capped at max_hop_distance."""

    def create_frame(self, parent:th.Frame) -> th.Frame:
        """Create the trade route plotter frame."""
        plot_fr:th.Frame = th.Frame(parent, width=Context.ui.frwidth)
        row:int = 0; col:int = 0

        params:dict = Context.router.route_params.get('Trade', {})
        self._plot_switcher(plot_fr, row, col)

        # Row 1: source station -- a single field, like Spansh's own "Source Station" combobox,
        # rather than picking a system first and a station within it second.
        row += 1; col = 0
        station_ac = th.Autocompleter(plot_fr, lbls["station"], width=30, func=Context.ui.query_station_names, name="station_ac")
        th.Tooltip(station_ac, tts["station"])
        if params.get('system') and params.get('station'):
            Context.ui.set_entry(station_ac, params["system"] +" / " + params['station'])
        station_ac.grid(row=row, column=col, columnspan=3, padx=5, pady=5)

        col += 3
        self._create_options(plot_fr, row, col, self.options, params)

        # Row 2: starting capital and cargo capacity
        row += 1; col = 0
        #starting_capital_entry:th.Placeholder = th.Placeholder(plot_fr, lbls['starting_capital'], width=WIDTH3, justify=tk.CENTER, name="starting_capital_entry")
        starting_capital_entry:th.Spinbox = th.Spinbox(plot_fr, lbls['starting_capital'], from_=1000, to=10000000, increment=1000, width=WIDTH3, justify=tk.CENTER, name="starting_capital_entry")
        Context.ui.set_entry(starting_capital_entry, str(params.get('starting_capital', 1000)))
        th.Tooltip(starting_capital_entry, tts["starting_capital"])
        starting_capital_entry.grid(row=row, column=col, padx=5, pady=5)

        col += 1
        #max_cargo_entry:th.Placeholder = th.Placeholder(plot_fr, lbls['max_cargo'], width=WIDTH3, justify=tk.CENTER,
        # name="max_cargo_entry")
        max_cargo_entry:th.Spinbox = th.Spinbox(plot_fr, placeholder=lbls['cargo_cap'], from_=0, to=1500, increment=2, width=WIDTH3, justify=tk.CENTER, name="max_cargo_entry")
        Context.ui.set_entry(max_cargo_entry, str(params.get('max_cargo', 7)))
        th.Tooltip(max_cargo_entry, tts["max_cargo"])
        max_cargo_entry.grid(row=row, column=col, padx=5, pady=5)

        col += 1
        #max_hops_entry:th.Placeholder = th.Placeholder(plot_fr, lbls['max_hops'], width=WIDTH3, justify=tk.CENTER, name="max_hops_entry")
        max_hops_entry:th.Spinbox = th.Spinbox(plot_fr, lbls['max_hops'], from_=1, to=100, width=WIDTH3, justify=tk.CENTER, name="max_hops_entry")
        Context.ui.set_entry(max_hops_entry, str(params.get('max_hops', 5)))
        th.Tooltip(max_hops_entry, tts["max_hops"])
        max_hops_entry.grid(row=row, column=col, padx=5, pady=5)

        # Row 3: max hops and max hop distance

        row += 1; col = 0
        #max_hop_distance_entry:th.Placeholder = th.Placeholder(plot_fr, lbls['max_hop_distance'], width=WIDTH3, justify=tk.CENTER, name="max_hop_distance_entry")
        max_hop_distance_entry:th.Spinbox = th.Spinbox(plot_fr, lbls['max_hop_distance'], from_=5, to=120, width=WIDTH3, justify=tk.CENTER, name="max_hop_distance_entry")
        Context.ui.set_entry(max_hop_distance_entry, str(params.get('max_hop_distance', 50)))
        th.Tooltip(max_hop_distance_entry, tts["max_hop_distance"])
        max_hop_distance_entry.grid(row=row, column=col, padx=5, pady=5)

        # Row 4: max distance to arrival and max market age
        col += 1
        #max_distance_entry:th.Placeholder = th.Placeholder(plot_fr, lbls['max_distance'], width=WIDTH3, justify=tk.CENTER, name="max_distance_entry")
        max_distance_entry:th.Spinbox = th.Spinbox(plot_fr, lbls['max_distance'], from_=0, to=500_000, increment=100, width=WIDTH3, justify=tk.CENTER, name="max_distance_entry")
        Context.ui.set_entry(max_distance_entry, str(params.get('max_system_distance', 5_000)))
        th.Tooltip(max_distance_entry, tts["max_distance"])
        max_distance_entry.grid(row=row, column=col, padx=5, pady=5)

        col += 1
        #max_price_age_entry:th.Placeholder = th.Placeholder(plot_fr, lbls['max_price_age'], width=WIDTH3, justify=tk.CENTER, name="max_price_age_entry")
        max_price_age_entry:th.Spinbox = th.Spinbox(plot_fr, lbls['max_price_age'], from_=0, to=720, width=WIDTH3, justify=tk.CENTER, name="max_price_age_entry")
        if params.get('max_price_age_days'):
            Context.ui.set_entry(max_price_age_entry, str(params.get('max_price_age_days')))
        th.Tooltip(max_price_age_entry, tts["max_price_age"])
        max_price_age_entry.grid(row=row, column=col, padx=5, pady=5)

        # Buttons
        row += 4; col = 0
        self._create_buttons(plot_fr, row, col)

        self.frame = plot_fr
        return plot_fr


    @catch_exceptions
    def plot(self) -> None:
        """Perform trade route plotting."""
        if not self.frame:
            return

        Context.ui.hide_error()

        station_ac = self.frame.nametowidget("station_ac")
        options = self.frame.nametowidget("options")

        params:dict = {'max_time': 60}

        station:str = station_ac.get().strip()

        # query_station_names() already returns "System / Station" combined strings (matching
        # Spansh's own single-field UI), so a validated match already carries both names --
        # no need for a second Spansh roundtrip just to resolve the system name. Spansh's own
        # /api/trade/route call will error out on a bad system/station combo regardless.
        params["system"], _, params["station"] = station.partition(" / ")

        for entry_name, param_name in (("starting_capital_entry", "starting_capital"), ("max_cargo_entry", "max_cargo"),
                                        ("max_hops_entry", "max_hops"), ("max_hop_distance_entry", "max_hop_distance"),
                                        ("max_distance_entry", "max_system_distance")):
            entry = self.frame.nametowidget(entry_name)
            value:str = entry.get().strip()
            if not re.match(r"^\d+(\.\d+)?$", value):
                Debug.logger.info(f"Invalid {param_name} entry {value}")
                Context.ui.show_frame('Trade')
                entry.set_error_style()
                return
            params[param_name] = value

        # Optional: same convention as Galaxy's fuel_res -- if it's blank or still showing
        # placeholder text, the regex just won't match and we silently omit it (no error
        # state, no aborting the plot), since "leave it unset" is a valid, common choice here.
        max_price_age_entry = self.frame.nametowidget("max_price_age_entry")
        max_price_age_days:str = max_price_age_entry.get().strip()
        if re.match(r"^\d+(\.\d+)?$", max_price_age_days):
            # Spansh takes the age in seconds; the day count is kept to refill the field
            params['max_price_age'] = int(float(max_price_age_days) * 86400)
            params['max_price_age_days'] = max_price_age_days

        for opt in self.options:
            params[opt] = 1 if options.selection_includes(self.options.index(opt)) else 0

        Context.router.plot_route('Trade', params)
        Context.ui._show_busy_gui(True)


class TouristPlotter(Plotter):
    """Plotter for /api/tourist/route -- visits a variable-length list of specific systems
    (e.g. tourist beacons) starting from a source, optionally ending at a final destination
    (dest_ac, left blank for a one-way/looped route)."""

    def create_frame(self, parent:th.Frame) -> th.Frame:
        """Create the tourist route plotter frame."""
        plot_fr:th.Frame = th.Frame(parent, width=Context.ui.frwidth)
        row:int = 0; col:int = 0
        try:
            params:dict = Context.router.route_params.get('Tourist', {})
            self._plot_switcher(plot_fr, row, col)

            # Source, stop list, and optional final destination all live in their own frame --
            # their column layout stays self-contained instead of fighting range/options for
            # columns on shared rows.
            row += 1; col = 0
            route_fr:th.Frame = th.Frame(plot_fr)
            self._create_source(route_fr, 0, 0, add_cmd=lambda: self._add_hop_row(-1))

            self.hop_label = lbls['destination']; self.hop_tooltip = tts['destination']
            self.hops_frame = th.Frame(route_fr)
            self.hop_rows = []
            self._rebuild_hop_rows(params.get('destination_names', []))
            self.hops_frame.grid(row=1, column=0, columnspan=5, sticky=tk.W)

            self._create_dest(route_fr, 2, 0, lbls['final_dest'])
            route_fr.grid(row=row, column=col, columnspan=3, sticky=tk.W)

            # Range and loop -- Tourist only ever has this one option, so a checkbox beats a
            # single-item options listbox.
            col2_fr:th.Frame = th.Frame(plot_fr)
            # self._create_range(col2_fr, 0, 0, str(params.get('range', "32.0")), 13)

            # self.loop_var:tk.IntVar = tk.IntVar(value=1 if params.get('loop', False) else 0)
            # loop_cb:th.Checkbutton = th.Checkbutton(col2_fr, text=lbls['loop'], variable=self.loop_var)
            # th.Tooltip(loop_cb, tts['loop'])
            # loop_cb.grid(row=1, column=0, padx=5, pady=5)
            col2_fr.grid(row=row, column=3, sticky=tk.NW)

            row += 1
            self._create_ship(plot_fr).grid(row=row, column=0, columnspan=4, sticky=tk.W)

            # Buttons
            row += 1; col = 0
            self._create_buttons(plot_fr, row, col)

            self.frame = plot_fr
        except Exception as e:
            Debug.logger.debug(f"Exception {e}")

        return plot_fr


    @catch_exceptions
    def plot(self) -> None:
        """Perform tourist route plotting."""
        if not self.frame:
            return

        Context.ui.hide_error()

        src_ac = self.frame.nametowidget("source_ac")
        dest_ac = self.frame.nametowidget("dest_ac")

        params:dict = {}

        params['source'] = src_ac.get().strip()

        # Leave final_destination out entirely for a one-way/looped route ending at the source
        to:str = self._row_value(dest_ac)
        if to != '':
            params['final_destination'] = to

        # range_entry = self.frame.nametowidget("range_entry")
        # params['range'] = range_entry.var.get()
        # if not re.match(r"^\d+(\.\d+)?$", params['range']):
        #     Debug.logger.info(f"Invalid range entry {params['range']}")
        #     Context.ui.show_frame('Tourist')
        #     range_entry.set_error_style()
        #     return
        ship:tuple|None = self._ship_range()
        if not ship: return
        params['range'] = ship[0]

        # No pre-validation per destination -- Spansh errors on a bad name regardless.
        params['destination_names'] = [v for hop in self.hop_rows if (v := self._row_value(hop['ac'])) != '']
        params['destination'] = params['destination_names']
        if params['destination'] == []:
            params['destination'] = params.get('final_destination', '')
        #params['loop'] = self.loop_var.get()

        Context.router.plot_route('Tourist', params)
        Context.ui._show_busy_gui(True)

class FleetCarrierPlotter(Plotter):
    """Plotter for /api/fleetcarrier/route"""

    starts_from:str = 'carrier'

    def create_frame(self, parent:th.Frame) -> th.Frame:
        """Create the fleet carrier plotter frame."""
        plot_fr:th.Frame = th.Frame(parent, width=Context.ui.frwidth)
        row:int = 0; col:int = 0

        params:dict = Context.router.route_params.get('FleetCarrier', {})
        self._plot_switcher(plot_fr, row, col)

        # Source and the destination list live in their own frame -- their column layout
        # stays self-contained instead of fighting the carrier-type/capacity rows for columns.
        row += 1; col = 0
        route_fr:th.Frame = th.Frame(plot_fr)
        self._create_source(route_fr, 0, 0, add_cmd=lambda: self._add_hop_row(-1))

        self.hop_label = lbls['via_system']; self.hop_tooltip = tts['via_system']
        self.hops_frame = th.Frame(route_fr)
        self.hop_rows = []
        self._rebuild_hop_rows(params.get('destination_names', []))
        self.hops_frame.grid(row=1, column=0, columnspan=5, sticky=tk.W)

        self._create_dest(route_fr, 2, 0)
        route_fr.grid(row=row, column=col, columnspan=4, sticky=tk.W)

        # Row 3
        col = 4
        capacity_used_entry:th.Spinbox = th.Spinbox(plot_fr, lbls['capacity_used'], from_=0, to=100000, increment=10, width=WIDTH3, justify=tk.CENTER, name="capacity_used_entry")
        Debug.logger.debug(f"Setting capacity_used_entry to {params.get('capacity_used')}")
        if params.get('capacity_used'):
            Context.ui.set_entry(capacity_used_entry, str(params.get('capacity_used')))
        th.Tooltip(capacity_used_entry, tts["capacity_used"])
        capacity_used_entry.grid(row=row, column=col, padx=5, pady=5, sticky=tk.NW)

        # self.carrier_type:tk.StringVar = tk.StringVar()
        # self.carrier_type.set(params.get('carrier_type', 'fleet'))

        # row += 1; col = 0
        # l1:th.Label = th.Label(plot_fr, text=lbls["carrier_type"])
        # l1.grid(row=row, column=col, padx=5, pady=5)

        # col += 1
        # r1:th.Radiobutton = th.Radiobutton(plot_fr, text=lbls["fleet_carrier"], variable=self.carrier_type, value='fleet')
        # th.Tooltip(r1, tts['carrier_type'])
        # r1.grid(row=row, column=col, padx=5, pady=5)

        # col += 1
        # r2:th.Radiobutton = th.Radiobutton(plot_fr, text=lbls["squadron_carrier"], variable=self.carrier_type, value='squadron')
        # th.Tooltip(r2, tts['carrier_type'])
        # r2.grid(row=row, column=col, columnspan=4, padx=5, pady=5)

        # Buttons
        row += 1; col = 0
        self._create_buttons(plot_fr, row, col)

        self.frame = plot_fr
        return plot_fr

    @catch_exceptions
    def plot(self) -> None:
        """Perform fleet carrier route plotting."""
        if not self.frame:
            return

        Context.ui.hide_error()

        src_ac = self.frame.nametowidget("source_ac")
        dest_ac = self.frame.nametowidget("dest_ac")

        params:dict = {}

        source_name:str = src_ac.get().strip()
        final_dest:str = dest_ac.get().strip()

        # No pre-validation per destination name -- Spansh errors on a bad one regardless.
        dest_names:list = [v for hop in self.hop_rows if (v := self._row_value(hop['ac'])) != '']

        destinations:list|str = [final_dest] + dest_names if dest_names != [] else final_dest

        capacity_used_entry = self.frame.nametowidget("capacity_used_entry")
        capacity_used:str = capacity_used_entry.get().strip()
        if not re.match(r"^\d+(\.\d+)?$", capacity_used):
            Debug.logger.info(f"Invalid capacity_used entry {capacity_used}")
            Context.ui.show_frame('FleetCarrier')
            capacity_used_entry.set_error_style()
            return

        #carrier_type:str = self.carrier_type.get()
        carrier_type:str = 'fleet'  # TODO: add squadron carrier support
        stats:dict = FLEET_CARRIER_STATS[carrier_type]

        params['source'] = source_name
        params['destination'] = final_dest
        params['destination_names'] = dest_names
        params['destinations'] = destinations
        params['capacity'] = stats['capacity']
        params['mass'] = stats['mass']
        params['capacity_used'] = int(capacity_used)
        params['calculate_starting_fuel'] = "1"

        Context.router.plot_route('FleetCarrier', params)
        Context.ui._show_busy_gui(True)


_BOXEL_RE = re.compile(r"^.+ (?P<prefix>[A-Za-z])(?P<centre>[A-Za-z])-(?P<suffix>[A-Za-z]) (?P<masscode>[a-h])(?:(?P<subnum>\d+)-)?\d*-?$")

def _boxel_coords(prefix:str, centre:str, suffix:str, subnum:int) -> tuple[int, int, int]:
    """ Determine the boxel's coordinates (column, stack, row) within its sector. """
    offset:int = 17576 * subnum + 676 * (ord(suffix.upper()) - 65) + 26 * (ord(centre.upper()) - 65) + (ord(prefix.upper()) - 65)
    row, rem = divmod(offset, 16384)
    stack, column = divmod(rem, 128)
    return column, stack, row

def _boxel_exists(prefix:str, centre:str, suffix:str, masscode:str, subnum:int) -> bool:
    """ Determine if a boxel with the given prefix, centre, suffix, mass code, and subnum can exist. """
    limit:int = 1 << (ord('h') - ord(masscode.lower()))
    return all(c < limit for c in _boxel_coords(prefix, centre, suffix, subnum))

def _boxel_prefix(boxel_input:str) -> str|None:
    """ The boxel's literal name prefix (ready to have a sequence number appended), or None if
    boxel_input doesn't describe a boxel that can actually exist. """
    m = _BOXEL_RE.match(boxel_input)
    if not m:
        return None
    subnum:int = int(m.group('subnum')) if m.group('subnum') else 0
    if not _boxel_exists(m.group('prefix'), m.group('centre'), m.group('suffix'), m.group('masscode'), subnum):
        return None
    return re.sub(r"\d+$", "", boxel_input.strip())

class BoxelPlotter(Plotter):
    """ Surveys a boxel numerically, every candidate system name from start to end. """

    def create_frame(self, parent:th.Frame) -> th.Frame:
        """Create the boxel plotter frame."""
        plot_fr:th.Frame = th.Frame(parent, width=Context.ui.frwidth)
        row:int = 0; col:int = 0

        params:dict = Context.router.route_params.get('Boxel', {})
        self._plot_switcher(plot_fr, row, col)

        row += 1; col = 0
        fields_fr:th.Frame = th.Frame(plot_fr)
        sys:str = Context.router.system
        menu:dict = {}
        if sys and re.match(r"^.+ [A-Za-z]{2}-[A-Za-z] [a-h]\d*-?", sys):
            menu[re.sub(r"[\-\d]+$", "", sys.strip())] = [Context.ui.menu_callback, 'boxel']
        for sys in Context.router.history:
            if re.match(r"^.+ [A-Za-z]{2}-[A-Za-z] [a-h]\d*-?", sys):
                menu[re.sub(r"[\-\d]+$", "", sys.strip())] = [Context.ui.menu_callback, 'boxel']

        boxel_ac:th.Autocompleter = th.Autocompleter(fields_fr, lbls["boxel_name"], width=25, name="boxel_ac", menu=menu,
                                                     func=Context.ui.query_boxels)
        th.Tooltip(boxel_ac, tts["boxel_name"])
        Context.ui.set_entry(boxel_ac, params.get('boxel', ''))
        boxel_ac.grid(row=0, column=0, padx=5, pady=5)

        start_entry:th.Spinbox = th.Spinbox(fields_fr, placeholder=lbls['start_num'], from_=0, to=9999,
                                             width=WIDTH3, justify=tk.CENTER, name="start_entry")
        start_entry.set_text(str(params.get('start', '')), False)
        th.Tooltip(start_entry, tts["start_num"])
        start_entry.grid(row=0, column=1, padx=5, pady=5)

        end_entry:th.Spinbox = th.Spinbox(fields_fr, placeholder=lbls['end_num'], from_=0, to=9999,
                                           width=WIDTH3, justify=tk.CENTER, name="end_entry")
        end_entry.set_text(str(params.get('end', '')), False)
        th.Tooltip(end_entry, tts["end_num"])
        end_entry.grid(row=0, column=2, padx=5, pady=5)

        fields_fr.grid(row=row, column=col, columnspan=5, sticky=tk.W)

        row += 1; col = 0
        self._create_buttons(plot_fr, row, col)

        self.frame = plot_fr
        return plot_fr

    @catch_exceptions
    def plot(self) -> None:
        """ Generate the local, numerically-ordered route and hand it straight to Context.route
        -- mirrors the tail of route_manager.py's Spansh _plotter(), minus the Spansh call. """
        if not self.frame:
            return
        Context.ui.hide_error()

        boxel_ac = self.frame.nametowidget("boxel_ac")
        start_entry = self.frame.nametowidget("start_entry")
        end_entry = self.frame.nametowidget("end_entry")

        boxel_input:str = boxel_ac.get().strip()
        start_text:str = start_entry.get().strip()
        end_text:str = end_entry.get().strip()

        prefix:str|None = _boxel_prefix(boxel_input) if boxel_input else None
        valid_range:bool = bool(re.match(r"^\d+$", start_text)) and bool(re.match(r"^\d+$", end_text))

        if prefix is None or not valid_range:
            Debug.logger.info(f"Invalid boxel entry {boxel_input!r} ({start_text}-{end_text})")
            shape:re.Match|None = _BOXEL_RE.match(boxel_input) if prefix is None else None
            if shape:
                Context.ui.show_error(errs['boxel_impossible'].format(mass_code=shape.group('masscode')))
            else:
                Context.ui.show_error(errs['invalid_boxel'])
            if prefix is None:
                boxel_ac.set_error_style()
            if not valid_range:
                start_entry.set_error_style()
                end_entry.set_error_style()
            return

        start, end = int(start_text), int(end_text)
        if start > end:
            start, end = end, start

        Context.router.route_params['Boxel'] = {'boxel': boxel_input, 'start': start, 'end': end}
        Context.router.last_plot = 'Boxel'

        hdrs:list = ['System Name', 'Jumps']
        rte:list = [[f"{prefix}{n}", 0 if i == 0 else 1] for i, n in enumerate(range(start, end + 1))]

        Context.route = Route(hdrs, rte)
        Context.route.offset = 0
        if not Context.route.fleetcarrier:
            Context.route.offset = -1 # until we're found on the route the next waypoint is its first system
            Context.route.update_route(0, Context.router.system)
        Context.ui.show_frame('Route')
        Context.overlay.update_overlays()
        Context.router.save()


PLOTTER_SPECS:dict = {
    'Local': PlotterSpec(
        label='Safety Dancer', plotter_class=LocalPlotter, url=LOCAL_ROUTE, neutron=True
    ),
    'Galaxy': PlotterSpec(
        label='Galaxy Plotter', plotter_class=GalaxyPlotter, url=SPANSH_GALAXY_ROUTE,
        neutron = True, src_key='source', dest_key='destination',
        options=['is_supercharged', 'use_supercharge', 'use_injections', 'exclude_secondary', 'refuel_every_scoopable']
    ),
    'Neutron': PlotterSpec(
        label='Neutron Plotter', plotter_class=NeutronPlotter, url=SPANSH_ROUTE, neutron=True
    ),
    'Indy': PlotterSpec(
        label='Indestinate\'s Plotter', plotter_class=IndyPlotter, url=INDY_ROUTE, neutron=True, src_key='start', dest_key='dest'
    ),
    'EDGIS': PlotterSpec(
        label='EDGIS Neutron Plotter', plotter_class=EdgisPlotter, url=EDGIS_ROUTE, neutron=True
    ),
    'RtoR': PlotterSpec(
        label='Road to Riches', plotter_class=RichesPlotter, url=SPANSH_RICHES_ROUTE,
        options=['use_mapping_value', 'avoid_thargoids', 'loop'], min_value=1000000, min_value_slider=True
    ),
    'Exobiology': PlotterSpec(
        label='Expressway to Exomastery', plotter_class=RichesPlotter, url=SPANSH_EXOBIOLOGY_ROUTE,
        options=['avoid_thargoids', 'loop'], min_value=10000000, min_value_slider=True
    ),
    'Trade': PlotterSpec(
        label='Trade Planner', plotter_class=TradePlotter, url=SPANSH_TRADE_ROUTE,
        src_key='system',
        options=['requires_large_pad', 'allow_prohibited', 'allow_planetary', 'allow_player_owned',
                 'allow_restricted_access', 'unique', 'permit']
    ),
    'Tourist': PlotterSpec(
        label='Tourist Route', plotter_class=TouristPlotter, url=SPANSH_TOURIST_ROUTE,
        src_key='source', dest_key='final_destination'
    ),
    'FleetCarrier': PlotterSpec(
        label='Fleet Carrier Router', plotter_class=FleetCarrierPlotter, url=SPANSH_FLEETCARRIER_ROUTE,
        src_key='source', dest_key='destination'
    ),
    'Engineer': PlotterSpec(
        label='Engineer Plotter', plotter_class=EngineerPlotter, url=SPANSH_ENGINEER_ROUTE, src_key='source'
    ),
    'Boxel': PlotterSpec(
        label='Boxel Surveyor', plotter_class=BoxelPlotter, url=SPANSH_SYSTEMS, src_key='boxel'
    ),
    'EarthLike': PlotterSpec(
        label='Earth-like World Route', plotter_class=RichesPlotter, url=SPANSH_RICHES_ROUTE,
        options=['avoid_thargoids', 'loop'], body_types=['Earth-like world'], min_value=1
    ),
    'Ammonia': PlotterSpec(
        label='Ammonia World Route', plotter_class=RichesPlotter, url=SPANSH_RICHES_ROUTE,
        options=['avoid_thargoids', 'loop'], body_types=['Ammonia world'], min_value=1
    ),
    'RockyMetal': PlotterSpec(
        label='Rocky/HMC World Route', plotter_class=RichesPlotter, url=SPANSH_RICHES_ROUTE,
        options=['avoid_thargoids', 'loop'], body_types=['Rocky body', 'High metal content world'], min_value=1
    )
}
