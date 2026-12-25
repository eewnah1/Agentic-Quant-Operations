import {
    ACTIONS,
    OBJECTIVES,
    applyOutcome,
    clamp,
    createInitialState,
    eventForRound,
    finalScore,
    mulberry32,
    rankForScore,
    rankedActions,
    tickState,
} from "./game.js";

const $ = (id) => document.getElementById(id);

class SoundBus {
    constructor() {
        this.enabled = localStorage.getItem("clutch-sound") !== "off";
        this.ctx = null;
    }

    ensure() {
        if (!this.enabled) return null;
        if (!this.ctx) {
            try {
                this.ctx = new window.AudioContext();
            } catch {
                return null;
            }
        }
        if (this.ctx.state === "suspended") this.ctx.resume().catch(() => {
        });
        return this.ctx;
    }

    tone(freq, duration = 0.09, type = "sine", gain = 0.045, delay = 0) {
        const ctx = this.ensure();
        if (!ctx) return;
        const osc = ctx.createOscillator();
        const amp = ctx.createGain();
        osc.type = type;
        osc.frequency.value = freq;
        amp.gain.setValueAtTime(0.0001, ctx.currentTime + delay);
        amp.gain.exponentialRampToValueAtTime(gain, ctx.currentTime + delay + 0.015);
        amp.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + delay + duration);
        osc.connect(amp).connect(ctx.destination);
        osc.start(ctx.currentTime + delay);
        osc.stop(ctx.currentTime + delay + duration + 0.03);
    }

    click() {
        this.tone(520, 0.05, "triangle", 0.025);
    }

    good() {
        this.tone(520, 0.09, "triangle", 0.04);
        this.tone(780, 0.11, "triangle", 0.04, 0.07);
    }

    scrappy() {
        this.tone(390, 0.08, "triangle", 0.035);
        this.tone(520, 0.09, "triangle", 0.03, 0.06);
    }

    bad() {
        this.tone(170, 0.16, "sawtooth", 0.035);
    }

    end(win) {
        if (win) {
            this.good();
            this.tone(1040, 0.18, "triangle", 0.045, 0.16);
        } else this.bad();
    }
}

class ClutchControl {
    constructor() {
        this.el = {
            arena: $("arena"),
            overlay: $("overlay"),
            start: $("start"),
            timer: $("timer"),
            eventTitle: $("eventTitle"),
            eventText: $("eventText"),
            eventClock: $("eventClock"),
            objectivePill: $("objectivePill"),
            actions: $("actions"),
            log: $("log"),
            toast: $("toast"),
            units: $("units"),
            leaderboard: $("leaderboard"),
            soundToggle: $("soundToggle"),
            boothNote: $("boothNote"),
            best: $("best"),
        };
        this.sound = new SoundBus();
        this.state = createInitialState();
        this.random = mulberry32(this.state.seed);
        this.round = 0;
        this.units = [];
        this.eventEndsAt = 0;
        this.phaseTimer = null;
        this.autopilot = new URLSearchParams(location.search).has("autoplay") || new URLSearchParams(location.search).has("booth");
        this.booth = new URLSearchParams(location.search).has("booth");
        this.bestScore = Number(localStorage.getItem("clutch-best-v2") || 0);
        this.buildActions();
        this.spawnUnits();
        this.bind();
        this.renderLeaderboard();
        this.renderMetrics();
        this.renderSound();
        this.setStandby("Draft complete", "Choose Start round when the booth is ready.");
        this.loop();
        this.animationLoop();
        if (this.booth) {
            this.el.boothNote.textContent = "Booth attract mode enabled. The game will auto-start and cycle for spectators.";
            setTimeout(() => this.start(true), 1800);
        }
    }

