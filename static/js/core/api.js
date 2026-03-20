/**
 * core/api.js
 * Couche d'abstraction HTTP — centralise tous les appels fetch vers le backend.
 * Chaque fonction retourne la donnée désérialisée ou lève une Error.
 */

const _json = (res) => {
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return res.json();
};

// ── Caméras ────────────────────────────────────────────────────────────────
export const startCamera  = (camId, source, sourceType) =>
    fetch('/api/start', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ cam_id: camId, source, source_type: sourceType }),
    }).then(_json);

export const stopCamera   = (camId) =>
    fetch('/api/stop', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ cam_id: camId }),
    }).then(_json);

export const stopAll      = () =>
    fetch('/api/stop_all', { method: 'POST' }).then(_json);

export const fetchStats   = (camId) =>
    fetch(camId ? `/api/stats?cam_id=${encodeURIComponent(camId)}` : '/api/stats').then(_json);

export const fetchHistory = (camId) =>
    fetch(`/api/history?cam_id=${encodeURIComponent(camId)}`).then(_json);

export const loadSavedCameras = () =>
    fetch('/api/cameras').then(_json);

export const saveCameras  = (list) =>
    fetch('/api/cameras/save', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(list),
    }).then(_json);

// ── Menaces ────────────────────────────────────────────────────────────────
export const fetchThreats = (typeFilter) =>
    fetch(typeFilter ? `/api/threats?type=${typeFilter}` : '/api/threats').then(_json);

export const clearThreats = (typeFilter) =>
    fetch('/api/threats/clear', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: typeFilter ? JSON.stringify({ type: typeFilter }) : '{}',
    }).then(_json);

// ── Configuration ──────────────────────────────────────────────────────────
export const fetchConfig  = () => fetch('/api/config').then(_json);

export const saveConfig   = (cfg) =>
    fetch('/api/config', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(cfg),
    }).then(_json);

// ── Charts ─────────────────────────────────────────────────────────────────
export const fetchChartData = (firstCamId) =>
    Promise.all([
        fetchStats(),
        firstCamId ? fetchHistory(firstCamId) : Promise.resolve([]),
    ]);
