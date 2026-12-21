import React, { useEffect, useMemo, useState } from 'react';
import ForgeReconciler, {
  Badge,
  Box,
  Button,
  DonutChart,
  DynamicTable,
  Heading,
  Inline,
  LineChart,
  Lozenge,
  ProgressBar,
  SectionMessage,
  Spinner,
  Stack,
  Strong,
  Text,
  xcss,
  useProductContext,
} from '@forge/react';
import { invoke } from '@forge/bridge';

const card = xcss({ backgroundColor: 'elevation.surface', borderColor: 'color.border', borderWidth: 'border.width', borderStyle: 'solid', borderRadius: 'radius.medium', padding: 'space.200' });

function verdictAppearance(verdict) {
  if (verdict === 'HOLD RELEASE') return 'removed';
  if (verdict === 'SHIP WITH GUARDS') return 'inprogress';
  return 'success';
}

function Metric({ label, value, detail }) {
  return (
    <Box xcss={card}>
      <Stack space="space.050">
        <Text size="small" color="color.text.subtle">{label}</Text>
        <Heading size="medium">{value}</Heading>
        {detail ? <Text size="small" color="color.text.subtle">{detail}</Text> : null}
      </Stack>
    </Box>
  );
}

function RiskDashboard({ data }) {
  const analysis = data.analysis;
  const factorRows = analysis.factors.map((factor) => ({
    key: factor.key,
    cells: [
      { content: factor.label },
      { content: `${factor.value}/100` },
      { content: `${Math.round(factor.weight * 100)}%` },
      { content: factor.evidence },
    ],
  }));
  const riskRows = analysis.riskiest.map((issue) => ({
    key: issue.key,
    cells: [
      { content: issue.key },
      { content: issue.summary },
      { content: issue.status },
      { content: issue.priority },
      { content: issue.assignee },
      { content: String(issue.riskPoints) },
    ],
  }));
  const factorChart = analysis.factors.map((factor, index) => ({ factor: factor.label, score: factor.value, order: index + 1 }));
  const composition = [
    { label: 'Execution', value: analysis.factors.find((f) => f.key === 'executionDrag')?.value || 0 },
    { label: 'Severity', value: analysis.factors.find((f) => f.key === 'severityRisk')?.value || 0 },
    { label: 'Ownership', value: analysis.factors.find((f) => f.key === 'ownershipRisk')?.value || 0 },
    { label: 'Scope', value: analysis.factors.find((f) => f.key === 'scopeRisk')?.value || 0 },
    { label: 'Docs', value: analysis.factors.find((f) => f.key === 'documentationRisk')?.value || 0 },
  ];
  return (
    <Stack space="space.300">
      <Inline spread="space-between" alignBlock="center">
        <Stack space="space.050">
          <Heading size="large">QuantRelease command center</Heading>
          <Text color="color.text.subtle">Quantitative release-risk evidence for {data.releaseName}{data.projectKey ? ` in ${data.projectKey}` : ''}</Text>
        </Stack>
        <Lozenge appearance={verdictAppearance(analysis.verdict)}>{analysis.verdict}</Lozenge>
      </Inline>

      {data.warnings?.length ? <SectionMessage appearance="warning" title="Some live evidence was unavailable">{data.warnings.map((w) => <Text key={w}>{w}</Text>)}</SectionMessage> : null}

      <Inline space="space.200" shouldWrap>
        <Metric label="Composite risk" value={`${analysis.score}/100`} detail={`${analysis.confidence}% confidence`} />
        <Metric label="Expected slip" value={`${analysis.expectedSlipDays}d`} detail={`${analysis.horizonDays}-day horizon`} />
        <Metric label="Release VaR 95" value={`${analysis.releaseVar95Days}d`} detail={`±${analysis.uncertainty} uncertainty`} />
        <Metric label="Open work" value={analysis.counts.open} detail={`${analysis.counts.blockers} blockers · ${analysis.counts.overdue} overdue`} />
      </Inline>

      <Box xcss={card}>
        <Stack space="space.150">
          <Inline spread="space-between"><Strong>Model confidence</Strong><Badge>{analysis.dataSufficiency}</Badge></Inline>
          <ProgressBar value={analysis.dataSufficiency / 100} />
          <Text size="small" color="color.text.subtle">Confidence rises as Jira, Confluence and Teamwork Graph evidence coverage improves.</Text>
        </Stack>
      </Box>

      <Inline space="space.200" shouldWrap>
        <Box xcss={card}>
          <LineChart title="Risk factor decomposition" subtitle="Deterministic quantitative factor scores" data={factorChart} xAccessor="factor" yAccessor="score" height={280} />
        </Box>
        <Box xcss={card}>
          <DonutChart title="Exposure composition" subtitle="Factor values before weighting" data={composition} colorAccessor="label" labelAccessor="label" valueAccessor="value" height={280} />
        </Box>
      </Inline>

      <Box xcss={card}>
        <Stack space="space.150">
          <Heading size="small">Factor evidence</Heading>
          <DynamicTable
            head={{ cells: [{ content: 'Factor' }, { content: 'Score' }, { content: 'Weight' }, { content: 'Evidence' }] }}
            rows={factorRows}
          />
        </Stack>
      </Box>

      <Box xcss={card}>
        <Stack space="space.150">
          <Heading size="small">Highest-risk open work</Heading>
          {riskRows.length ? (
            <DynamicTable
              head={{ cells: [{ content: 'Key' }, { content: 'Summary' }, { content: 'Status' }, { content: 'Priority' }, { content: 'Owner' }, { content: 'Risk pts' }] }}
              rows={riskRows}
            />
          ) : <Text>No open risky work was found in the current evidence set.</Text>}
        </Stack>
      </Box>

      <Box xcss={card}>
        <Stack space="space.100">
          <Heading size="small">Recommended controls</Heading>
          {analysis.recommendations.map((item) => <Text key={item}>• {item}</Text>)}
        </Stack>
      </Box>

      <SectionMessage appearance="information" title="Evidence lineage">
        <Text>Model: {data.methodology.model}. Evidence: {data.methodology.evidence.join(', ')}. Teamwork Graph traversal: {data.teamworkGraph?.included ? 'included' : 'unavailable or limited'}.</Text>
      </SectionMessage>
    </Stack>
  );
}

