"use strict";

// The browser only talks to the frontend; /data/* is proxied to backend/src/api.py.
const REFRESH_MS = 60_000;
// Measurements further apart than this are not connected in the chart,
// so a time without data (e.g. Steam or backend down) shows as a gap.
const MAX_GAP_MS = 60 * 60 * 1000; // 1 hour

const state = {
    games: [],
    selectedId: null,
    points: [],   // [{t: ms, y: playerCount}]
    range: 0,     // ms, 0 = all
    chart: null,
};

const $ = (id) => document.getElementById(id);
const fmt = new Intl.NumberFormat();

async function request(url, options = {}) {
    const response = await fetch(url, options);
    let body = {};
    try {
        body = await response.json();
    } catch {
        // keep empty body
    }
    if (!response.ok) {
        throw new Error(body.message || `Request failed (${response.status})`);
    }
    return body;
}

function toast(message, isError = false) {
    const el = $("toast");
    el.textContent = message;
    el.className = isError ? "toast toast--error" : "toast";
    el.hidden = false;
    clearTimeout(toast.timer);
    toast.timer = setTimeout(() => { el.hidden = true; }, 3500);
}

// ---------- Health ----------

async function checkHealth() {
    const el = $("health");
    try {
        await request("/health");
        el.textContent = "Backend: online";
        el.className = "health health--ok";
    } catch {
        el.textContent = "Backend: offline";
        el.className = "health health--error";
    }
}

// ---------- Game list ----------

async function loadGames() {
    try {
        const body = await request("/data/games");
        state.games = body.data || [];
        renderGameList();
    } catch (err) {
        toast(err.message, true);
    }
}

function renderGameList() {
    const filter = $("search").value.trim().toLowerCase();
    const list = $("game-list");
    list.innerHTML = "";

    state.games
        .filter((g) => !filter
            || g.game_name.toLowerCase().includes(filter)
            || String(g.game_id).includes(filter))
        .forEach((game) => {
            const li = document.createElement("li");
            li.className = game.game_id === state.selectedId ? "active" : "";

            const name = document.createElement("span");
            name.textContent = game.game_name;
            const id = document.createElement("span");
            id.className = "muted";
            id.textContent = game.game_id;

            li.append(name, id);
            li.addEventListener("click", () => selectGame(game.game_id));
            list.appendChild(li);
        });
}

// ---------- Detail ----------

async function selectGame(gameId) {
    state.selectedId = gameId;
    renderGameList();

    const game = state.games.find((g) => g.game_id === gameId);
    $("empty").hidden = true;
    $("detail").hidden = false;
    $("game-title").textContent = game ? game.game_name : `Game ${gameId}`;
    $("game-link").textContent = `store.steampowered.com/app/${gameId}`;
    $("game-link").href = `https://store.steampowered.com/app/${gameId}`;

    await loadData();
}

async function loadData() {
    if (state.selectedId === null) return;
    const gameId = state.selectedId;
    try {
        const body = await request(`/data/games/${gameId}`);
        if (gameId !== state.selectedId) return; // user switched meanwhile
        state.points = (body.data || [])
            .map((d) => ({ t: new Date(d.time).getTime(), y: d.player_count }))
            .filter((p) => !Number.isNaN(p.t))
            .sort((a, b) => a.t - b.t);
        renderDetail();
    } catch (err) {
        toast(err.message, true);
    }
}

function visiblePoints() {
    if (!state.range) return state.points;
    const from = Date.now() - state.range;
    return state.points.filter((p) => p.t >= from);
}

function renderDetail() {
    const points = visiblePoints();
    const values = points.map((p) => p.y);

    $("stat-current").textContent = values.length ? fmt.format(values[values.length - 1]) : "–";
    $("stat-peak").textContent = values.length ? fmt.format(Math.max(...values)) : "–";
    $("stat-avg").textContent = values.length
        ? fmt.format(Math.round(values.reduce((a, b) => a + b, 0) / values.length))
        : "–";
    $("stat-count").textContent = fmt.format(values.length);

    $("no-data").hidden = values.length > 0;
    renderChart(points);
}

// True if a point has no neighbour within MAX_GAP_MS on either side.
// Such a point has no line to it, so it is drawn as a dot instead.
function isIsolated(data, index) {
    const point = data[index];
    if (!point) return false;
    const prev = data[index - 1];
    const next = data[index + 1];
    const gapBefore = !prev || point.x - prev.x > MAX_GAP_MS;
    const gapAfter = !next || next.x - point.x > MAX_GAP_MS;
    return gapBefore && gapAfter;
}

