/**
 * ui/viewer.js
 * Visionneuse plein écran d'une caméra individuelle.
 */

import { fetchStats }       from '../core/api.js';
import { getCameras }       from '../core/state.js';
import { formatUptime }     from '../core/utils.js';
import { downloadSnapshot } from '../core/utils.js';
import * as Toast           from './toast.js';

let _camId          = null;
let _statsInterval  = null;

// ── Init ───────────────────────────────────────────────────────────────────
export const init = () => {
    document.getElementById('cam-viewer-close')?.addEventListener('click', close);
    document.getElementById('cam-viewer-snap')?.addEventListener('click', () => {
        if (_camId) _snapshot(_camId);
    });
};

// ── Ouverture ──────────────────────────────────────────────────────────────
export const open = (camId) => {
    const meta = getCameras().get(camId);
    if (!meta?.running) {
        Toast.show(`Caméra inactive', 'Démarrez la caméra d'abord`, 'info');
        return;
    }
    _camId = camId;

    document.getElementById('cam-viewer-name').textContent   = meta.label;
    document.getElementById('cam-viewer-source').textContent =
        meta.sourceType === 'index' ? `Indice ${meta.source}` : String(meta.source);

    const img   = document.getElementById('cam-viewer-img');
    img.src     = `/video_feed?cam_id=${encodeURIComponent(camId)}&t=${Date.now()}`;
    img.onerror = () => Toast.show('Erreur flux', `${camId} inaccessible`, 'error');

    document.getElementById('cam-viewer-overlay')?.classList.add('open');

    _statsTick(camId);
    _statsInterval = setInterval(() => _statsTick(camId), 900);
};

// ── Fermeture ──────────────────────────────────────────────────────────────
export const close = () => {
    document.getElementById('cam-viewer-overlay')?.classList.remove('open');
    const img = document.getElementById('cam-viewer-img');
    if (img) img.src = '';
    clearInterval(_statsInterval);
    _statsInterval = null;
    _camId         = null;
};

export const isOpen = () => _camId !== null;
export const getCamId = () => _camId;

// ── Stats dans la visionneuse ──────────────────────────────────────────────
const _statsTick = async (camId) => {
    try {
        const s = await fetchStats(camId);
        const el = (id) => document.getElementById(id);
        if (el('cam-viewer-fps')) el('cam-viewer-fps').textContent = `${(s.fps || 0).toFixed(1)} FPS`;
        if (el('cam-viewer-obj')) el('cam-viewer-obj').textContent = `${s.objects_count || 0} obj.`;
        const dets = s.detections || {};
        if (el('cam-viewer-dets'))
            el('cam-viewer-dets').textContent =
                Object.entries(dets).map(([k, v]) => `${k} ×${v}`).join('   ·   ') || '—';

        const meta = getCameras().get(camId);
        if (meta?.startedAt && el('cam-viewer-uptime'))
            el('cam-viewer-uptime').textContent =
                formatUptime(Math.floor((Date.now() - meta.startedAt) / 1000));
    } catch (_) {}
};

// ── Snapshot ───────────────────────────────────────────────────────────────
const _snapshot = (camId) => {
    const ok = downloadSnapshot(camId);
    if (ok) Toast.show('Capture', `Image sauvegardée — ${camId}`, 'success');
};
