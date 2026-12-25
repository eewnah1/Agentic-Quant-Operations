# AI-Powered JetBrains Workflow Showcase — Clutch Control

## Goal

Build a booth-ready esports decision game for the Cloud9 x JetBrains Event Mini Game category: fast to understand, visually polished, original in presentation, deterministic enough to test, and simple enough to run at an event without accounts or infrastructure.

## Tools used

- **WebStorm 2026.3.2** for project navigation, HTML/CSS/JavaScript review, formatting, static inspection, and final implementation checks.
- **AI-assisted pair programming** for design iteration, implementation scaffolding, edge-case review, and test generation.
- **GitHub Actions** for repeatable syntax and decision-engine validation.
- **Browser automation** for end-to-end rendering and interaction verification.

The committed `.idea/` directory shows that the monorepo is maintained as a JetBrains project. No JetBrains, Cloud9, Riot, or third-party proprietary game assets are embedded.

## Workflow story

### 1. Turn the category constraint into a game loop

The first design decision was scope. A booth game must communicate its objective in seconds, so the project avoids account setup, installation, backend services, and long matches. The concept became a compressed esports shot-calling challenge: the player sees a short objective window, reads squad state, and chooses one of four macro responses.

The most important design correction was to avoid trivia-like fixed answers. Instead, the implementation uses a deterministic rules engine where the best response changes with the live state:

- gold lead or deficit,
- tempo,
- vision,
- morale,
- core pressure,
- objective type,
- event-specific weighting.

This makes the game replayable and gives judges a clearer mechanical idea than a simple reaction-clicking game.

### 2. Separate the rules engine from presentation

The implementation is split into two JavaScript modules:

- `apps/cloud9/game.js` is the pure decision engine. It creates state, generates events, ranks all four possible actions, applies outcomes, decays volatile metrics, and calculates rank/score.
- `apps/cloud9/app.js` owns browser concerns: DOM rendering, input, animation, generated sound, local leaderboard, end screen, and booth attract mode.

That separation made AI-assisted iteration safer. Instead of asking for broad rewrites, changes could be reviewed as small transformations: scoring formulas in the engine, interaction behavior in the browser layer, or presentation in CSS.

### 3. Use tests as design feedback

A small Node test suite validates representative tactical states:

- an exposed Forge platform favors a cross-map trade at neutral state,
- strong tempo/vision favors contesting an objective,
- low information and low morale favor reset and scout,
- a large converted lead favors press advantage,
- clean and punished outcomes update combo, pressure, score, and morale correctly,
- metric decay and seeded randomness behave deterministically.

The tests are not just correctness checks; they encode the intended game design. If a scoring change makes the obviously correct tactical read impossible, CI fails before the game is deployed.

### 4. Validate the player-facing result in a browser

The game was opened in Chromium at a desktop booth-like viewport and exercised through the real user path:

1. initial page load,
2. start round,
3. objective generation,
4. enabled action cards,
5. action resolution,
6. feedback toast and coach-feed explanation,
7. metric updates,
8. absence of JavaScript page errors.

This matters because the category is an event game. A syntactically valid implementation is not enough; the first screen must read clearly and the first interaction must work immediately.

### 5. Use WebStorm for final engineering review

WebStorm was used as the final implementation environment rather than treating the IDE as a formality:

- opened the monorepo through the committed `.idea/` project,
- reviewed `index.html`, `styles.css`, `app.js`, `game.js`, and the test file as one project,
- ran the WebStorm formatter over `apps/cloud9`,
- ran WebStorm static inspection scoped to `apps/cloud9`,
- used project navigation to keep the browser layer and pure engine separated,
- committed a WebStorm run configuration for the deterministic Cloud9 engine tests,
- checked that CI performs the same syntax and engine validation locally and remotely.

Command evidence is summarized in [`docs/cloud9-jetbrains-evidence.md`](docs/cloud9-jetbrains-evidence.md).

## What the AI-assisted workflow improved

The highest-value use of AI was not generic code generation. It was rapid iteration across design, implementation, and validation while keeping the deliverable small:

- converting a simple random-event prototype into a state-dependent decision engine,
- replacing terminology and presentation that could feel derivative with original objective names and visual language,
- identifying missing booth requirements such as attract mode, touch controls, and local leaderboard behavior,
- separating deterministic logic from browser effects so scoring could be tested,
- producing concise edge-case tests,
- checking that the final result remains dependency-free and suitable for GitHub Pages.

## Human design and review decisions

The project direction, scope, originality constraints, and final acceptance decisions remained human-controlled. In particular, the implementation intentionally avoids:

- copying a commercial game's map, characters, artwork, logos, or objective names,
- requiring a server or account for a booth demo,
- hiding game behavior inside opaque AI-generated output,
- depending on a large framework for a small event game.

The result is a compact project where the AI-assisted workflow accelerated iteration, while WebStorm, deterministic tests, browser validation, and human review kept the implementation understandable and reproducible.

## Reproduction commands

```bash
# syntax checks
node --check apps/cloud9/game.js
node --check apps/cloud9/app.js

# deterministic decision-engine tests
node apps/cloud9/tests/engine.test.mjs

# WebStorm formatter used during final review
/path/to/WebStorm/bin/format.sh -allowDefaults -r apps/cloud9
```

The public playable result is deployed through GitHub Pages at:

<https://eewnah1.github.io/Agentic-Quant-Operations/apps/cloud9/>
