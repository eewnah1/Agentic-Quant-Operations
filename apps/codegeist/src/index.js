import Resolver from '@forge/resolver';
import api, { route } from '@forge/api';
import { analyzeReleaseModel, mitigationPlan, explainVarModel, round } from './scoring.js';

const ISSUE_FIELDS = [
  'summary',
  'status',
  'priority',
  'labels',
  'issuetype',
  'assignee',
  'reporter',
  'created',
  'updated',
  'duedate',
];

async function readJson(response, label) {
  const text = await response.text();
  let body = null;
  try {
    body = text ? JSON.parse(text) : null;
  } catch (_error) {
    body = { raw: text };
  }
  if (!response.ok) {
    const message = body?.errorMessages?.join('; ') || body?.message || response.statusText || 'request failed';
    throw new Error(`${label} failed (${response.status}): ${message}`);
  }
  return body;
}

async function searchIssues(projectKey, maxResults = 100) {
  const jql = projectKey
    ? `project = ${projectKey} ORDER BY updated DESC`
    : 'ORDER BY updated DESC';
  const response = await api.asUser().requestJira(route`/rest/api/3/search/jql`, {
    method: 'POST',
    headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
    body: JSON.stringify({
      jql,
      maxResults,
      fields: ISSUE_FIELDS,
      reconcileIssues: [],
    }),
  });
  const body = await readJson(response, 'Jira enhanced search');
  return body.issues || [];
}

async function getIssue(issueKey) {
  const response = await api.asUser().requestJira(route`/rest/api/3/issue/${issueKey}`, {
    headers: { Accept: 'application/json' },
  });
  return readJson(response, `Jira issue ${issueKey}`);
}

async function searchConfluenceEvidence(projectKey) {
  const cql = projectKey
    ? `text ~ "${projectKey}" AND (text ~ "release" OR text ~ "runbook" OR text ~ "rollback")`
    : 'text ~ "release runbook rollback"';
  try {
    const response = await api.asUser().requestConfluence(route`/wiki/rest/api/content/search?cql=${cql}&limit=20&expand=version`, {
      headers: { Accept: 'application/json' },
    });
    const body = await readJson(response, 'Confluence evidence search');
    return (body.results || []).map((page) => ({
      id: page.id,
      title: page.title,
      type: page.type,
      updated: page.version?.when,
      url: page._links?.webui,
    }));
  } catch (error) {
    return [{ error: error.message }];
  }
}

function issueAri(issue, cloudId) {
  if (!cloudId || !issue?.id) return null;
  return `ari:cloud:jira:${cloudId}:issue/${issue.id}`;
}

async function teamworkGraphQuery(query, variables) {
  const response = await api.asUser().requestTeamworkGraph(query, variables);
  return readJson(response, 'Teamwork Graph');
}

export async function traceIssueGraph(issueKey, cloudId) {
  const issue = await getIssue(issueKey);
  const ari = issueAri(issue, cloudId);
  if (!ari) {
    return {
      issueKey,
      issue: { key: issue.key, summary: issue.fields?.summary, id: issue.id },
      available: false,
      reason: 'Cloud ID unavailable in the Forge action context, so the exact Teamwork Graph ARI could not be constructed.',
      couplingScore: 25,
    };
  }
  const hierarchyQuery = `query ReleaseHierarchy($id: ID!) {
    jiraWorkItemHierarchy(id: $id, first: 30) {
      edges {
        node {
          ... on JiraWorkItem { id key summary status { name } issueType { name } }
        }
      }
      pageInfo { hasNextPage endCursor }
    }
  }`;
  const artifactQuery = `query ReleaseArtifacts($id: ID!) {
    jiraWorkItemDevelopmentArtifacts(id: $id, first: 30) {
      edges {
        node {
          __typename
          ... on ExternalPullRequest { id title status url }
          ... on ExternalDeployment { id displayName status url }
          ... on ExternalRepository { id name url }
        }
      }
      pageInfo { hasNextPage endCursor }
    }
  }`;
  const errors = [];
  let hierarchy = [];
  let artifacts = [];
  try {
    const result = await teamworkGraphQuery(hierarchyQuery, { id: ari });
    hierarchy = result.data?.jiraWorkItemHierarchy?.edges?.map((edge) => edge.node).filter(Boolean) || [];
    if (result.errors) errors.push(...result.errors.map((e) => e.message || String(e)));
  } catch (error) {
    errors.push(error.message);
  }
  try {
    const result = await teamworkGraphQuery(artifactQuery, { id: ari });
    artifacts = result.data?.jiraWorkItemDevelopmentArtifacts?.edges?.map((edge) => edge.node).filter(Boolean) || [];
    if (result.errors) errors.push(...result.errors.map((e) => e.message || String(e)));
  } catch (error) {
    errors.push(error.message);
  }
  const pullRequests = artifacts.filter((a) => a.__typename === 'ExternalPullRequest').length;
  const deployments = artifacts.filter((a) => a.__typename === 'ExternalDeployment').length;
  const couplingScore = Math.min(100, hierarchy.length * 7 + pullRequests * 10 + deployments * 14);
  return {
    issueKey,
    ari,
    available: !errors.length || hierarchy.length || artifacts.length,
    hierarchy,
    artifacts,
    counts: {
      linkedWorkItems: hierarchy.length,
      developmentArtifacts: artifacts.length,
      pullRequests,
      deployments,
    },
    couplingScore,
    blastRadius: couplingScore >= 60 ? 'high' : couplingScore >= 28 ? 'medium' : 'low',
    errors,
  };
}

