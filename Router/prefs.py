import tkinter as tk
from tkinter import ttk, font
from tkinter import filedialog, messagebox
from pathlib import Path
from dataclasses import dataclass
from typing import Any, Optional
from typing import Any, Optional
import myNotebook as nb # type: ignore

from config import config # type: ignore

from .utils.misc import singleton
from .utils.debug import Debug, catch_exceptions

from .constants import ROUTE_DIR, GH_PROJECT, COPY_JUMP, COPY_GALMAP, cnf
from .context import Context

@dataclass
class Pref:
    pref_type:str
    name:str
    desc:str
    var_type:type[tk.StringVar]|type[tk.BooleanVar]|type[tk.IntVar]
    entry_type:type[nb.EntryMenu]|type[nb.Checkbutton]|type[ttk.Combobox]|type[tk.Listbox]
    default:Optional[Any] = None

PREFS = [
    Pref('dir', 'routes_directory', cnf['routes_directory'], tk.StringVar, nb.EntryMenu),
    Pref('bool', 'cooldown_popup', cnf['show_carrier_cooldown'], tk.BooleanVar, nb.Checkbutton),
    Pref('copy', 'copy_on', cnf['copy_on'], tk.IntVar, ttk.Combobox, default=COPY_JUMP | COPY_GALMAP),
    Pref('routers', 'hidden_routers', cnf['hidden_routers'], tk.StringVar, tk.Listbox,
         default=['Local', 'EarthLike', 'Ammonia', 'RockyMetal']),
    Pref('bool', 'install_prereleases', cnf['install_prereleases'], tk.BooleanVar, nb.Checkbutton, default=False),
    ]

