"""Registering the launcher's own Toga backend classes (``toga.register_impl``).

Where the launcher needs a Toga widget to behave differently on one platform,
it subclasses that backend's class and decorates it with
``@toga.register_impl("Name")``, rather than patching Toga's modules. The
class is defined (and so registered) by a function, called before the
launcher makes its first such object: only objects made afterwards use it.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

log = logging.getLogger(__name__)


def register(name: str, define: Callable[[], object], what: str) -> bool:
    """Call `define`, which registers Toga's `name`; False if it can't be.

    Not once Toga has loaded its own `name` (which would only reach objects
    made later, with Toga's warning) or something else has registered one, and
    not if `define` finds the backend isn't as it expects (it raises ImportError
    or AttributeError before decorating its class). `what` says, for the log,
    what is lost then.
    """
    from toga.platform import get_factory

    if name in vars(get_factory()):
        log.warning(f"{what}: Toga's {name} is already in use")
        return False
    try:
        define()
    except (ImportError, AttributeError) as error:
        log.warning(f"{what}: {error}")
        return False
    return True


class Registrations:
    """What Toga's ``toga_core`` factory holds, to put back after a run.

    A script run in the launcher shares its Toga, so a ``register_impl`` it
    makes would otherwise outlive the run: the launcher, and every later
    script, would make that class instead of the one they expect. A run takes
    a snapshot when it starts and restores it when it ends, as it does for
    ``sys.path`` and the environment.

    Toga has no public API to undo a registration, so this copies the factory's
    instance attributes: the classes it has loaded or been given, and its
    ``_overrides`` record of registrations. ``tests/test_impls_restore.py``
    checks that against the Toga installed, so a change there fails the tests
    rather than the restore. Objects made during the run keep their classes.
    """

    def __init__(self) -> None:
        """Snapshot the factory; nothing to restore without a backend."""
        try:
            from toga.platform import get_factory

            self.factory: Any = get_factory()
        except Exception:  # noqa: BLE001  (no backend: nothing registered)
            self.factory = None
            return
        self.attributes = dict(vars(self.factory))
        self.overrides = dict(getattr(self.factory, "_overrides", {}))

    def restore(self) -> None:
        """Put the factory's registrations back as they were at the snapshot.

        A name registered during the run goes back to the class the factory
        had then, or is forgotten (so it loads from its entry point again). A
        class Toga merely loaded during the run is left: that changes nothing.
        """
        if self.factory is None:
            return
        current = vars(self.factory)
        overrides = getattr(self.factory, "_overrides", {})
        changed = sorted(
            name
            for name in set(overrides) | set(self.overrides)
            if overrides.get(name) is not self.overrides.get(name)
        )
        for name in changed:
            if name in self.attributes:
                current[name] = self.attributes[name]
            else:
                current.pop(name, None)
        self.factory._overrides = dict(self.overrides)
        if changed:
            log.info(f"Registrations made by the run undone: {', '.join(changed)}")
