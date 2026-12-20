import tkinter as tk
from typing import Any
from theme import theme  # type: ignore
from config import config  # type: ignore

LIGHT_BAR:str = "#3d8fd1"
LIGHT_EDGE:str = "grey70"

class Progressbar(tk.Canvas):
    """ A flat, determinate progress bar whose colours follow EDMC's theme """
    def __init__(self, master:tk.Misc, value:float = 0, maximum:float = 100, length:int = 100, height:int = 8,
                 color:str|None = None, **kw) -> None:
        self._value:float = value
        self._max:float = maximum
        self._color:str|None = color
        kw.setdefault('background', tk.Frame()['background']) # matching a frame lets EDMC's theme recolour it
        tk.Canvas.__init__(self, master, width=length, height=height, highlightthickness=0, borderwidth=0, **kw)
        self.bind('<Configure>', lambda e: self._draw())
        theme.update(self)
        self._draw()

    def configure(self, cnf=None, **kw) -> Any:
        if isinstance(cnf, dict): kw, cnf = {**cnf, **kw}, None
        if 'length' in kw: kw['width'] = kw.pop('length')
        self._value = kw.pop('value', self._value)
        self._max = kw.pop('maximum', self._max)
        self._color = kw.pop('color', self._color)

        result = super().configure(cnf, **kw) if cnf or kw else None
        self._draw()
        return result

    config = configure

    def cget(self, key:str) -> Any:
        if key == 'value': return self._value
        if key == 'maximum': return self._max
        if key == 'length': return super().cget('width')
        return super().cget(key)

    __getitem__ = cget

    def step(self, amount:float = 1.0) -> None:
        """ Advance the value, wrapping at maximum like ttk's """
        self.configure(value=(self._value + amount) % self._max if self._max else 0)

    def _draw(self) -> None:
        c:dict = getattr(theme, 'current', None) or {}
        dark:bool = bool(c) and config.get_int('theme') > 0
        bar:str = self._color or (c['foreground'] if dark else LIGHT_BAR)
        edge:str = c.get('disabledforeground', c['foreground']) if dark else LIGHT_EDGE

        w:int = self.winfo_width() if self.winfo_width() > 1 else int(super().cget('width'))
        h:int = self.winfo_height() if self.winfo_height() > 1 else int(super().cget('height'))
        frac:float = max(0.0, min(1.0, self._value / self._max)) if self._max else 0.0

        self.delete('all')
        self.create_rectangle(0, 0, w - 1, h - 1, outline=edge)
        if frac: self.create_rectangle(1, 1, 1 + (w - 2) * frac, h - 1, fill=bar, width=0)