function IssuePanel({ data }) {
  if (data.error) return <SectionMessage appearance="warning" title="Issue context unavailable">{data.error}</SectionMessage>;
  const analysis = data.analysis;
  return (
    <Stack space="space.150">
      <Inline spread="space-between" alignBlock="center">
        <Heading size="small">Release risk</Heading>
        <Lozenge appearance={verdictAppearance(analysis.verdict)}>{analysis.verdict}</Lozenge>
      </Inline>
      <Text><Strong>{analysis.score}/100</Strong> composite · expected slip {analysis.expectedSlipDays}d · VaR95 {analysis.releaseVar95Days}d</Text>
      <ProgressBar value={analysis.score / 100} />
      <Text size="small" color="color.text.subtle">Teamwork Graph blast radius: {data.trace?.blastRadius || 'unavailable'} ({Math.round(data.trace?.couplingScore || 0)}/100 coupling)</Text>
      {analysis.recommendations.slice(0, 3).map((item) => <Text key={item}>• {item}</Text>)}
    </Stack>
  );
}

function App() {
  const context = useProductContext();
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const isIssuePanel = context?.moduleKey?.includes('issue-panel') || context?.moduleKey?.includes('issuePanel');
  const projectKey = context?.extension?.project?.key || context?.extension?.projectKey;
  const issueKey = context?.extension?.issue?.key || context?.extension?.issueKey;

  const load = async () => {
    setError(null);
    try {
      const result = isIssuePanel
        ? await invoke('getIssueRisk', { issueKey })
        : await invoke('getDashboard', { projectKey });
      setData(result);
    } catch (err) {
      setError(err.message || String(err));
    }
  };

  useEffect(() => {
    load();
  }, [projectKey, issueKey, isIssuePanel]);

  if (error) {
    return <SectionMessage appearance="error" title="QuantRelease could not load">{error}</SectionMessage>;
  }
  if (!data) {
    return <Inline alignInline="center"><Spinner size="large" /></Inline>;
  }
  return (
    <Stack space="space.200">
      {isIssuePanel ? <IssuePanel data={data} /> : <RiskDashboard data={data} />}
      {!isIssuePanel ? <Button appearance="secondary" onClick={load}>Refresh live evidence</Button> : null}
    </Stack>
  );
}

ForgeReconciler.render(<App />);