    buildActions() {
        this.el.actions.innerHTML = "";
        for (const [id, action] of Object.entries(ACTIONS)) {
            const button = document.createElement("button");
            button.type = "button";
            button.className = "action";
            button.dataset.action = id;
            button.innerHTML = `<b>${action.label}<span class="kbd">${action.key}</span></b><span>${action.summary} · ${action.detail}</span>`;
            button.addEventListener("click", () => this.resolve(id));
            this.el.actions.appendChild(button);
        }
    }

    bind() {
        this.el.start.addEventListener("click", () => this.start(false));
        this.el.soundToggle.addEventListener("click", () => {
            this.sound.enabled = !this.sound.enabled;
            localStorage.setItem("clutch-sound", this.sound.enabled ? "on" : "off");
            this.renderSound();
            this.sound.click();
        });
        document.addEventListener("keydown", (event) => {
            if (this.state.phase !== "live") return;
            const action = Object.entries(ACTIONS).find(([, item]) => item.key === event.key)?.[0];
            if (action) this.resolve(action);
        });
    }

    renderSound() {
        this.el.soundToggle.textContent = this.sound.enabled ? "Sound on" : "Sound off";
        this.el.soundToggle.setAttribute("aria-pressed", String(this.sound.enabled));
    }

    start(auto = false) {
        const seed = Date.now() % 2147483647;
        this.state = createInitialState(seed);
        this.state.phase = "live";
        this.random = mulberry32(seed);
        this.round = 0;
        this.auto = auto || this.autopilot;
        this.el.overlay.classList.add("hidden");
        this.el.log.innerHTML = "";
        this.log(auto ? "Attract mode started. Watch the shot-caller read the map." : "Round started. Read the map, shot-caller.");
        this.sound.click();
        this.nextEvent();
        this.renderMetrics();
    }

    setStandby(title, text) {
        this.el.eventTitle.textContent = title;
        this.el.eventText.textContent = text;
        this.el.objectivePill.textContent = "standby";
        this.el.eventClock.textContent = "--";
        this.setActionsEnabled(false);
        document.querySelectorAll(".obj").forEach((node) => node.classList.remove("hot"));
    }

    nextEvent() {
        if (this.state.phase !== "live") return;
        const event = eventForRound(this.round++, this.random);
        this.state.event = event;
        this.eventEndsAt = performance.now() + event.duration * 1000;
        this.el.eventTitle.textContent = event.title;
        this.el.eventText.textContent = event.context;
        this.el.objectivePill.textContent = OBJECTIVES[event.objective].label;
        this.setActionsEnabled(true);
        document.querySelectorAll(".obj").forEach((node) => node.classList.toggle("hot", node.dataset.obj === event.objective));
        document.querySelectorAll(".unit").forEach((node, index) => node.classList.toggle("hot", index % 3 === 0));
        if (this.auto) {
            setTimeout(() => {
                if (this.state.phase === "live" && this.state.event === event) {
                    this.resolve(rankedActions(this.state, event)[0].action);
                }
            }, 850 + this.random() * 450);
        }
    }

    setActionsEnabled(enabled) {
        this.el.actions.querySelectorAll("button").forEach((button) => {
            button.disabled = !enabled;
        });
    }

    resolve(action) {
        if (this.state.phase !== "live" || !this.state.event) return;
        const event = this.state.event;
        this.state = applyOutcome(this.state, event, action);
        const outcome = this.state.lastOutcome;
        this.el.arena.classList.remove("good-flash", "bad-flash");
        void this.el.arena.offsetWidth;
        this.el.arena.classList.add(outcome.tier === "bad" ? "bad-flash" : "good-flash");
        const objective = document.querySelector(`.obj[data-obj="${event.objective}"]`);
        if (objective) objective.classList.add("struck");
        setTimeout(() => {
            if (objective) objective.classList.remove("struck");
        }, 700);
        this.setActionsEnabled(false);
        this.logOutcome(outcome, event);
        this.toast(outcome);
        this.sound[outcome.tier]();
        this.renderMetrics();

        if (this.state.pressure >= 100) {
            setTimeout(() => this.end(true), 650);
            return;
        }
        this.setStandbySoon();
    }

