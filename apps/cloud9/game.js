export const ACTIONS = {
    contest: {
        label: "Contest",
        key: "1",
        summary: "fight the objective",
        detail: "best with tempo, vision and morale",
    },
    trade: {
        label: "Trade map",
        key: "2",
        summary: "take cross-map value",
        detail: "best when the fight is unfavorable",
    },
    reset: {
        label: "Reset & scout",
        key: "3",
        summary: "restore vision and morale",
        detail: "best before a low-information fight",
    },
    press: {
        label: "Press advantage",
        key: "4",
        summary: "convert a lead into core pressure",
        detail: "best with gold, tempo and position",
    },
};

export const OBJECTIVES = {
    aegis: {short: "AEG", label: "Aegis charge", x: 49, y: 47, color: "#ffd166"},
    relay: {short: "REL", label: "Relay node", x: 66, y: 27, color: "#a78bfa"},
    forge: {short: "FRG", label: "Forge platform", x: 32, y: 67, color: "#5cf2a4"},
};

export const EVENTS = [
    {
        id: "aegis-scout",
        objective: "aegis",
        title: "Aegis charge is spinning up",
        context: "Red scouts are missing and both squads are rotating early.",
        weights: {contest: 2.2, trade: 0.1, reset: 1.2, press: 0.1},
        difficulty: 1,
    },
    {
        id: "relay-window",
        objective: "relay",
        title: "Relay node reveals a rotation",
        context: "A brief information window is open, but the signal is decaying.",
        weights: {contest: 0.7, trade: 0.5, reset: 2.0, press: 0.4},
        difficulty: 1,
    },
    {
        id: "forge-isolation",
        objective: "forge",
        title: "Forge platform is exposed",
        context: "The far side structure can be taken while red protects center.",
        weights: {contest: 0.1, trade: 2.2, reset: 0.3, press: 0.9},
        difficulty: 1,
    },
    {
        id: "aegis-rush",
        objective: "aegis",
        title: "Red starts the Aegis charge",
        context: "Committing blind is dangerous, but conceding it costs momentum.",
        weights: {contest: 1.4, trade: 0.9, reset: 1.5, press: 0.1},
        difficulty: 2,
    },
    {
        id: "numbers-window",
        objective: "relay",
        title: "Red controller is caught out",
        context: "A numbers advantage exists for only a few seconds.",
        weights: {contest: 2.1, trade: 0.1, reset: 0.1, press: 1.1},
        difficulty: 2,
    },
    {
        id: "core-crack",
        objective: "forge",
        title: "The forward platform cracks",
        context: "Your wave is stacked and the defending squad is split.",
        weights: {contest: 0.4, trade: 0.7, reset: 0.1, press: 2.2},
        difficulty: 2,
    },
    {
        id: "late-coinflip",
        objective: "aegis",
        title: "Chaotic center standoff",
        context: "Both squads posture around the biggest remaining swing fight.",
        weights: {contest: 1.7, trade: 0.9, reset: 0.8, press: 0.8},
        difficulty: 3,
    },
    {
        id: "final-conversion",
        objective: "forge",
        title: "Final conversion window",
        context: "The core lane is open if your squad has enough control to end.",
        weights: {contest: 0.4, trade: 0.3, reset: 0.2, press: 2.5},
        difficulty: 3,
    },
];

export function clamp(value, min = 0, max = 100) {
    return Math.max(min, Math.min(max, value));
}

