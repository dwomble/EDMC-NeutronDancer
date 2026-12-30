"""Temporary: time Tk calls by command; run with -p tests.tkprof."""
import os
import tkinter as tk
from tkinter import ttk
from collections import defaultdict
from time import perf_counter

totals:dict = defaultdict(lambda: [0, 0.0])


class Proxy:
    """Time each tkapp.call by its command name."""
    def __init__(self, app) -> None:
        self._app = app

    def call(self, *args):
        flat:tuple = args[0] if len(args) == 1 and isinstance(args[0], tuple) else args
        cmd:str = str(flat[0]) if flat else ''
        key:str = f"{cmd.split('.')[-1].strip('!').rstrip('0123456789')} {flat[1]}" if cmd.startswith('.') and len(flat) > 1 else cmd
        t:float = perf_counter()
        try:
            return self._app.call(*args)
        finally:
            totals[key][0] += 1
            totals[key][1] += perf_counter() - t

    def __getattr__(self, name):
        return getattr(self._app, name)


init = tk.Tk.__init__

def patched(self, *a, **k) -> None:
    init(self, *a, **k)
    self.tk = Proxy(self.tk)
    if os.environ.get('TKTHEME'): ttk.Style(self).theme_use(os.environ['TKTHEME'])

tk.Tk.__init__ = patched


def pytest_terminal_summary(terminalreporter) -> None:
    rows:list = sorted(totals.items(), key=lambda kv: -kv[1][1])[:30]
    terminalreporter.write_line("Tk calls by command (count, seconds):")
    for key, (n, secs) in rows: terminalreporter.write_line(f"{secs:8.2f}s {n:7d}  {key}")