async function buildAnalysis({ projectKey, releaseName, cloudId }) {
  const warnings = [];
  let issues = [];
  try {
    issues = await searchIssues(projectKey);
  } catch (error) {
    warnings.push(error.message);
  }
  const confluence = await searchConfluenceEvidence(projectKey);
  let graphEvidence = false;
  let graphCoupling = null;
  const graphSamples = [];
  const normalized = issues.map((issue) => ({ key: issue.key, id: issue.id, fields: issue.fields }));
  const candidates = normalized.slice(0, 3);
  for (const issue of candidates) {
    try {
      const trace = await traceIssueGraph(issue.key, cloudId);
      graphSamples.push(trace);
      if (trace.available) graphEvidence = true;
    } catch (_error) {
      // Graph evidence is additive; Jira evidence remains authoritative.
    }
  }
  if (graphSamples.length) {
    graphCoupling = Math.min(100, graphSamples.reduce((sum, sample) => sum + (sample.couplingScore || 0), 0) / graphSamples.length);
  }
  const analysis = analyzeReleaseModel(issues, {
    confluenceEvidence: confluence.some((page) => !page.error),
    graphEvidence,
    graphCoupling,
  });
  return {
    releaseName: releaseName || 'current release',
    projectKey: projectKey || null,
    analysis,
    confluenceEvidence: confluence,
    teamworkGraph: {
      included: graphEvidence,
      samples: graphSamples,
    },
    warnings,
    methodology: {
      model: 'deterministic quantitative release-risk factor model',
      formula: 'weighted factor composite + downside schedule value-at-risk',
      evidence: ['Jira enhanced search', 'Confluence runbook search', 'Teamwork Graph hierarchy/development artifacts'],
    },
  };
}

export async function analyzeReleaseRisk(payload = {}, runtimeContext = {}) {
  const cloudId = payload.cloudId || runtimeContext?.context?.cloudId || runtimeContext?.cloudId;
  return buildAnalysis({ projectKey: payload.projectKey, releaseName: payload.releaseName, cloudId });
}

export async function traceReleaseBlastRadius(payload = {}, runtimeContext = {}) {
  if (!payload.issueKey) {
    return { error: 'issueKey is required', example: 'ENG-123' };
  }
  const cloudId = payload.cloudId || runtimeContext?.context?.cloudId || runtimeContext?.cloudId;
  const trace = await traceIssueGraph(payload.issueKey, cloudId);
  return {
    ...trace,
    interpretation: `Blast radius is ${trace.blastRadius}; coupling score ${round(trace.couplingScore || 0)}/100. Review linked work and deployment artifacts before increasing release exposure.`,
  };
}

export async function draftMitigationPlan(payload = {}, runtimeContext = {}) {
  const base = await analyzeReleaseRisk(payload, runtimeContext);
  return {
    ...mitigationPlan(base.analysis, payload.releaseName || base.releaseName),
    analysis: base.analysis,
    evidence: {
      confluenceEvidence: base.confluenceEvidence,
      teamworkGraphIncluded: base.teamworkGraph.included,
      warnings: base.warnings,
    },
  };
}

export async function explainReleaseVar(payload = {}, runtimeContext = {}) {
  const base = await analyzeReleaseRisk(payload, runtimeContext);
  return explainVarModel(base.analysis);
}

const resolver = new Resolver();

resolver.define('getDashboard', async ({ payload, context }) => {
  const projectKey = payload?.projectKey || context?.extension?.project?.key || context?.extension?.projectKey || null;
  const cloudId = context?.cloudId || context?.installContext?.cloudId;
  return buildAnalysis({ projectKey, releaseName: payload?.releaseName, cloudId });
});

resolver.define('getIssueRisk', async ({ payload, context }) => {
  const issueKey = payload?.issueKey || context?.extension?.issue?.key || context?.extension?.issueKey;
  if (!issueKey) return { error: 'No Jira issue key is available in this context.' };
  const cloudId = context?.cloudId || context?.installContext?.cloudId;
  const [issue, trace] = await Promise.all([getIssue(issueKey), traceIssueGraph(issueKey, cloudId)]);
  const analysis = analyzeReleaseModel([issue], { graphCoupling: trace.couplingScore, graphEvidence: trace.available });
  return { issueKey, issue: { key: issue.key, summary: issue.fields?.summary, status: issue.fields?.status?.name, priority: issue.fields?.priority?.name }, analysis, trace };
});

export const uiResolver = resolver.getDefinitions();