@singleton
class Prefs:
    def __init__(self) -> None:
        self.pref_vars:dict = {}
        self.router_names:list = []
        self.chosen:tuple = () # The routers selected in the settings' listbox, until they're saved
        self.router_vars:dict = {}
        self._load_prefs()

    @catch_exceptions
    def prefs_frame(self, parent:tk.Frame) -> nb.Frame:
        """ Return a TK Frame for adding to the EDMC settings dialog """

        def select_folder(entry:nb.EntryMenu, var:tk.StringVar):
            # Open the folder selection dialog
            fpath = filedialog.askdirectory(title="Select a Directory", initialdir=var.get())
            # Check if the user selected a folder or cancelled
            if not fpath:
                return
            var.set(fpath)
            entry.delete(0, tk.END)
            entry.insert(0, fpath)

        self.plugin_frame:tk.Frame = parent
        frame:nb.Frame = nb.Frame(parent)
        # Make the second column fill available space
        frame.columnconfigure(1, weight=1)

        prefsfr:nb.Frame = nb.Frame(frame)
        prefsfr.columnconfigure(3, weight=1)
        prefsfr.rowconfigure(60, weight=1)
        prefsfr.grid(sticky=tk.NW)

        props = font.Font(name="TkDefaultFont", exists=True).actual()
        props["weight"] = "bold"
        bold:font.Font = font.Font(**props)

        row:int = 0; col:int = 0
        nb.Label(prefsfr, text=cnf["options"], justify=tk.LEFT, font=bold).grid(row=row, column=col, padx=10, pady=5, sticky=tk.NW)

        row += 1; col = 0
        # variable, label, variable type, object type
        for k in PREFS:
            match k.pref_type:
                case 'bool':
                    self.pref_vars[k.name] = tk.BooleanVar(value=config.get(f"{Context.plugin_name}_{k.name}", k.default or False))
                    nb.Checkbutton(prefsfr, text=k.desc, variable=self.pref_vars[k.name]).grid(row=row,   column=col, columnspan=2, padx=10, pady=0, sticky=tk.W)
                case 'str':
                    self.pref_vars[k.name] = tk.StringVar(value=config.get(f"{Context.plugin_name}_{k.name}", k.default))
                    nb.Label(prefsfr, text=k.desc).grid(row=row, column=col, padx=10, pady=5, sticky=tk.W)
                    col += 1
                    nb.EntryMenu(prefsfr, textvariable=self.pref_vars[k.name], width=50, validate='all').grid(row=row, column=col, padx=5, pady=5, sticky=tk.W)
                case 'dir':
                    dir = config.get(f"{Context.plugin_name}_{k.name}", str(Path(Context.plugin_dir) / ROUTE_DIR))
                    self.pref_vars[k.name] = tk.StringVar(value=dir)
                    nb.Label(prefsfr, text=k.desc).grid(row=row, column=col, padx=10, pady=5, sticky=tk.W)
                    col += 1
                    entry:nb.EntryMenu = nb.EntryMenu(prefsfr, textvariable=self.pref_vars[k.name], width=75)
                    entry.grid(row=row, column=col, padx=5, pady=5, sticky=tk.W)
                    entry.bind("<Button-1>", lambda e, en=entry, v=self.pref_vars[k.name]: select_folder(en, v))
                case 'copy':
                    # The choices are listed in bitmap order, so a choice's index is its value
                    var:tk.IntVar = tk.IntVar(value=getattr(self, k.name))
                    self.pref_vars[k.name] = var
                    nb.Label(prefsfr, text=k.desc).grid(row=row, column=col, padx=10, pady=5, sticky=tk.W)
                    col += 1
                    cb:ttk.Combobox = ttk.Combobox(prefsfr, values=cnf['copy_choices'], state='readonly', width=25)
                    cb.current(var.get())
                    cb.bind('<<ComboboxSelected>>', lambda e, c=cb, v=var: v.set(c.current()))
                    cb.grid(row=row, column=col, padx=5, pady=5, sticky=tk.W)
                case 'routers':
                    # height:int = 5
                    nb.Label(prefsfr, text=k.desc).grid(row=row, column=col, padx=10, pady=5, sticky=tk.NW)
                    col += 1
                    # lbfr:nb.Frame = nb.Frame(prefsfr, height=height)
                    # lbfr.grid(row=row, column=col, padx=10, pady=5, sticky=tk.NW)
                    # lbfr.rowconfigure(0, weight=1); lbfr.columnconfigure(0, weight=1)
                    # self.router_names = list(Context.router.route_types)
                    # scrollbar:tk.Scrollbar = tk.Scrollbar(lbfr, orient=tk.VERTICAL)
                    # lb:tk.Listbox = tk.Listbox(lbfr, selectmode=tk.MULTIPLE, exportselection=False, height=height, width=0, yscrollcommand=scrollbar.set)
                    # scrollbar.config(command=lb.yview)
                    # for i, n in enumerate(self.router_names):
                    #     lb.insert(tk.END, Context.router.route_types[n])
                    #     if n not in getattr(self, k.name): lb.selection_set(i)
                    # lb.bind('<<ListboxSelect>>', lambda e, w=lb: setattr(self, 'chosen', w.curselection()))
                    # lb.grid(row=0, column=0, sticky=tk.W)
                    # scrollbar.grid(row=0, column=1, sticky=tk.NS)
                    # self.chosen = ()
                    self.router_vars = {n: tk.BooleanVar(value=n not in getattr(self, k.name)) for n in Context.router.route_types}
                    cbfr:nb.Frame = nb.Frame(prefsfr)
                    cbfr.grid(row=row, column=col, padx=5, pady=5, sticky=tk.NW)
                    for i, (n, v) in enumerate(self.router_vars.items()):
                        cb = nb.Checkbutton(cbfr, text=Context.router.route_types[n], variable=v)
                        cb.grid(row=i // 3, column=i % 3, padx=5, sticky=tk.W)

            row += 1; col = 0

        ttk.Separator(frame).grid(row=row, columnspan=99, pady=5 * 2, sticky=tk.EW)
        row += 1

        Context.overlay.prefs_display(frame)
        return frame


    def save_prefs(self) -> None:
        was:bool = bool(config.get_bool(f"{Context.plugin_name}_local_router"))
        for k in PREFS:
            var:tk.Variable|None = self.pref_vars.get(k.name)
            val = var.get() if var else getattr(self, k.name)
            # Nothing selected would leave the Route menu empty, so that keeps the last choice
            # if k.pref_type == 'routers' and self.chosen: val = [n for i, n in enumerate(self.router_names) if i not in self.chosen]
            if k.pref_type == 'routers' and any(v.get() for v in self.router_vars.values()):
                val = [n for n, v in self.router_vars.items() if not v.get()]
            config.set(f"{Context.plugin_name}_{k.name}", val)
            setattr(self, k.name, config.get(f"{Context.plugin_name}_{k.name}"))
        config.set(f"{Context.plugin_name}_local_router", 'Local' not in self.hidden_routers)
        Context.overlay.save_prefs()
        Context.ui.refresh_route_types()

        # Turning the local router on fetches its data; turning it off frees the memory and offers to free the disk
        now:bool = bool(config.get_bool(f"{Context.plugin_name}_local_router"))
        if now and not was: Context.localdata.check_local_data()
        if was and not now:
            Context.router.local = None
            size:int = Context.localdata.size()
            if size and messagebox.askyesno(cnf['options'], cnf['local_delete'].format(s=size / 1e9), parent=self.plugin_frame):
                Context.localdata.delete()

        # If they turned on prerelease updates, for a check for updates now
        if not Context.updater.accept_prerelease and config.get_bool(f"{Context.plugin_name}_install_prereleases"):
            Context.updater.accept_prerelease = True
            Context.updater.check_for_update(Context.plugin_version, interval=0)


    def _load_prefs(self) -> None:
        """ Read frame data from the EDMC config. """
        # Migration, remove later: copy_on_jump and copy_on_galmap became the copy_on bitmap
        name:str = Context.plugin_name
        jump, galmap = f"{name}_copy_on_jump", f"{name}_copy_on_galmap"
        if config.get(f"{name}_copy_on") is None and (config.get(jump) is not None or config.get(galmap) is not None):
            bits:int = COPY_JUMP if config.get_bool(jump, default=True) else 0
            if config.get_bool(galmap, default=True): bits |= COPY_GALMAP
            config.set(f"{name}_copy_on", bits)
            config.delete(jump, suppress=True)
            config.delete(galmap, suppress=True)

        for k in PREFS:
            key:str = f"{Context.plugin_name}_{k.name}"
            # An option never saved takes its default, as its checkbox in the settings shows it
            res = config.get_bool(key, default=bool(k.default)) if k.pref_type == 'bool' else config.get(key)
            if k.pref_type == 'copy': res = config.get_int(key, default=k.default)
            if k.pref_type == 'routers': res = config.get_list(key, default=k.default)
            setattr(self, k.name, res)

        # Migration, remove later: Safety Dancer had its own checkbox before it joined the routers listbox
        if config.get(f"{name}_hidden_routers") is None and config.get_bool(f"{name}_local_router"):
            self.hidden_routers = [r for r in self.hidden_routers if r != 'Local']
