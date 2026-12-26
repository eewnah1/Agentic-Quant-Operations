# Cloud9 x JetBrains — Clutch Control

**Clutch Control** is an original browser mini-game built for the Cloud9 x JetBrains Event Mini Game category. It compresses the high-pressure macro decisions of a competitive esports match into a 90-second, booth-friendly round.

## Play

- Public demo: <https://eewnah1.github.io/Agentic-Quant-Operations/apps/cloud9/>
- Demo video: <https://youtu.be/xq3aEp46iMk>
- Devpost submission: <https://devpost.com/software/clutch-control>
- Local: open `apps/cloud9/index.html` in a browser, or serve the repository root and open `/apps/cloud9/`.
- Booth attract mode: add `?booth=1` to the URL. The game starts and cycles automatically for spectators.
- Controls: click/touch action cards or use keyboard `1`, `2`, `3`, `4`.

## Game design

Players act as the shot-caller for the blue squad. Every few seconds an objective window opens around one of three original locations: **Aegis charge**, **Relay node**, or **Forge platform**. The player chooses one response:

1. **Contest** the objective.
2. **Trade map** for cross-map value.
3. **Reset and scout** to recover information and morale.
4. **Press advantage** to convert a lead into core pressure.

There is no single fixed correct answer. The rules engine scores every action against the current gold lead, tempo, vision, morale, core pressure, objective type, and event context. Results are graded as clean, scrappy, or punished, with immediate coach-feed explanations. Clean reads build combo and score; poor reads collapse morale and make later decisions harder. Core pressure at 100% ends the round in a conversion win, otherwise the round ends when the 90-second clock expires.

## Why it fits a live event booth

- Immediate start with no login, installation, backend, or network dependency.
- Rounds are capped at 90 seconds, with earlier conversion wins for strong macro play.
- Readable from a distance with large metrics and objective cards.
- Touch-friendly action cards plus keyboard shortcuts.
- Generated visual and audio feedback with no third-party game assets.
- Local-only leaderboard suitable for repeat booth attempts.
- `?booth=1` attract mode demonstrates gameplay while staff reset the station.

## JetBrains workflow evidence

The game is part of the committed WebStorm project for this repository (`.idea/` is included). WebStorm 2026.3.2 was used for the final implementation workflow: project navigation, HTML/CSS/JavaScript review, formatter execution, static inspection, and validation of the module structure. The detailed workflow case study is in [`../AI_SHOWCASE.md`](../AI_SHOWCASE.md), and command evidence is summarized in [`cloud9-jetbrains-evidence.md`](cloud9-jetbrains-evidence.md).

## Validation

The decision engine is deterministic and testable without browser dependencies:

```bash
node --check apps/cloud9/game.js
node --check apps/cloud9/app.js
node apps/cloud9/tests/engine.test.mjs
```

GitHub Actions runs the same checks in the `cloud9-game` CI job. The game was also browser-tested at desktop viewport size for page errors, start flow, action resolution, feedback, and leaderboard rendering.

## Originality and asset policy

All mechanics, names, copy, styling, layout, animation, and sounds are original and generated in code. No Cloud9, Riot, or third-party copyrighted artwork, music, video, character, logo, or game asset is embedded. The game is inspired by general competitive-esports decision-making rather than any specific protected game content.

## Project structure

```text
apps/cloud9/
├── index.html          # semantic game shell
├── styles.css          # responsive booth-ready presentation
├── app.js              # rendering, input, animation, sound, leaderboard
├── game.js             # pure deterministic decision engine
└── tests/engine.test.mjs
```