export function mulberry32(seed) {
    let a = seed >>> 0;
    return function random() {
        a += 0x6d2b79f5;
        let t = a;
        t = Math.imul(t ^ (t >>> 15), t | 1);
        t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
        return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
}

export function createInitialState(seed = 2026) {
    return {
        seed,
        ticks: 0,
        timeLeft: 90,
        phase: "ready",
        gold: 0,
        tempo: 52,
        vision: 52,
        morale: 56,
        pressure: 0,
        score: 0,
        combo: 0,
        bestCombo: 0,
        resolved: 0,
        good: 0,
        scrappy: 0,
        bad: 0,
        event: null,
        lastOutcome: null,
    };
}

export function eventForRound(round, random) {
    const early = EVENTS.filter((event) => event.difficulty === 1);
    const mid = EVENTS.filter((event) => event.difficulty <= 2);
    const pool = round < 3 ? early : round < 7 ? mid : EVENTS;
    const base = pool[Math.floor(random() * pool.length)];
    const difficulty = base.difficulty + Math.min(2, Math.floor(round / 5)) * 0.35;
    return {...base, round, difficulty, duration: Math.max(4.6, 6.8 - difficulty * 0.35)};
}

export function actionScores(state, event) {
    const goldEdge = state.gold / 180;
    return {
        contest:
            event.weights.contest * 24 +
            (state.tempo - 50) * 0.52 +
            (state.vision - 50) * 0.62 +
            (state.morale - 50) * 0.25 +
            goldEdge * 8,
        trade:
            event.weights.trade * 24 +
            (50 - state.tempo) * 0.28 +
            (58 - state.vision) * 0.22 +
            (state.gold < 0 ? 11 : 0) +
            (state.pressure < 55 ? 4 : -3),
        reset:
            event.weights.reset * 24 +
            (56 - state.morale) * 0.56 +
            (58 - state.vision) * 0.48 -
            Math.max(0, state.tempo - 62) * 0.18,
        press:
            event.weights.press * 24 +
            goldEdge * 14 +
            (state.tempo - 50) * 0.42 +
            (state.pressure - 42) * 0.38 +
            (state.morale - 50) * 0.2 -
            (state.vision < 35 ? 12 : 0),
    };
}

export function rankedActions(state, event) {
    return Object.entries(actionScores(state, event))
        .map(([action, score]) => ({action, score}))
        .sort((a, b) => b.score - a.score);
}

export function evaluateAction(state, event, action) {
    if (!event) return {tier: "bad", chosenScore: -100, best: null, margin: 0};
    if (action === "timeout") {
        const best = rankedActions(state, event)[0];
        return {tier: "bad", chosenScore: -999, best, margin: -999, timedOut: true};
    }
    const ranked = rankedActions(state, event);
    const best = ranked[0];
    const chosenScore = actionScores(state, event)[action];
    const margin = chosenScore - best.score;
    const tier = margin >= -7 ? "good" : margin >= -22 ? "scrappy" : "bad";
    return {tier, chosenScore, best, margin, ranked};
}

function factorText(state, event, action) {
    const parts = [];
    if ((event.weights[action] || 0) >= 1.5) parts.push("strong objective fit");
    if (action === "contest") {
        if (state.vision >= 58) parts.push("vision edge");
        if (state.tempo >= 62) parts.push("tempo edge");
        if (state.morale < 34) parts.push("fragile morale");
    }
    if (action === "trade") {
        if (state.gold < 0) parts.push("deficit recovery");
        if (state.pressure < 55) parts.push("cross-map space");
    }
    if (action === "reset") {
        if (state.vision < 45) parts.push("information rebuild");
        if (state.morale < 45) parts.push("morale recovery");
    }
    if (action === "press") {
        if (state.gold > 900) parts.push("gold conversion");
        if (state.pressure > 55) parts.push("core opening");
        if (state.vision < 35) parts.push("low-information risk");
    }
    return parts.slice(0, 3).join(" · ") || "marginal read";
}

export function applyOutcome(state, event, action) {
    const result = evaluateAction(state, event, action);
    const next = {...state};
    const difficulty = event?.difficulty || 1;
    let note;

    if (result.tier === "good") {
        next.combo += 1;
        next.good += 1;
        const deltaScore = 115 + next.combo * 24 + Math.round(difficulty * 18);
        next.score += deltaScore;
        next.gold += 420 + next.combo * 65 + difficulty * 35;
        next.pressure = clamp(next.pressure + 7 + next.combo * 0.9 + difficulty * 0.55, 0, 100);
        next.tempo = clamp(next.tempo + 8);
        next.morale = clamp(next.morale + 5);
        next.vision = clamp(next.vision - 4);
        note = `Clean read +${deltaScore}`;
    } else if (result.tier === "scrappy") {
        next.combo = 0;
        next.scrappy += 1;
        const deltaScore = 45 + Math.round(difficulty * 10);
        next.score += deltaScore;
        next.gold += 120;
        next.pressure = clamp(next.pressure + 3);
        next.tempo = clamp(next.tempo - 3);
        next.morale = clamp(next.morale - 4);
        next.vision = clamp(next.vision - 3);
        note = `Scrappy conversion +${deltaScore}`;
    } else {
        next.combo = 0;
        next.bad += 1;
        next.score = Math.max(0, next.score - 55);
        next.gold -= action === "timeout" ? 240 : 330;
        next.pressure = clamp(next.pressure - 8);
        next.tempo = clamp(next.tempo - 11);
        next.morale = clamp(next.morale - 13);
        next.vision = clamp(next.vision - 6);
        note = action === "timeout" ? "Hesitation concede" : "Wrong read punished";
    }

    if (action === "reset") {
        next.vision = clamp(next.vision + (result.tier === "bad" ? 8 : 15));
        next.morale = clamp(next.morale + (result.tier === "bad" ? 4 : 9));
    }
    if (action === "trade") {
        next.gold += 130;
        next.pressure = clamp(next.pressure + 2, 0, 100);
    }
    if (action === "press" && result.tier !== "bad") {
        next.pressure = clamp(next.pressure + 3, 0, 100);
    }

    next.bestCombo = Math.max(next.bestCombo, next.combo);
    next.resolved += 1;
    next.event = null;
    next.lastOutcome = {
        action,
        tier: result.tier,
        note,
        factors: factorText(state, event, action),
        bestAction: result.best?.action,
        timedOut: action === "timeout",
    };
    return next;
}

export function tickState(state, dt = 0.1) {
    const next = {...state};
    next.ticks += 1;
    next.timeLeft = Math.max(0, next.timeLeft - dt);
    next.tempo = clamp(next.tempo - dt * 1.15);
    next.vision = clamp(next.vision - dt * 0.75);
    if (next.timeLeft <= 0) next.phase = "ended";
    return next;
}

export function finalScore(state) {
    return Math.max(
        0,
        Math.round(state.score + state.pressure * 4 + Math.max(0, state.gold / 20) + state.bestCombo * 35),
    );
}

export function rankForScore(score) {
    if (score >= 1800) return {rank: "S", label: "Booth legend"};
    if (score >= 1400) return {rank: "A", label: "Elite shot-caller"};
    if (score >= 1000) return {rank: "B", label: "Strong macro read"};
    if (score >= 650) return {rank: "C", label: "Developing commander"};
    return {rank: "D", label: "Reset and review"};
}
