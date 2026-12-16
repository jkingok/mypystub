from rubicon.objc import ObjCClass


class ClipboardImpl:
    
    def __init__(self, interface):
        self.interface = interface
        self._pasteboard = ObjCClass("UIPasteboard").generalPasteboard
    # __init__

    def clear(self):
        self._pasteboard.setItems_([])
    # clear

    def get_text(self):
        text = self._pasteboard.string
        return None if text is None else str(text)
    # get_text

    def set_text(self, text):
        if text is None:
            self.clear()
        else:
            self._pasteboard.setString_(str(text))
    # set_text


version = "0.1.0"
version_date = "2026-11-28 - 2026-11-28"