    setStandbySoon() {
        this.el.eventTitle.textContent = "Formation resetting";
        this.el.eventText.textContent = "Next window opening. Watch the metrics decay.";
        this.el.objectivePill.textContent = "rotation";
        this.el.eventClock.textContent = "--";
        clearTimeout(this.phaseTimer);
        this.phaseTimer = setTimeout(() => this.nextEvent(), 720);
    }

    logOutcome(outcome, event) {
        const best = outcome.bestAction && outcome.bestAction !== outcome.action ? ` Best read: ${ACTIONS[outcome.bestAction].label}.` : "";
        const prefix = outcome.timedOut ? "Timeout" : ACTIONS[outcome.action]?.label || "Call";
        this.log(`${outcome.note}: ${prefix} on ${OBJECTIVES[event.objective].label}. ${outcome.factors}.${best}`, outcome.tier);
    }

    toast(outcome) {
        const title = outcome.tier === "good" ? "Clean read" : outcome.tier === "scrappy" ? "Scrappy conversion" : "Punished";
        this.el.toast.innerHTML = `<b>${title}</b><br><span>${outcome.factors}</span>`;
        this.el.toast.className = `toast show ${outcome.tier}`;
        clearTimeout(this.toastTimer);
        this.toastTimer = setTimeout(() => this.el.toast.classList.remove("show"), 1500);
    }

    log(text, cls = "mid") {
        const row = document.createElement("div");
        row.className = cls;
        row.textContent = text;
        this.el.log.prepend(row);
    }

    loop() {
        if (this.state.phase === "live") {
            this.state = tickState(this.state, 0.1);
            if (this.state.event) {
                const remaining = Math.max(0, (this.eventEndsAt - performance.now()) / 1000);
                this.el.eventClock.textContent = `${remaining.toFixed(1)}s`;
                if (remaining <= 0) this.resolve("timeout");
            }
            if (this.state.timeLeft <= 0) this.end(false);
            this.renderMetrics();
        }
        setTimeout(() => this.loop(), 100);
    }

    renderMetrics() {
        const values = [
            ["gold", this.state.gold],
            ["tempo", this.state.tempo],
            ["vision", this.state.vision],
            ["morale", this.state.morale],
            ["pressure", this.state.pressure],
        ];
        for (const [key, value] of values) {
            const pct = key === "gold" ? clamp(50 + value / 120) : clamp(value);
            $(`${key}Bar`).style.width = `${pct}%`;
            $(`${key}Text`).textContent = key === "pressure" ? `${Math.round(value)}%` : Math.round(value);
        }
        $("score").textContent = this.state.score;
        $("combo").textContent = `${this.state.combo}×`;
        this.el.timer.textContent = this.state.timeLeft.toFixed(1);
        this.el.best.textContent = String(this.bestScore);
    }

    spawnUnits() {
        this.el.units.innerHTML = "";
        this.units = [];
        for (let lane = 0; lane < 5; lane++) {
            for (const side of ["blue", "red"]) {
                const node = document.createElement("div");
                node.className = `unit ${side}`;
                this.el.units.appendChild(node);
                this.units.push({node, side, lane, phase: Math.random() * Math.PI * 2});
            }
        }
    }

    animationLoop() {
        const now = performance.now() / 1000;
        const tempoShift = (this.state.tempo - 50) / 4.5;
        const pressureShift = this.state.pressure / 18;
        for (const unit of this.units) {
            const wave = Math.sin(now * 1.8 + unit.phase) * 2.4;
            const bob = Math.cos(now * 1.4 + unit.phase) * 2.1;
            let x;
            let y;
            if (unit.side === "blue") {
                x = 18 + unit.lane * 6.8 + wave + tempoShift + pressureShift;
                y = 80 - unit.lane * 7.2 + bob - tempoShift / 2;
            } else {
                x = 78 - unit.lane * 5.8 + wave - tempoShift - pressureShift / 2;
                y = 18 + unit.lane * 7.2 + bob + tempoShift / 2;
            }
            if (this.state.event) {
                const obj = OBJECTIVES[this.state.event.objective];
                const pull = unit.side === "blue" ? 0.12 + this.state.tempo / 600 : 0.1;
                x += (obj.x - x) * pull;
                y += (obj.y - y) * pull;
            }
            unit.node.style.left = `${clamp(x, 7, 91)}%`;
            unit.node.style.top = `${clamp(y, 9, 91)}%`;
            unit.node.style.opacity = this.state.phase === "live" ? "1" : ".55";
        }
        requestAnimationFrame(() => this.animationLoop());
    }

