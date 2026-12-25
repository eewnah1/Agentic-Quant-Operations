import assert from "node:assert/strict";
import {
    EVENTS,
    applyOutcome,
    createInitialState,
    evaluateAction,
    finalScore,
    mulberry32,
    rankedActions,
    rankForScore,
    tickState,
} from "../game.js";

const byId = Object.fromEntries(EVENTS.map((event) => [event.id, event]));

function stateWith(patch) {
    return {...createInitialState(42), ...patch};
}

{
    const state = createInitialState(42);
    const best = rankedActions(state, byId["forge-isolation"])[0].action;
    assert.equal(best, "trade");
}

{
    const state = stateWith({tempo: 76, vision: 72, morale: 68, gold: 500});
    const best = rankedActions(state, byId["aegis-scout"])[0].action;
    assert.equal(best, "contest");
}

{
    const state = stateWith({tempo: 61, vision: 28, morale: 30, gold: -200});
    const best = rankedActions(state, byId["relay-window"])[0].action;
    assert.equal(best, "reset");
}

{
    const state = stateWith({tempo: 72, vision: 58, morale: 70, gold: 1800, pressure: 72});
    const best = rankedActions(state, byId["final-conversion"])[0].action;
    assert.equal(best, "press");
}

{
    const state = stateWith({tempo: 72, vision: 58, morale: 70, gold: 1800, pressure: 72});
    const event = byId["final-conversion"];
    const evaluation = evaluateAction(state, event, "press");
    assert.equal(evaluation.tier, "good");
    const next = applyOutcome(state, event, "press");
    assert.equal(next.combo, 1);
    assert.equal(next.good, 1);
    assert.ok(next.score > state.score);
    assert.ok(next.pressure > state.pressure);
}

{
    const state = createInitialState(7);
    const event = byId["forge-isolation"];
    const next = applyOutcome(state, event, "contest");
    assert.equal(next.bad, 1);
    assert.equal(next.combo, 0);
    assert.ok(next.morale < state.morale);
}

{
    const state = tickState(createInitialState(1), 1);
    assert.equal(state.timeLeft, 89);
    assert.ok(state.tempo < 52);
    assert.ok(state.vision < 52);
}

{
    const random = mulberry32(99);
    const a = random();
    const b = mulberry32(99)();
    assert.equal(a, b);
    assert.ok(a >= 0 && a < 1);
}

{
    const score = finalScore({score: 1000, pressure: 80, gold: 1000, bestCombo: 4});
    assert.ok(score > 1300);
    assert.equal(rankForScore(1800).rank, "S");
    assert.equal(rankForScore(100).rank, "D");
}

console.log("cloud9 engine tests passed");
