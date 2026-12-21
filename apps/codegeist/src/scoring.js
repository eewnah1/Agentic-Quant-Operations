const DAY = 24 * 60 * 60 * 1000;

export function clamp(value, min = 0, max = 100) {
  return Math.max(min, Math.min(max, value));
}

export function round(value, digits = 1) {
  const scale = 10 ** digits;
  return Math.round((Number(value) + Number.EPSILON) * scale) / scale;
}

export function normalizeIssue(raw) {
  const fields = raw.fields || {};
  const statusName = fields.status?.name || fields.status?.statusCategory?.name || 'Unknown';
  const statusCategory = fields.status?.statusCategory?.key || '';
  const priority = fields.priority?.name || 'Medium';
  const labels = fields.labels || [];
  const text = `${raw.key || ''} ${fields.summary || ''} ${labels.join(' ')}`.toLowerCase();
  const created = fields.created ? new Date(fields.created).getTime() : Date.now();
  const updated = fields.updated ? new Date(fields.updated).getTime() : created;
  const due = fields.duedate ? new Date(fields.duedate).getTime() : null;
  const done = statusCategory === 'done' || /done|closed|resolved|released/i.test(statusName);
  return {
    key: raw.key || 'UNKNOWN',
    id: raw.id,
    summary: fields.summary || '',
    status: statusName,
    statusCategory,
    priority,
    labels,
    issueType: fields.issuetype?.name || 'Work item',
    assignee: fields.assignee?.displayName || fields.assignee?.accountId || null,
    reporter: fields.reporter?.displayName || fields.reporter?.accountId || null,
    created,
    updated,
    due,
    done,
    blocked: /blocked|blocker|critical|sev-?1|p0|incident/.test(text),
    incident: /incident|sev-?1|outage|postmortem/.test(text),
    rollback: /rollback|runbook|recovery|mitigation/.test(text),
  };
}

function priorityWeight(priority) {
  const p = String(priority || '').toLowerCase();
  if (/highest|critical|blocker|p0/.test(p)) return 8;
  if (/high|p1/.test(p)) return 4;
  if (/medium|normal|p2/.test(p)) return 1.5;
  if (/low|p3|p4/.test(p)) return 0.4;
  return 1;
}

function hhi(values) {
  const counts = new Map();
  values.filter(Boolean).forEach((v) => counts.set(v, (counts.get(v) || 0) + 1));
  const total = [...counts.values()].reduce((a, b) => a + b, 0);
  if (!total) return 0;
  return [...counts.values()].reduce((sum, count) => sum + (count / total) ** 2, 0);
}

