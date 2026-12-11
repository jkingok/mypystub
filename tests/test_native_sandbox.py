"""native.available: the sandboxed Mac build falls back to the mobile tools."""

from mypystub import native

SANDBOX = {"APP_SANDBOX_CONTAINER_ID": "au.id.jking.mypystub"}


def test_sandboxed_mac_has_no_native_mode() -> None:
    assert native.sandboxed(SANDBOX)
    assert not native.available("darwin", SANDBOX)


def test_unsandboxed_desktops_keep_native_mode() -> None:
    assert not native.sandboxed({})
    assert native.available("darwin", {})
    assert native.available("linux", {})
    assert native.available("win32", {})


def test_phones_never_have_native_mode() -> None:
    assert not native.available("ios", {})
    assert not native.available("android", {})
