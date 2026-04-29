// static/js/config/charts.js  — version corrigée complète

import { fetchChartData } from '../core/api.js';
import { getCameras }     from '../core/state.js';

let _charts      = {};
let _initialized = false;
let _refreshTimer = null;

// ── Init paresseuse ────────────────────────────────────────────────────────
export const ensureInit = () => {
    if (_initialized || typeof Chart === 'undefined') return;
    _initialized = true;
    _createCharts();
};

// Garde l'ancien export pour ne pas casser les imports existants
export const init = () => { /* no-op — remplacé par ensureInit() */ };

// ── Création réelle des charts (appelée quand le canvas est visible) ──────
const _createCharts = () => {
    Chart.defaults.color       = '#3d5068';
    Chart.defaults.borderColor = 'rgba(255,255,255,0.055)';
    Chart.defaults.font.family = "'IBM Plex Mono', monospace";
    Chart.defaults.font.size   = 10;

    const detCtx = document.getElementById('detections-chart');
    const hisCtx = document.getElementById('history-chart');
    if (!detCtx || !hisCtx) return;

    _charts.detections = new Chart(detCtx, {
        type: 'bar',
        data: {
            labels: [],
            datasets: [{
                label: 'Détections',
                data: [],
                backgroundColor: [
                    'rgba(239,68,68,0.55)',   // violence → rouge
                    'rgba(249,115,22,0.55)',  // fire     → orange
                    'rgba(56,189,248,0.55)',  // autres   → bleu
                ],
                borderColor: [
                    'rgba(239,68,68,1)',
                    'rgba(249,115,22,1)',
                    'rgba(56,189,248,1)',
                ],
                borderWidth: 1,
                borderRadius: 4,
            }],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            animation: { duration: 400 },
            plugins: { legend: { display: false } },
            scales: {
                y: {
                    beginAtZero: true,
                    ticks: { color: '#3d5068', stepSize: 1 },
                    grid: { color: 'rgba(255,255,255,0.04)' },
                },
                x: {
                    ticks: { color: '#7e95af', maxRotation: 30 },
                    grid: { display: false },
                },
            },
        },
    });

    _charts.history = new Chart(hisCtx, {
        type: 'line',
        data: {
            labels: [],
            datasets: [{
                label: 'Objets détectés',
                data: [],
                borderColor:     '#38bdf8',
                backgroundColor: 'rgba(56,189,248,0.07)',
                borderWidth: 2,
                fill: true,
                tension: 0.4,
                pointRadius: 3,
                pointBackgroundColor: '#38bdf8',
            }],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            animation: { duration: 300 },
            plugins: { legend: { display: false } },
            scales: {
                y: {
                    beginAtZero: true,
                    ticks: { color: '#3d5068', stepSize: 1 },
                    grid: { color: 'rgba(255,255,255,0.04)' },
                },
                x: {
                    ticks: { color: '#3d5068', maxTicksLimit: 8, maxRotation: 0 },
                    grid: { display: false },
                },
            },
        },
    });
};

// ── Rafraîchissement des données ───────────────────────────────────────────
export const refresh = async () => {
    ensureInit();   // ← garantit que les charts existent avant update()
    if (!_charts.detections || !_charts.history) return;

    try {
        const firstCamId          = [...getCameras().keys()][0] ?? null;
        const [allStats, history] = await fetchChartData(firstCamId);

        // Graphique 1 : détections par classe (toutes caméras confondues)
        const merged = {};
        (Array.isArray(allStats) ? allStats : []).forEach(s => {
            Object.entries(s.detections || {}).forEach(([k, v]) => {
                merged[k] = (merged[k] || 0) + v;
            });
        });

        // Trier par nombre décroissant pour lisibilité
        const sorted  = Object.entries(merged).sort(([,a],[,b]) => b - a);
        const labels  = sorted.map(([k]) => k);
        const values  = sorted.map(([,v]) => v);

        // Couleur par type de menace
        const colors  = labels.map(l => {
            if (l.startsWith('[violence]')) return 'rgba(239,68,68,0.65)';
            if (l.startsWith('[fire]'))     return 'rgba(249,115,22,0.65)';
            return 'rgba(56,189,248,0.55)';
        });
        const borders = labels.map(l => {
            if (l.startsWith('[violence]')) return 'rgba(239,68,68,1)';
            if (l.startsWith('[fire]'))     return 'rgba(249,115,22,1)';
            return 'rgba(56,189,248,1)';
        });

        _charts.detections.data.labels                         = labels;
        _charts.detections.data.datasets[0].data              = values;
        _charts.detections.data.datasets[0].backgroundColor   = colors;
        _charts.detections.data.datasets[0].borderColor       = borders;
        _charts.detections.update();

        // Graphique 2 : historique de la première caméra active
        if (Array.isArray(history) && history.length) {
            const MAX_POINTS = 30;
            const slice = history.slice(-MAX_POINTS);

            _charts.history.data.labels =
                slice.map(e => new Date(e.timestamp).toLocaleTimeString('fr-FR'));
            _charts.history.data.datasets[0].data =
                slice.map(e => Object.values(e.objects || {}).reduce((a,b) => a+b, 0));
            _charts.history.update();
        }

    } catch (err) {
        console.warn('[Charts] refresh error:', err);
    }
};

// ── Auto-refresh pendant que l'onglet est actif ───────────────────────────
export const startAutoRefresh = (intervalMs = 3000) => {
    stopAutoRefresh();
    refresh();
    _refreshTimer = setInterval(refresh, intervalMs);
};

export const stopAutoRefresh = () => {
    clearInterval(_refreshTimer);
    _refreshTimer = null;
};