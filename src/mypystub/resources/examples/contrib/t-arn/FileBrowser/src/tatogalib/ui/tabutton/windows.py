from toga_winforms.widgets import button

from System.Drawing import Bitmap, Size


class TaButtonImpl(button.Button):

    def set_icon(self, icon, size=-1):
        if size == -1:
            # Scale icon to to a 32x32 CSS pixel bitmap.
            size = 32
        self._icon_size = size

        # adapted code from winforms implementation
        self._icon = icon
        if icon:
            self.native.Image = Bitmap(
                icon._impl.bitmap,
                Size(self.scale_in(size), self.scale_in(size))
            )
        else:
            self.native.Image = None
    # set_icon

    # Refreshing could change icon DPI, which means that the
    # icon should be reassigned by the new scale.
    def refresh(self):
        super().refresh()  # Widget.refresh()

        # adapted code from winforms implementation
        if self._icon:
            self.native.Image = Bitmap(
                self._icon._impl.bitmap,
                Size(self.scale_in(self._icon_size), self.scale_in(self._icon_size))
            )
    # refresh
