# Chooses the device the `local` lane installs on. Kept apart from the Fastfile so
# it can be run without fastlane (tests/test_fastlane_device_choice.py).
module Devices
  # The best physical iPhone or iPad in `devices`, the result.devices list from
  # `xcrun devicectl list devices --json-output`, or nil when none can be reached.
  # An iPhone comes before an iPad, then a connected device before an idle one.
  #
  # An idle device that is in reach has the tunnelState "disconnected", and
  # devicectl connects to it when asked, so only "unavailable" rules one out.
  def self.pick(devices)
    usable = devices.select do |d|
      d.dig("hardwareProperties", "platform") == "iOS" &&
        d.dig("hardwareProperties", "reality") == "physical" &&
        d.dig("connectionProperties", "pairingState") == "paired" &&
        d.dig("connectionProperties", "tunnelState") != "unavailable"
    end
    usable.each_with_index.min_by do |d, index|
      [
        d.dig("hardwareProperties", "deviceType") == "iPhone" ? 0 : 1,
        d.dig("connectionProperties", "tunnelState") == "connected" ? 0 : 1,
        index
      ]
    end&.first
  end
end
