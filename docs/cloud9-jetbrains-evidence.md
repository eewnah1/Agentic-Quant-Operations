# WebStorm workflow evidence — Clutch Control

This note records the JetBrains-tool validation used for the Cloud9 x JetBrains Event Mini Game submission. It is supporting evidence, not a requirement to run the game.

## IDE/project setup

- IDE: **WebStorm 2026.3.2**, build `WS-263.9005.87`
- Project: repository root opened as a WebStorm web module
- Committed project evidence: `.idea/Agentic-Quant-Operations.iml`, `.idea/modules.xml`, `.idea/vcs.xml`, `.idea/.gitignore`, and `.idea/runConfigurations/Cloud9_engine_tests.xml`
- Scope reviewed: `apps/cloud9/index.html`, `styles.css`, `app.js`, `game.js`, and `tests/engine.test.mjs`

## Formatter execution

Command pattern:

```bash
/path/to/WebStorm/bin/format.sh -allowDefaults -r apps/cloud9
```

Observed result:

```text
WebStorm 2026.3.2, build WS-263.9005.87 Formatter
Formatting apps/cloud9/index.html...OK
Formatting apps/cloud9/tests/engine.test.mjs...OK
Formatting apps/cloud9/app.js...OK
Formatting apps/cloud9/styles.css...OK
Formatting apps/cloud9/game.js...OK
5 file(s) scanned.
5 file(s) formatted.
```

The formatter pass was followed by successful JavaScript syntax checks and the deterministic engine test suite.

## Static inspection execution

Command pattern:

```bash
/path/to/WebStorm/bin/inspect.sh /path/to/Agentic-Quant-Operations \
  "Project Default" /tmp/cloud9-inspection \
  -d apps/cloud9 -e -format json -v1
```

Observed result:

```text
Starting up WebStorm 2026.3.2 (build WS-263.9005.87)…done.
Opening project….done.
Initializing project…Using default project profile
Scanning scope…
Analyzing code
Done.
```

Final inspection summary after cleanup:

- **0 JavaScript unresolved-reference, type, or unused-assignment findings**
- **15 CSS `unused selector` warnings** for selectors such as `good-flash`, `bad-flash`, `hot`, `struck`, `unit`, `good`, `scrappy`, and `bad`; these are intentionally applied dynamically from `app.js`, so WebStorm's static CSS usage analysis cannot prove usage from HTML alone
- **1 weak duplicated-code notice** inside the standard mulberry32 seeded-random implementation; the recurrence is inherent to that compact pseudorandom-number algorithm rather than copied application logic

No inspection finding indicated a runtime defect. Browser verification additionally showed no JavaScript page errors.

## Independent validation commands

```bash
node --check apps/cloud9/game.js
node --check apps/cloud9/app.js
node apps/cloud9/tests/engine.test.mjs
```

Observed result:

```text
cloud9 engine tests passed
```

The same syntax and engine checks run in GitHub Actions in the `cloud9-game` CI job.

## Browser interaction validation

The local browser pass covered:

1. initial render at desktop, tablet, and mobile widths without horizontal overflow,
2. start-round overlay and controls,
3. generated objective event and countdown,
4. enabled action cards,
5. correct and incorrect decision feedback,
6. metric, score, combo, pressure, and coach-feed updates,
7. conversion end screen and replay flow,
8. deterministic seeded helpers through the Node test suite.

The final browser check reported no page errors.
