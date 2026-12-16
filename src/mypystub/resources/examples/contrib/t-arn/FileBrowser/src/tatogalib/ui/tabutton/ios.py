from travertino.size import at_least
from toga_iOS.widgets import button


class TaButtonImpl(button.Button):

    def set_icon(self, icon, size=-1):
        if size == -1:
            # Scale icon to to a 48x48 CSS pixel bitmap drawable.
            size = 48
        self._icon_size = size

        self._icon = icon
        # forState=0 is UIControlStateNormal
        if icon:
            self.native.setImage(icon._impl._as_size(size), forState=0)
        else:
            self.native.setImage(None, forState=0)
    # set_icon

    def rehint(self):
        super().rehint()
        if self._icon:
            # Icons aren't considered "inside" the button, so they aren't part of the
            # "measured" size. Hardcode a button size of 48x48 pixels with 10px of
            # margin (in CSS pixels).
            self.interface.intrinsic.width = at_least(self._icon_size + 20)
            self.interface.intrinsic.height = self._icon_size + 20
    # rehint

# TaButtonImpl
