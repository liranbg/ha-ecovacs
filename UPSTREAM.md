# Upstreaming

Status of each local change, checked on 2026-12-26 against Home Assistant Core
2026.12.3 and deebot-client 18.9.0 (both the latest releases that day). Pull
requests move; check them again before acting.

This commit is not one upstream pull request. Core takes one change per pull
request, and protocol and device code has to live in the library
([deebot-client](https://github.com/DeebotUniverse/client.py)) before Core can
use it. Core will not accept the runtime patches here (`t90s_patch.py`,
`auth_patch.py`, or rewriting the library's SVG output).

## Summary

| Change | Belongs in | Upstream today | What to do |
| --- | --- | --- | --- |
| Login v2 | client.py, then Core | Open PRs | Test theirs, then delete ours |
| T90S `298z64` profile | client.py | Open PR, approved | Wait, then delete ours |
| Room clean as `freeClean` | client.py | Several open PRs | Add our result to one |
| Per-room clean settings | client.py, then Core | Nothing found | Propose, after a robot test |
| Trace jumps | client.py | Nothing found | Report with a raw capture |
| Room names | client.py | Open PR | Wait, then delete ours |
| Robot heading | client.py | Open PR | Wait, then delete ours |

"Nothing found" means a GitHub search of issues and pull requests found no
match.

## Cloud login v2 (`auth_patch.py`, `config_flow.py`, `controller.py`)

- [client.py #2114](https://github.com/DeebotUniverse/client.py/pull/2114):
  open, waiting for maintainer review, with user reports that it works.
- [client.py #1920](https://github.com/DeebotUniverse/client.py/pull/1920):
  open draft for the same flow, with merge conflicts.
- [core #199055](https://github.com/home-assistant/core/pull/199055): open
  draft that carries a temporary patch until #2114 is released.
- Related: core [#194725](https://github.com/home-assistant/core/issues/194725),
  [#196980](https://github.com/home-assistant/core/issues/196980); client.py
  [#1705](https://github.com/DeebotUniverse/client.py/issues/1705),
  [#1777](https://github.com/DeebotUniverse/client.py/issues/1777),
  [#2053](https://github.com/DeebotUniverse/client.py/issues/2053).

Blocks submitting ours: it duplicates those PRs, uses private and name-mangled
library members, and has no tests of its own.

## T90S PRO OMNI profile (`t90s_profile.py`, `t90s_patch.py`)

- [client.py #2012](https://github.com/DeebotUniverse/client.py/pull/2012) by
  **billraff** is the source of `t90s_profile.py` (commit `fb21b7d`, still the
  head). Open; approved by maintainer edenhaus on 2026-12-11; not merged, and
  not in 18.9.0. It already includes `298z64` as a link to `p5dr5n`, and other
  owners report that it works on that class.
- [client.py #2060](https://github.com/DeebotUniverse/client.py/pull/2060): a
  separate open profile for `298z64`.
  [#2024](https://github.com/DeebotUniverse/client.py/pull/2024) was closed
  unmerged.

Do not submit this file as our own: it is billraff's work. Once a release has
the class, Core only needs the dependency bump, and both files here go away.

License: client.py is GPL-3.0, so `t90s_profile.py` is too. It cannot be copied
into Core or relicensed as Apache-2.0.

## Room clean as `freeClean` (`T90CleanArea`)

The robot rejects `spotArea`. It is sent `freeClean` with `1,<room>` pairs
joined by `;`, and the pass count goes through `setCleanCount`.

- [client.py #1982](https://github.com/DeebotUniverse/client.py/pull/1982):
  open. Same format; reads the leading number as the area type.
- [client.py #2111](https://github.com/DeebotUniverse/client.py/pull/2111) and
  [#1773](https://github.com/DeebotUniverse/client.py/pull/1773): open, add a
  `freeClean` command.
- [client.py #1841](https://github.com/DeebotUniverse/client.py/pull/1841):
  open, for the X12. It reads the first number as the pass count, which is not
  what this robot does.
- Core: [#197374](https://github.com/home-assistant/core/issues/197374) and
  [#165933](https://github.com/home-assistant/core/issues/165933) report the
  same rejection on other models.
  [#187118](https://github.com/home-assistant/core/pull/187118) (merged) passes
  the clean count for area cleaning.

Blocks: the maintainers have to pick one command design. Ours is a subclass
inside a profile that is not ours, and overrides the private `_get_args`.

## Per-room clean settings (`room_settings.py`)

Two steps:

1. client.py: parse `<count>-<speed>-<water>` from `getMapSet_V2`, publish it as
   an event, add the `setMapSet_V2` `cleanset` command and a capability for it.
2. Core: after that release, the `set_room_clean_settings` action and the
   `room_clean_settings` attribute (`vacuum.py`, `services.py`,
   `services.yaml`, `strings.json`).

No open PR or issue found. The only related item is the capture in the closed
[client.py #340](https://github.com/DeebotUniverse/client.py/pull/340); the read
format also appears in
[#1620](https://github.com/DeebotUniverse/client.py/issues/1620).

Blocks:

- The write payload comes from a T10 PLUS capture. This repository has no record
  of a write confirmed on a T90S.
- Core will not accept the device class check (`is_t90s`); it needs the library
  capability.
- A new action and a nested state attribute are likely to need design agreement
  with the code owners first.

## Cleaning trace (`trace_fix.py`)

Breaks the path where one step is longer than 40 raw units. Nothing found for
these jumps. [client.py #1995](https://github.com/DeebotUniverse/client.py/pull/1995)
is about `onMapTrace_V2` on another robot and does not cover it.
[#2087](https://github.com/DeebotUniverse/client.py/pull/2087) changes how the
trace is drawn and will break the regular expression here.

Blocks: the fix belongs in the library's trace handling, not in a rewrite of the
SVG. The cause is unknown and the threshold was chosen for one robot, so a raw
`getMapTrace` capture is needed (check it for private data before posting).

## Room names and heading (`room_labels.py`, `image.py`)

- Names: [client.py #2085](https://github.com/DeebotUniverse/client.py/pull/2085)
  by cyrinux, open, depends on #2084.
- Heading: [client.py #2086](https://github.com/DeebotUniverse/client.py/pull/2086)
  by cyrinux, open. It also handles map rotation, which ours does not.

Both were split from the closed
[#2030](https://github.com/DeebotUniverse/client.py/pull/2030). Nothing to
submit: Core gets them with a dependency bump.

## Stays in this repository

`manifest.json` `version`, `hacs.json`, `translations/en.json` (Core generates
it), `README.md`, `NOTICE`, this file, `scripts/`, and `tests/`. A Core pull
request would add its own tests to `tests/components/ecovacs`; `tests/ha` can be
the starting point.
