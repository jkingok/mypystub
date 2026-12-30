"""fastlane/devices.rb: which device `fastlane ios local` installs on.

devicectl also lists Apple TVs, simulators and devices that are out of reach, in
no useful order. The values here are ones devicectl 699.4 reports, except the
physical iPads, which are modelled on the iPhone's entry.
"""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

PICKER = Path(__file__).parent.parent / "fastlane" / "devices.rb"
RUBY = shutil.which("ruby")

pytestmark = pytest.mark.skipif(RUBY is None, reason="needs ruby")


def device(
    udid: str,
    kind: str = "iPhone",
    tunnel: str = "connected",
    platform: str = "iOS",
    reality: str = "physical",
    pairing: str = "paired",
) -> dict[str, dict[str, str]]:
    """One entry of devicectl's result.devices, with the keys the picker reads."""
    return {
        "hardwareProperties": {
            "udid": udid,
            "deviceType": kind,
            "platform": platform,
            "reality": reality,
        },
        "connectionProperties": {"pairingState": pairing, "tunnelState": tunnel},
    }


def pick(*devices: dict[str, dict[str, str]]) -> str | None:
    """The udid Devices.pick chooses, or None."""
    assert RUBY
    script = (
        "require 'json'; require ARGV[0]; "
        "puts JSON.generate([Devices.pick(JSON.parse(STDIN.read))"
        "&.dig('hardwareProperties', 'udid')])"
    )
    result = subprocess.run(
        [RUBY, "-e", script, str(PICKER)],
        input=json.dumps(devices),
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(result.stdout)[0]


APPLE_TV = device("tv", "appleTV", "unavailable", "tvOS")


def test_skips_apple_tv_listed_first() -> None:
    simulator = device("sim", reality="simulated")
    assert pick(APPLE_TV, simulator, device("phone")) == "phone"


def test_skips_apple_tv_in_reach() -> None:
    assert pick(device("tv", "appleTV", "connected", "tvOS")) is None


def test_prefers_iphone_even_when_ipad_is_connected() -> None:
    assert pick(device("pad", "iPad"), device("phone", tunnel="disconnected")) == (
        "phone"
    )


def test_uses_ipad_when_iphone_is_unreachable() -> None:
    phone = device("phone", tunnel="unavailable")
    assert pick(phone, device("pad", "iPad", "disconnected")) == "pad"


def test_prefers_connected_then_listed_order() -> None:
    idle = device("idle", tunnel="disconnected")
    assert pick(idle, device("a"), device("b")) == "a"


def test_nothing_usable() -> None:
    assert pick() is None
    assert pick(APPLE_TV, device("new", pairing="unpaired")) is None
