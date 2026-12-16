from toga_winforms.widgets.webview import WebView


class OAuthWebViewImpl(WebView):

    def winforms_initialization_completed(self, sender, args):
        super().winforms_initialization_completed(sender, args)
        settings = self.native.CoreWebView2.Settings
        # enable password auto-fill
        settings.IsPasswordAutosaveEnabled = True
    # winforms_initialization_completed

    def winforms_navigation_starting(self, sender, event):
        """
        Check if the redirect_uri is about be be called, prevent navigation
        and return the Url
        """
        # print(f"winforms_navigation_starting: {event.Uri}")
        if self.interface._redirect_uri is None:
            return
        if event.Uri.startswith(self.interface._redirect_uri):
            self.interface._result_future.set_result(event.Uri)
            self.interface._redirect_uri = None
            event.Cancel = True
    # winforms_navigation_starting


version = "1.0.0"
version_date = "2026-08-07 - 2026-08-07"
