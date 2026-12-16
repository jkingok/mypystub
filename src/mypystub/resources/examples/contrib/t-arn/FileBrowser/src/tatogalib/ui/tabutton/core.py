import toga

from ... import system


class TaButton(toga.Button):
    """
    Extends toga.Button with the feature to define the size of the icon.
    
    .. code-block:: python
    
        from tatogalib.ui.tabutton import TaButton
        button = TaButton("", on_press=self.button_pressed)
        icon = toga.Icon(self.app.paths.app / "resources/50x50.png")
        button.set_icon(icon, 30)

    """

    def _create(self):
        plat = system.get_platform()
        if plat == "android":
            from .android import TaButtonImpl
        elif plat == "windows":
            from .windows import TaButtonImpl
        elif plat == "iOS":
            from .ios import TaButtonImpl
        else:
            raise NotImplementedError(f"TaButton is not implemented for {plat}")
        impl = TaButtonImpl(interface=self)
        return impl
    # _create

    def set_icon(self, icon, size=-1):
        """Sets the icon of the button
        
        :param icon: The icon to display on the button. Can be specified as any valid
            `icon content <IconContent>`.
        :param int size: The size in CSS pixels. When size is -1 or missing, the default size is used
        """
        self._impl.set_icon(icon, size)
        self._impl.set_text(None)
        self.refresh()
    # set_icon

# TaButton

version = "2.1.0"
version_date = "2024-02-20 - 2026-11-30"