// x-axis limits. With a timeframe (24h, 7 days, 30 days) the axis always shows the
// whole timeframe up to now, even if there is no data for part of it.
// With "All" (range 0) it goes from the first to the last data point.
function xAxisRange(data, range, now) {
    if (range) return { min: now - range, max: now };
    return {
        min: data.length ? data[0].x : undefined,
        max: data.length ? data[data.length - 1].x : undefined,
    };
}

function renderChart(points) {
    if (typeof Chart === "undefined") {
        toast("Chart library could not be loaded.", true);
        return;
    }

    const data = points.map((p) => ({ x: p.t, y: p.y }));
    const { min: xMin, max: xMax } = xAxisRange(data, state.range, Date.now());

    if (state.chart) {
        state.chart.data.datasets[0].data = data;
        state.chart.options.scales.x.min = xMin;
        state.chart.options.scales.x.max = xMax;
        state.chart.update("none");
        return;
    }

    state.chart = new Chart($("chart"), {
        type: "line",
        data: {
            datasets: [{
                label: "Players",
                data,
                borderColor: "#66c0f4",
                backgroundColor: "rgba(102, 192, 244, 0.15)",
                fill: true,
                spanGaps: MAX_GAP_MS,
                pointRadius: (ctx) => (isIsolated(ctx.dataset.data, ctx.dataIndex) ? 3 : 0),
                pointBackgroundColor: "#66c0f4",
                pointHitRadius: 8,
                borderWidth: 2,
                tension: 0.2,
            }],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            animation: false,
            interaction: { mode: "index", intersect: false },
            plugins: {
                legend: { display: false },
                tooltip: {
                    callbacks: {
                        title: (items) => new Date(items[0].parsed.x).toLocaleString(),
                        label: (item) => ` ${fmt.format(item.parsed.y)} players`,
                    },
                },
            },
            scales: {
                x: {
                    type: "linear",
                    min: xMin,
                    max: xMax,
                    ticks: {
                        color: "#8f98a0",
                        maxTicksLimit: 8,
                        callback: (value) => new Date(value).toLocaleString([], {
                            month: "short", day: "numeric", hour: "2-digit", minute: "2-digit",
                        }),
                    },
                    grid: { color: "rgba(255,255,255,0.05)" },
                },
                y: {
                    beginAtZero: true,
                    ticks: { color: "#8f98a0", callback: (v) => fmt.format(v) },
                    grid: { color: "rgba(255,255,255,0.05)" },
                },
            },
        },
    });
}

// ---------- Actions ----------

async function addGame(event) {
    event.preventDefault();
    const input = $("add-input");
    const gameId = Number.parseInt(input.value, 10);
    if (!gameId || gameId <= 0) {
        toast("Please enter a valid Steam app ID.", true);
        return;
    }
    try {
        await request(`/data/games/${gameId}`, { method: "POST" });
        toast(`Game ${gameId} added.`);
        input.value = "";
        await loadGames();
        await selectGame(gameId);
    } catch (err) {
        toast(err.message, true);
    }
}

async function removeGame() {
    if (state.selectedId === null) return;
    const game = state.games.find((g) => g.game_id === state.selectedId);
    const name = game ? game.game_name : state.selectedId;
    if (!confirm(`Remove "${name}" and all of its data?`)) return;

    try {
        await request(`/data/games/${state.selectedId}`, { method: "DELETE" });
        toast(`"${name}" removed.`);
        state.selectedId = null;
        state.points = [];
        $("detail").hidden = true;
        $("empty").hidden = false;
        await loadGames();
    } catch (err) {
        toast(err.message, true);
    }
}

function setRange(event) {
    const button = event.target.closest("button");
    if (!button) return;
    document.querySelectorAll("#ranges button").forEach((b) => b.classList.remove("active"));
    button.classList.add("active");
    state.range = Number(button.dataset.range);
    renderDetail();
}

// ---------- Init ----------

document.addEventListener("DOMContentLoaded", async () => {
    $("add-form").addEventListener("submit", addGame);
    $("remove-btn").addEventListener("click", removeGame);
    $("ranges").addEventListener("click", setRange);
    $("search").addEventListener("input", renderGameList);

    await Promise.all([checkHealth(), loadGames()]);
    if (state.games.length) await selectGame(state.games[0].game_id);

    setInterval(() => {
        checkHealth();
        loadData();
    }, REFRESH_MS);
});
