"""Undoing the handlers a run sets with togax_jkingok.

A script shares the launcher's ``togax_jkingok``, so a Back handler it doesn't
remove, or a handler it sets for what other apps share, would outlive its run
and take the launcher's Back or shares. While it runs they're its own, as when
it's a standalone app; :class:`Handlers` gives them back when the run ends.
"""

from __future__ import annotations

from togax_jkingok import back, incoming

_rebuilds = 0  # times the launcher was built again for a new Android Activity


def launcher_rebuilt() -> None:
    """The launcher is being built again, for a new Android Activity.

    What's shared waits for the new launcher, which listens once it's built. A
    run still going must not put back the old launcher's handlers when it ends.
    """
    global _rebuilds
    _rebuilds += 1
    incoming.on_receive(None)


class Handlers:
    """The Back and share handlers at the start of a run, to go back to."""

    def __init__(self) -> None:
        """Snapshot them."""
        self.rebuilds = _rebuilds
        self.undo = (back.snapshot(), incoming.snapshot())

    def restore(self) -> None:
        """Put them back, unless they belong to a launcher since replaced."""
        if self.rebuilds != _rebuilds:
            return
        for undo in self.undo:
            undo()
