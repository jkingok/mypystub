import toga

from ... import system


class TaSelection(toga.Selection):

    def _create(self):
        if system.get_platform() == "android":
            from .android import TaSelectionImpl
            impl = TaSelectionImpl(interface=self)
        else:
            impl = super()._create()
        return impl
    # _create

# TaSelection

version = "2.0.1"
version_date = "2024-02-09 - 2026-11-18"
