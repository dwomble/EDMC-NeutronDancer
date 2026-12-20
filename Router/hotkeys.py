from .utils.debug import Debug, catch_exceptions
from .utils.misc import singleton
from .context import Context

try:
    import EDMCHotkeys as hotkeys #type: ignore
except ImportError:
    Debug.logger.warning(f"EDMC Hotkeys not installed")
    hotkeys = None

@singleton
class Hotkeys:
    def __init__(self) -> None:
        # Only initialize if it's the first time
        if not hotkeys: return

        for cmd in ("next", "previous", "copy"):
            if not hotkeys.register_action(
                hotkeys.Action(id=f"{Context.plugin_name}-{cmd}",
                            label=cmd,
                            plugin=Context.plugin_name,
                            callback=getattr(self, cmd),
                            thread_policy="main",
                            cardinality="single"
                            )):
                Debug.logger.debug(f"Error registering {cmd} hotkey")

    # Like the chat commands: moving puts the new waypoint in the clipboard, and copy puts the system to jump to there
    @staticmethod
    def next(*, payload=None, source="hotkey", hotkey=None) -> None:
        if Context.route.route == []: return
        Context.router.update_route(1, copy=True)
    @staticmethod
    def previous(*, payload=None, source="hotkey", hotkey=None) -> None:
        if Context.route.route == []: return
        Context.router.update_route(-1, copy=True)
    @staticmethod
    def copy(*, payload=None, source="hotkey", hotkey=None) -> None:
        if Context.route.route == []: return
        Context.router.copy_next()