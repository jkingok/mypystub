import asyncio
from typing import Any
from urllib.parse import urlparse, parse_qs

import toga

from ... import system


class OAuthWebView(toga.WebView):
    """
    A custom WebView for Windows and Android to implement the OAuth Code Flow
    as specified in RFC 6749
    
    .. code-block:: python
    
        from tatogalib.ui.oauthwebview import OAuthWebView
        webView = OAuthWebView(style=Pack(flex=1))
        code = await webView.get_authorization_code(auth_url)

    """


    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._redirect_uri = None
        self._result_future = None
    # __init__

    def _create(self) -> Any:
        self._redirect_uri = None
        if system.get_platform() == "windows":
            from .windows import OAuthWebViewImpl
        elif system.get_platform() == "android":
            from .android import OAuthWebViewImpl
        else:
            raise RuntimeError("OAuthWebView is not supported on this platform")
        impl = OAuthWebViewImpl(interface=self)
        return impl
    # _create

    def abort_oauth_code_flow(self):
        """
        Stop waiting for the authorization code
        """
        if self._redirect_uri is not None:
            if not self._result_future.done():
                self._result_future.set_result(None)
            self._redirect_uri = None
    # abort_oauth_code_flow

    def _extract_code(self, url):
        parsed_url = urlparse(url)
        query_params = parse_qs(parsed_url.query)
        return query_params.get("code", [None])[0]
    # _extract_code

    async def get_authorization_code(self, auth_url):
        """
        Start the OAuth Code Flow and wait for the authorisation code
        
        :param str auth_url: The auth URL to call. It must contain the auth endpoint,
                             the response_type=code, the client_id and the redirect_uri
        
        :returns: The authorization code or None
        :rtype: str | None
        """
        self._redirect_uri = self._parse_redirect_uri(auth_url)
        if self._redirect_uri is None:
            await asyncio.sleep(0.1)
            return "redirect_uri is missing in auth_url"
        self._result_future = asyncio.Future()
        # start navigation
        self.url = auth_url
        # wait for authorization code
        await self._result_future
        url = self._result_future.result()
        code = self._extract_code(url)
        return code
    # get_authorization_code

    def _parse_redirect_uri(self, url):
        parsed_url = urlparse(url)
        query_param = parse_qs(parsed_url.query)
        if "redirect_uri" in query_param:
            return str(query_param["redirect_uri"][0])
        else:
            return None
    # _parse_redirect_uri


version = "1.0.2"
version_date = "2026-08-07 - 2026-08-14"
