/**
 * config/charts.js
 * Initialisation et mise à jour des graphiques Chart.js dans l'onglet Analytiques.
 */

import { fetchChartData } from '../core/api.js';
import { getCameras }     from '../core/state.js';

let _charts = {};

export const init = () => {
    if (typeof Chart === 'undefined') return;

    Chart.defaults.color       = '#3d5068';
    Chart.defaults.borderColor = 'rgba(255,255,255,0.055)';
    Chart.defaults.font.family = "'IBM Plex Mono', monospace";
    Chart.defaults.font.size   = 10;

    _charts.detections = new Chart(document.getElementById('detections-chart'), {
        type: 'bar',
        data: {
            labels: [],
            datasets: [{
                data: [],
                backgroundColor: 'rgba(56,189,248,0.55)',
                borderColor:     'rgba(56,189,248,1)',
                borderWidth: 1, borderRadius: 3,
            }],
        },
        options: {
            responsive: true, maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: {
                y: { beginAtZero: true, ticks: { color: '#3d5068' }, grid: { color: 'rgba(255,255,255,0.04)' } },
                x: { ticks: { color: '#7e95af' }, grid: { display: false } },
            },
        },
    });

    _charts.history = new Chart(document.getElementById('history-chart'), {
        type: 'line',
        data: {
            labels: [],
            datasets: [{
                data: [],
                borderColor:     '#38bdf8',
                backgroundColor: 'rgba(56,189,248,0.07)',
                borderWidth: 2, fill: true, tension: 0.4,
                pointRadius: 2, pointBackgroundColor: '#38bdf8',
            }],
        },
        options: {
            responsive: true, maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: {
                y: { beginAtZero: true, ticks: { color: '#3d5068' }, grid: { color: 'rgba(255,255,255,0.04)' } },
                x: { ticks: { color: '#3d5068', maxTicksLimit: 8 }, grid: { display: false } },
            },
        },
    });
};

export const refresh = async () => {
    try {
        const firstCamId = [...getCameras().keys()][0] ?? null;
        const [allStats, history] = await fetchChartData(firstCamId);

        // Graphique détections par classe
        const merged = {};
        (Array.isArray(allStats) ? allStats : []).forEach(s => {
            Object.entries(s.detections || {}).forEach(([k, v]) => {
                merged[k] = (merged[k] || 0) + v;
            });
        });
        _charts.detections.data.labels              = Object.keys(merged);
        _charts.detections.data.datasets[0].data    = Object.values(merged);
        _charts.detections.update();

        // Graphique historique
        if (history.length) {
            _charts.history.data.labels              = history.map(e => new Date(e.timestamp).toLocaleTimeString('fr-FR'));
            _charts.history.data.datasets[0].data    = history.map(e => Object.keys(e.objects || {}).length);
            _charts.history.update();
        }
    } catch (_) {}
};
