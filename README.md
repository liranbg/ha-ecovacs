# Ecovacs integration from Home Assistant, with local changes

This is not a new integration, and it is not a fork of all of Home Assistant.

The first commit is an unmodified copy of the built-in Ecovacs integration from [home-assistant/core](https://github.com/home-assistant/core) tag **2026.12.3**, commit [`88cf139e2cae5a6b00e7c4ee747b0cf28178b572`](https://github.com/home-assistant/core/tree/88cf139e2cae5a6b00e7c4ee747b0cf28178b572/homeassistant/components/ecovacs), path `homeassistant/components/ecovacs`. The files are at `custom_components/ecovacs` only so Home Assistant loads them instead of the built-in copy. Copyright in that code stays with the Home Assistant authors. The license is Apache-2.0 (`LICENSE.md`). `t90s_profile.py` is the exception: it comes from deebot-client, which is GPL-3.0. See `NOTICE`.

GitHub cannot fork one directory of Core. This repository is that directory, imported, with the local changes committed on top. `UPSTREAM.md` says where each change belongs upstream.

## Local changes

Everything not listed here matches Core 2026.12.3.

- **Cloud login.** `auth_patch.py`, called from `config_flow.py` and `controller.py`, uses Ecovacs login v2 (`login2`, then email risk check, then `loginByRiskVerify`). The password is sent as the real password, not an MD5. `legacy=True` is used only when a self-hosted REST URL is set.
- **T90S PRO OMNI.** Device class `298z64` is missing from deebot-client 18.9.0. `t90s_patch.py` registers `t90s_profile.py`, taken from [DeebotUniverse/client.py pull 2012](https://github.com/DeebotUniverse/client.py/pull/2012) by billraff (`p5dr5n`, commit `fb21b7d62adaad353027a7b0e2f6120836caee0d`). That profile uses `CleanV2`, `CleanAreaV2`, and map info v2. It is not Home Assistant code. Room cleaning is sent as `freeClean` as `1,<room>` pairs, because this firmware rejects `spotArea`. The leading `1` marks a room. Passes stay on `setCleanCount`.
- **Per-room clean settings.** `room_settings.py` reads `<count>-<speed>-<water>` from `getMapSet_V2` and writes it with `setMapSet_V2` (`cleanset`, `act: mod`). The vacuum attribute `room_clean_settings` shows the current values. The service `ecovacs.set_room_clean_settings` changes one room. Water here is the map level (`low`/`medium`/`high`/`ultrahigh`), not the 0-50 custom water amount.
- **Cleaning path.** `trace_fix.py` turns trace steps longer than 40 raw units into breaks. The robot sends the old point list, and a few inserted points were drawn as lines across the map.
- **Room names and heading.** `room_labels.py` writes each room name on its shape and draws a facing arrow on the robot dot. The library drops the heading angle. Map Y is flipped, so the arrow uses the opposite rotation.
- **Packaging.** `manifest.json` gets a `version` (`2026.12.3.4`), `translations/en.json` is added, and `hacs.json` allows installing with HACS. The code owners are still `@mib1185`, `@edenhaus`, and `@Augar`.

The vacuum's area mapping, dashboards and scripts are set up in Home Assistant and are not part of this repository.

## Install

Copy `custom_components/ecovacs` to `/config/custom_components/ecovacs` and restart Home Assistant Core. Remove that directory when Core ships login v2 and this device class.

## Updating

When Core's Ecovacs component changes:

1. Copy the new `homeassistant/components/ecovacs` tree over `custom_components/ecovacs`.
2. Reapply the local pieces: `auth_patch.py` plus the login call sites, `t90s_patch.py` with its call in `__init__.py`, `t90s_profile.py`, `room_settings.py` plus its service and vacuum attribute, `trace_fix.py`, and `room_labels.py` with its `image.py` calls.
3. Bump `manifest.json` `version` to the Core version plus a local suffix.
4. Do not take the map renderer from an unreleased deebot-client wheel unless that wheel is what Core requires.

## Testing before a deploy

```
scripts/test_ha.sh [ha-version]
```

Runs in the official Home Assistant image (default `2026.12.3`, keep it equal to the running version) with no network: the override unit tests, Home Assistant's own Ecovacs suite against this override, and `tests/ha/test_t90s.py`, which sets up the `298z64` device and checks the exact room-clean payload. Only the Ecovacs cloud is mocked, so it cannot show how the robot reacts to a command.

`translations/en.json` is generated from `strings.json` with `python3 -m script.translations develop --integration ecovacs`; regenerate it when the strings change.