export function analyzeReleaseModel(rawIssues = [], options = {}) {
  const now = options.now || Date.now();
  const issues = rawIssues.map(normalizeIssue);
  const open = issues.filter((i) => !i.done);
  const total = Math.max(issues.length, 1);
  const openCount = open.length;
  const weightedOpen = open.reduce((sum, i) => sum + priorityWeight(i.priority), 0);
  const blockers = open.filter((i) => i.blocked || /highest|critical|blocker/i.test(i.priority));
  const overdue = open.filter((i) => i.due && i.due < now);
  const unassigned = open.filter((i) => !i.assignee);
  const stale = open.filter((i) => now - i.updated > 10 * DAY);
  const recentScope = issues.filter((i) => now - i.created < 7 * DAY && !i.done);
  const incidents = open.filter((i) => i.incident);
  const rollbackCoverage = open.length ? open.filter((i) => i.rollback).length / open.length : 1;
  const ownership = hhi(open.map((i) => i.assignee || 'unassigned'));
  const typeConcentration = hhi(open.map((i) => i.issueType));
  const completion = issues.length ? (issues.length - openCount) / issues.length : 0;

  const executionDrag = clamp(
    (weightedOpen / Math.sqrt(total + 1)) * 8 +
      (overdue.length / total) * 35 +
      (stale.length / total) * 20 +
      (1 - completion) * 12
  );
  const severityRisk = clamp((blockers.length / Math.max(openCount, 1)) * 55 + incidents.length * 12 + blockers.length * 5);
  const ownershipRisk = clamp(ownership * 72 + (unassigned.length / Math.max(openCount, 1)) * 24 + typeConcentration * 8);
  const scopeRisk = clamp((recentScope.length / total) * 68 + Math.max(0, openCount - 12) * 1.8);
  const documentationRisk = clamp((1 - rollbackCoverage) * 42 + (blockers.length ? 18 : 0) + (incidents.length ? 18 : 0));
  const graphCoupling = clamp(options.graphCoupling ?? Math.min(35, openCount * 1.5));
  const dataSufficiency = clamp(35 + Math.min(issues.length, 80) * 0.65 + (options.confluenceEvidence ? 8 : 0) + (options.graphEvidence ? 12 : 0));

  const composite = clamp(
    executionDrag * 0.25 +
      severityRisk * 0.23 +
      ownershipRisk * 0.16 +
      scopeRisk * 0.14 +
      documentationRisk * 0.12 +
      graphCoupling * 0.1
  );
  const uncertainty = clamp(34 - dataSufficiency * 0.22 + composite * 0.1, 6, 30);
  const horizonDays = options.horizonDays || 14;
  const expectedSlipDays = round((composite / 100) * horizonDays * (0.35 + openCount / Math.max(total, 5)), 1);
  const releaseVar95Days = round(expectedSlipDays + 1.645 * (uncertainty / 20) * Math.sqrt(horizonDays), 1);
  const confidence = clamp(100 - composite - uncertainty * 0.45, 0, 100);
  const verdict = composite >= 68 ? 'HOLD RELEASE' : composite >= 42 ? 'SHIP WITH GUARDS' : 'SHIP CONFIDENTLY';

  const factors = [
    { key: 'executionDrag', label: 'Execution drag', value: round(executionDrag), weight: 0.25, evidence: `${openCount} open, ${overdue.length} overdue, ${stale.length} stale` },
    { key: 'severityRisk', label: 'Severity and incidents', value: round(severityRisk), weight: 0.23, evidence: `${blockers.length} blockers, ${incidents.length} incident-linked items` },
    { key: 'ownershipRisk', label: 'Ownership concentration', value: round(ownershipRisk), weight: 0.16, evidence: `${unassigned.length} unassigned, ownership HHI ${round(ownership, 2)}` },
    { key: 'scopeRisk', label: 'Scope shock', value: round(scopeRisk), weight: 0.14, evidence: `${recentScope.length} items created in the last 7 days` },
    { key: 'documentationRisk', label: 'Rollback documentation', value: round(documentationRisk), weight: 0.12, evidence: `${round(rollbackCoverage * 100)}% issue-level rollback/runbook coverage` },
    { key: 'graphCoupling', label: 'Graph coupling', value: round(graphCoupling), weight: 0.1, evidence: options.graphEvidence ? 'Teamwork Graph traversal included' : 'estimated from open-work density' },
  ].sort((a, b) => b.value * b.weight - a.value * a.weight);

  const riskiest = open
    .map((i) => ({ ...i, riskPoints: priorityWeight(i.priority) * 8 + (i.due && i.due < now ? 16 : 0) + (!i.assignee ? 8 : 0) + (now - i.updated > 10 * DAY ? 8 : 0) }))
    .sort((a, b) => b.riskPoints - a.riskPoints)
    .slice(0, 8)
    .map((i) => ({ key: i.key, summary: i.summary, status: i.status, priority: i.priority, assignee: i.assignee || 'Unassigned', riskPoints: round(i.riskPoints), blocked: i.blocked }));

  return {
    score: round(composite),
    confidence: round(confidence),
    dataSufficiency: round(dataSufficiency),
    verdict,
    expectedSlipDays,
    releaseVar95Days,
    uncertainty: round(uncertainty),
    horizonDays,
    counts: {
      total: issues.length,
      open: openCount,
      done: issues.length - openCount,
      blockers: blockers.length,
      overdue: overdue.length,
      stale: stale.length,
      unassigned: unassigned.length,
      incidents: incidents.length,
      recentScope: recentScope.length,
    },
    factors,
    riskiest,
    recommendations: recommendations({ composite, blockers, overdue, unassigned, stale, rollbackCoverage, ownership, incidents }),
  };
}

