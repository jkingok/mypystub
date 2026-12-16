from toga_android.widgets.webview import WebView


class OAuthWebViewImpl(WebView):
    
    def create(self):
        super().create()
        self.client.shouldOverrideUrlLoading = self.android_shouldOverrideUrlLoading
    # create
            
    def android_shouldOverrideUrlLoading(self, webview, webresourcerequest):
        allow = True
        url = webresourcerequest.getUrl().toString()
        if self.interface._redirect_uri is None:
            allow = True
        elif url.startswith(self.interface._redirect_uri):
            allow = False
            self.interface._result_future.set_result(url)
            self.interface._redirect_uri = None
        # print(f"android_shouldOverrideUrlLoading: allow = {allow}")
        return not allow
    # android_shouldOverrideUrlLoading

# OAuthWebViewImpl
