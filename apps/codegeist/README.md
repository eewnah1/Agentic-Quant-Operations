# QuantRelease — Codegeist 2026

**Build with context. Ship with confidence.**

QuantRelease is a quantitative release-risk copilot for software teams. It treats a software release like a risk-managed exposure: instead of a subjective “are we ready?” discussion, it produces an auditable downside score, expected schedule slip, Release Value-at-Risk (VaR), confidence interval, factor decomposition, blast-radius analysis, and mitigation plan.

## Why it is different

Most release-readiness tools count tickets or summarize status. QuantRelease applies quantitative risk concepts normally used in portfolio management to delivery operations:

- **Composite risk score (0–100)** — weighted exposure across execution drag, severity, ownership concentration, scope shock, rollback documentation, and graph coupling.
- **Expected slip** — downside schedule exposure over a configurable release horizon.
- **Release VaR 95** — tail estimate: how bad the slip/exposure could be under adverse but plausible conditions.
- **Confidence interval** — widens when Jira, Confluence, or Teamwork Graph evidence is sparse.
- **Factor attribution** — every point is traceable to visible engineering evidence.
- **Graph blast radius** — Teamwork Graph hierarchy and development-artifact traversals expose dependency and deployment coupling.

## Atlassian integration

| Surface | Implementation |
|---|---|
| Jira project page | QuantRelease command center with risk metrics, factor decomposition, highest-risk work, confidence, evidence lineage, and recommended controls |
| Jira issue panel | Per-issue release-risk posture and Teamwork Graph blast-radius summary |
| Rovo agent | `QuantRelease` agent with four grounded conversation starters and four actions |
| Atlassian MCP | The same four actions exposed as MCP tools through the `rovo:mcp` module |
| Teamwork Graph | Curated hierarchy and development-artifact traversals for linked work items, pull requests, deployments, and coupling |
| Jira REST | Enhanced JQL search and direct issue reads |
| Confluence REST | Release/runbook/rollback evidence search |

## Rovo actions and MCP tools

1. `analyze-release-risk` — computes score, expected slip, VaR, confidence, factor attribution, verdict, and recommendations.
2. `trace-release-blast-radius` — traverses Teamwork Graph evidence for an issue and classifies blast radius.
3. `draft-release-mitigation-plan` — converts the largest factor drivers into a staged mitigation plan.
4. `explain-release-var` — explains the quantitative model, assumptions, formula, interpretation, and caveats.

## Quantitative model

The model is deterministic and auditable:

```text
Composite = 25% execution drag
          + 23% severity/incident exposure
          + 16% ownership concentration
          + 14% scope shock
          + 12% rollback documentation risk
          + 10% graph coupling

Expected slip = composite × horizon × open-work intensity
Release VaR95 = expected slip + 1.645 × model uncertainty × sqrt(horizon)
```

The model deliberately avoids claiming predictive certainty. It is a downside exposure measurement system: its value is transparent factor attribution, explicit uncertainty, and better release-control decisions.

## Repository layout

```text
apps/codegeist/
├─ manifest.yml          Forge modules, actions, scopes and runtime
├─ src/index.js          Forge backend resolvers, Jira/Confluence/Teamwork Graph evidence access
├─ src/scoring.js        Pure deterministic quantitative risk model
├─ src/frontend.jsx      UI Kit command center and issue panel
└─ test/scoring.test.js  Node unit tests
```

## Local validation

```bash
cd apps/codegeist
npm install
npm test
npx esbuild src/frontend.jsx --bundle --outfile=/tmp/frontend-test.js --log-level=error
```

Manifest structure has been validated locally with the Forge manifest validator. Deployment requires an Atlassian developer account, a cloud development site, and `forge login`/`forge register` credentials.

## Current validation status

- Forge CLI lint: passed with one forward-compatible `app.rovo` metadata warning that becomes mandatory only after the hackathon deadline.
- Production deployment: successful as QuantRelease `2.1.0`.
- Distribution: public sharing enabled with active Jira and Confluence distribution products.
- Demo-site installation: successful in Jira and Confluence on `one-atlas-f3v8b.atlassian.net`.
- Demo evidence: seeded PLAT release risk issues and a `PLAT Release Rollback Runbook` Confluence page.
- Legal/support artifacts: [privacy policy](../../PRIVACY.md), [terms](../../TERMS.md), and public issue tracker are linked from the repository root.

## Judge evaluation workflow

1. Open the judge distribution link supplied in the Devpost additional-information form.
2. Sign in as an Atlassian cloud site administrator, choose the test cloud site, install the production app, and approve the read-only scopes.
3. In Jira, open a software project and select **QuantRelease** in project navigation.
4. Open a Jira issue and expand the **Release risk** panel.
5. In Rovo, choose or mention QuantRelease and ask one of the grounded release questions below.

No separate account, password, API key, external service configuration, or demo data import is required. The app reads the judge site's own Jira, Confluence, and Teamwork Graph evidence; sparse evidence lowers confidence rather than being hidden.

In Rovo, ask:

- “Is this release safe to ship?”
- “Quantify release value at risk for this project”
- “Which issues create the largest blast radius?”
- “Draft a mitigation plan for the riskiest release”

## Safety and permissions

- Least-privilege read-only product scopes are used for the analysis actions.
- No issue writes, destructive operations, hidden external egress, or credential handling are required.
- Teamwork Graph calls run as the current user.
- The UI explains when evidence coverage is incomplete rather than overstating certainty.

## Demo narrative

1. Open the QuantRelease Jira project page.
2. Show composite score, expected slip, Release VaR 95, confidence, and factor decomposition.
3. Drill into the highest-risk work table and recommended controls.
4. Open a risky Jira issue and show the issue panel plus blast-radius summary.
5. Ask the Rovo agent to quantify release risk and draft mitigation.
6. Show that the same capabilities are exposed as Atlassian MCP tools.