function recommendations({ composite, blockers, overdue, unassigned, stale, rollbackCoverage, ownership, incidents }) {
  const out = [];
  if (blockers.length) out.push(`Resolve or explicitly de-scope ${blockers.length} blocker/critical item${blockers.length === 1 ? '' : 's'} before release approval.`);
  if (overdue.length) out.push(`Re-baseline ${overdue.length} overdue item${overdue.length === 1 ? '' : 's'} and separate must-ship scope from optional scope.`);
  if (unassigned.length) out.push(`Assign a directly responsible owner to ${unassigned.length} unassigned open item${unassigned.length === 1 ? '' : 's'}.`);
  if (stale.length) out.push(`Refresh ${stale.length} stale work item${stale.length === 1 ? '' : 's'} so the release model reflects current state.`);
  if (rollbackCoverage < 0.25) out.push('Create or link rollback/runbook evidence for high-impact changes before increasing exposure.');
  if (ownership > 0.45) out.push('Reduce single-owner concentration by pairing or transferring review ownership on critical-path work.');
  if (incidents.length) out.push('Run an incident-readiness review and verify rollback, monitoring, and on-call coverage.');
  if (!out.length) out.push(composite < 42 ? 'Maintain current controls; sample-test rollback evidence and monitor scope intake.' : 'Tighten release guards and re-run the model after the next material scope or status change.');
  return out.slice(0, 6);
}

export function mitigationPlan(analysis, releaseName = 'the release') {
  const worst = analysis.factors.slice(0, 3);
  return {
    title: `Quantified mitigation plan for ${releaseName}`,
    posture: analysis.verdict,
    phases: [
      {
        name: 'T0 — Stop loss and ownership',
        items: [
          'Freeze discretionary scope intake until the composite score falls below the guard threshold.',
          `Attack the largest factor first: ${worst[0]?.label || 'execution drag'} (${worst[0]?.evidence || 'current evidence'}).`,
          'Name one accountable release owner and one rollback owner for every critical-path item.',
        ],
      },
      {
        name: 'T+24h — Evidence restoration',
        items: [
          'Refresh stale issues and reconcile status with actual implementation state.',
          'Link rollback/runbook evidence to high-impact changes and incident-adjacent work.',
          'Use the Teamwork Graph blast-radius output to review dependency owners before merge or release.',
        ],
      },
      {
        name: 'Before ship — Controlled exposure',
        items: [
          `Require a live re-score below ${analysis.score >= 68 ? 68 : 42} or explicit risk acceptance by the release owner.`,
          'Ship behind a flag or staged rollout when expected slip or Release VaR remains elevated.',
          'Keep rollback, monitoring, and incident communications ready until the confidence interval narrows.',
        ],
      },
    ],
    acceptanceChecks: analysis.recommendations,
  };
}

export function explainVarModel(analysis) {
  return {
    summary: `Release Value-at-Risk estimates the downside tail of schedule and operational exposure. The current composite score is ${analysis.score}/100 with expected slip of ${analysis.expectedSlipDays} days and 95% Release VaR of ${analysis.releaseVar95Days} days over ${analysis.horizonDays} days.`,
    formula: 'Composite = weighted factor score; Expected slip = composite × horizon × open-work intensity; Release VaR95 = expected slip + 1.645 × model uncertainty × sqrt(horizon).',
    interpretation: [
      'A high score is not a prediction of failure; it is a quantitative downside exposure estimate under current evidence.',
      'Confidence rises as Jira status, Confluence rollback evidence, ownership data, and Teamwork Graph coverage become more complete.',
      'The model is deterministic and auditable: every point can be traced to visible factor evidence.',
    ],
    caveats: [
      'It does not replace human release judgment.',
      'It is only as current as the underlying Jira, Confluence and Teamwork Graph data.',
      'External CI/CD, incident, or service telemetry can improve calibration in a production deployment.',
    ],
    analysis,
  };
}
