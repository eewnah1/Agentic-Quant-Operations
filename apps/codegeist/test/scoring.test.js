import test from 'node:test';
import assert from 'node:assert/strict';
import { analyzeReleaseModel, mitigationPlan, explainVarModel } from '../src/scoring.js';

test('low-risk completed work scores better than blocked overdue work', () => {
  const calm = analyzeReleaseModel([
    { key: 'ENG-1', fields: { summary: 'done work', status: { name: 'Done', statusCategory: { key: 'done' } }, priority: { name: 'Medium' }, labels: [], created: new Date().toISOString(), updated: new Date().toISOString() } },
  ]);
  const risky = analyzeReleaseModel([
    { key: 'ENG-2', fields: { summary: 'blocked critical incident', status: { name: 'Open' }, priority: { name: 'Highest' }, labels: ['blocked'], created: new Date().toISOString(), updated: new Date(Date.now() - 12 * 864e5).toISOString(), duedate: new Date(Date.now() - 864e5).toISOString() } },
  ]);
  assert.ok(risky.score > calm.score);
  assert.ok(['HOLD RELEASE', 'SHIP WITH GUARDS'].includes(risky.verdict));
});

test('mitigation and explanation are generated', () => {
  const analysis = analyzeReleaseModel([]);
  assert.equal(typeof mitigationPlan(analysis).title, 'string');
  assert.ok(explainVarModel(analysis).formula.includes('VaR'));
});
