# Real websocket payloads

What a real Home Assistant running this integration answered to every
`watchfor/*` command the card sends. Captured on 2026-12-19 from the e2e pod
(`e2e/run.sh`: Home Assistant 2026.12.2 in a container, the integration at
a7aff42, release 0.7.1), right after a full e2e run, so the payloads carry
what the run left: a watched sensor gone, an acknowledged incident, Zigbee2MQTT
devices with batteries. WatchFor there is the offline e2e mock, whose answers
are shaped by answers recorded from a WatchFor test organization
(`e2e/mock/recorded/`). Each file is `{request, result}`, `{request, error}`,
or for `subscribe_status` `{request, event}`. `manifest.json` records when and
how the files were made.

Three places use these files:

- `frontend/test/ws-contract.test.ts` checks each file against
  `frontend/contract/ws-contract.json` and against the card's TypeScript types.
  It runs tsc with `satisfies`.
- `tests/test_v071_ws_contract.py` (pytest) checks the same files against the
  same contract.
- `harness/mock.js` takes its ids, choices and always-sent fields from
  `status.json`, `status_after.json` and the editor answers, through
  `harness/real-shapes.js`: the custom watches' real ids (`watch_<option id>`),
  the fields a real payload always carries, and the real Ignore undo shape.
  `frontend/test/harness-mock.test.ts` checks every scenario against the contract.

`watches_get_preset.json` is `not_found` on purpose: a built-in check has no
editor.

## Capturing again

Use a throwaway Home Assistant, never one you live with: the capture renames
a watch and changes the battery threshold (and puts both back), and turns on
one built-in check. The e2e pod is one:

```sh
E2E_KEEP=1 e2e/run.sh            # a full run; the pod stays (credentials in e2e/.run/ha-test.env)
# The e2e setup turns every built-in check on, and watches/add needs one that is off: turn Backups off
# (stop the Home Assistant container, set "backups": false under the watchfor entry's options.presets in
# e2e/.run/ha-config/.storage/core.config_entries, start it again).
cd frontend
# 1. Capture: raw and unscrubbed, so keep it outside the repository.
(set -a; . ../e2e/.run/ha-test.env; set +a
 node harness/fixtures/capture.mjs --url http://127.0.0.1:18392 --out /private/raw)
# 2. Scrub into harness/fixtures/real/ (delete the old *.json there first). --server: the WatchFor origin the
#    capture saw (the e2e mock: http://127.0.0.1:18080), replaced by https://watchfor.io.
node harness/fixtures/scrub.mjs --in /private/raw --server http://127.0.0.1:18080 --integration-at <commit> \
  --watchfor "the e2e mock (e2e/mock: answers shaped by recorded WatchFor answers), offline"
# 3. Check (CI runs the same with --generic-only: it has no private names). Without e2e/mock/private-patterns.txt
#    (git-ignored: copy it into every new worktree) steps 2 and 3 stop with an error.
node harness/fixtures/scrub.mjs --check harness/fixtures/real ../e2e/mock/recorded
cd .. && e2e/run.sh down
```

For WatchFor's own data instead of the mock's, point a throwaway Home Assistant
at a WatchFor test organization and give `--server` its origin. Names that must
never be published but that this public repository must not spell out either
(your servers, your organization) go in `WATCHFOR_PRIVATE_PATTERNS` or the
git-ignored `e2e/mock/private-patterns.txt`, one regular expression per line;
`scrub.mjs` replaces and checks them too. Write down whatever you create in
WatchFor for the capture and delete it afterwards (removing the Home Assistant
entry first deletes its home). An API key allows 60 requests a minute;
`capture.mjs` waits and tries again once on `rate_limited`.

`capture.mjs` undoes what it changes. After a save the entry reloads, and while
it reloads every command answers `not_found`, so the capture polls
`watchfor/status` before each call that follows a change.

## What the scrub replaces

`scrub.mjs` replaces values consistently, so the same real value always becomes
the same fake value:

| Real                                             | Fake                                      |
| ------------------------------------------------ | ----------------------------------------- |
| the WatchFor server's origin                     | `https://watchfor.io`                     |
| ping URLs `/p/<token>`                           | `/p/ping-token-redacted`                  |
| API keys `wf_live_…`, `wf_test_…`, `wf_ha_…`     | `wf_live_redacted`                        |
| e-mail addresses (except `@resend.dev`)          | `someone@example.com`                     |
| UUIDs (organization, home, monitors, incidents)  | `00000000-0000-4000-8000-0000000000NN`    |
| config entry ids (ULIDs)                         | `01JFAKE…NN`                              |
| device, area and entity registry ids (32 hex)    | `feed…NN`                                 |
| the HA user's name                               | `QA owner`                                |

Watch option ids (12 hex) and incident numbers are kept. They identify nobody,
and the contract tests check their form. After replacing, `scrub.mjs` searches
every file again for anything that still looks like a token, key, e-mail
address, real id, IP address or private name. A single hit fails the run.
