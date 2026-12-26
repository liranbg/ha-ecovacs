#!/bin/sh
# Test the integration inside the Home Assistant version it will run on.
# Usage: scripts/test_ha.sh [ha-version]
set -eu
cd "$(dirname "$0")/.."
V="${1:-2026.12.3}"
docker build -q -t "ha-ecovacs-test:$V" --build-arg HA_VERSION="$V" - < scripts/Dockerfile.test >/dev/null
docker run --rm --network none -v "$PWD:/repo:ro" --entrypoint sh "ha-ecovacs-test:$V" -ec '
  cd /usr/src/homeassistant
  rm -rf homeassistant/components/ecovacs
  cp -r /repo/custom_components/ecovacs homeassistant/components/ecovacs
  cp /repo/tests/ha/test_t90s.py tests/components/ecovacs/
  cp -r /repo/tests/ha/fixtures/298z64 tests/components/ecovacs/fixtures/devices/
  # Unit tests of the override, then ours plus the upstream Ecovacs suite.
  mkdir /tmp/unit && cp -r /repo/custom_components /repo/tests /tmp/unit/
  rm -rf /tmp/unit/tests/ha
  (cd /tmp/unit && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python3 -m pytest -q -p no:cacheprovider -c /dev/null --rootdir=. tests)
  python3 -m pytest -q -p no:cacheprovider tests/components/ecovacs
'