    end(win) {
        if (this.state.phase !== "live") return;
        this.state.phase = "ended";
        clearTimeout(this.phaseTimer);
        const score = finalScore(this.state);
        const rank = rankForScore(score);
        if (score > this.bestScore) {
            this.bestScore = score;
            localStorage.setItem("clutch-best-v2", String(score));
        }
        this.sound.end(win);
        this.setActionsEnabled(false);
        document.querySelectorAll(".obj").forEach((node) => node.classList.remove("hot"));
        this.el.overlay.classList.remove("hidden");
        this.el.overlay.innerHTML = `
      <div class="modal">
        <span class="tag">${win ? "Victory conversion" : "Round complete"}</span>
        <div class="rank">${rank.rank}</div>
        <h2>${win ? "You closed the game." : rank.label}</h2>
        <p>${win ? "Core pressure hit 100%. Your macro chain converted into a finish." : "The clock expired. Review the factor feedback and run it back."}</p>
        <div class="end-grid">
          <div><span class="mini">Final score</span><b>${score}</b></div>
          <div><span class="mini">Best combo</span><b>${this.state.bestCombo}×</b></div>
          <div><span class="mini">Clean / scrappy / punished</span><b>${this.state.good} / ${this.state.scrappy} / ${this.state.bad}</b></div>
          <div><span class="mini">Core pressure</span><b>${Math.round(this.state.pressure)}%</b></div>
        </div>
        <div class="name-row"><input id="initials" maxlength="3" aria-label="Leaderboard initials" placeholder="ABC"><button id="saveScore" type="button">Save score</button></div>
        <button class="bigbtn" id="playAgain" type="button">Play again</button>
        <p class="mini">Local leaderboard only · no account or network required</p>
      </div>`;
        $("playAgain").addEventListener("click", () => this.start(false));
        $("saveScore").addEventListener("click", () => this.saveScore(score));
        if (this.booth) setTimeout(() => this.start(true), 5200);
        this.renderMetrics();
    }

    saveScore(score) {
        const input = $("initials");
        const initials = (input.value || "C9").toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0, 3) || "C9";
        const rows = this.readLeaderboard();
        rows.push({initials, score, date: new Date().toISOString()});
        rows.sort((a, b) => b.score - a.score);
        localStorage.setItem("clutch-leaderboard", JSON.stringify(rows.slice(0, 5)));
        input.value = initials;
        $("saveScore").textContent = "Saved";
        this.renderLeaderboard();
    }

    readLeaderboard() {
        try {
            const rows = JSON.parse(localStorage.getItem("clutch-leaderboard") || "[]");
            return Array.isArray(rows) ? rows : [];
        } catch {
            return [];
        }
    }

    renderLeaderboard() {
        const rows = this.readLeaderboard();
        this.el.leaderboard.innerHTML = "";
        if (!rows.length) {
            const empty = document.createElement("li");
            empty.className = "empty";
            empty.textContent = "No saved booth scores yet.";
            this.el.leaderboard.appendChild(empty);
            return;
        }
        for (const row of rows) {
            const item = document.createElement("li");
            item.textContent = `${row.initials} — ${row.score}`;
            this.el.leaderboard.appendChild(item);
        }
    }
}

window.clutchControl = new ClutchControl();
