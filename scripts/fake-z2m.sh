#!/usr/bin/env bash
# Drive the fake Zigbee2MQTT devices of the local WatchFor test Home Assistant.
# Publishes through `podman exec watchfor-mosquitto mosquitto_pub` (see scripts/fake_z2m.py).
#   scripts/fake-z2m.sh help
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if ! podman container exists watchfor-mosquitto 2>/dev/null; then
  echo "watchfor-mosquitto is not running; start the environment with scripts/dev-up.sh" >&2
  exit 1
fi
exec python3 -I "${SCRIPT_DIR}/fake_z2m.py" "$@"
