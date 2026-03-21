/**
 * camera/controller.js
 * Orchestrateur des caméras — fait le lien entre l'API, l'état et les tuiles DOM.
 */

import * as api      from '../core/api.js';
import * as state    from '../core/state.js';
import * as tile     from './tile.js';
import * as Viewer   from '../ui/viewer.js';
import * as Toast    from '../ui/toast.js';
import * as Nav      from '../ui/nav.js';
import * as Modal    from '../ui/modal.js';
import { nextCamId, syncSeq } from '../core/state.js';
import { downloadSnapshot }   from '../core/utils.js';

// ── Chargement initial depuis le backend ───────────────────────────────────
export const loadSaved = async () => {
    try {
        const saved = await api.loadSavedCameras();
        if (!Array.isArray(saved) || !saved.length) return;

        saved.forEach(cam => {
            const meta = _makeMeta(cam.camId, cam.label, cam.source, cam.sourceType);
            state.getCameras().set(cam.camId, meta);
            syncSeq(cam.camId);
        });

        if (state.getCameras().size > 0) {
            _removePlaceholder();
            state.getCameras().forEach(meta => _renderTile(meta));
            _updateGlobalUI();
            Toast.show('Caméras restaurées', `${state.getCameras().size} caméra(s) chargée(s)`, 'info');
        }
    } catch (e) { console.warn('[GOD\'S EYE] Caméras sauvegardées introuvables :', e); }
};

// ── Ajout d'une caméra ─────────────────────────────────────────────────────
export const add = ({ label, source, sourceType }) => {
    const camId = nextCamId();
    const meta  = _makeMeta(camId, label || camId, source, sourceType);
    state.getCameras().set(camId, meta);
    _removePlaceholder();
    _renderTile(meta);
    _updateGlobalUI();
    _persist();
    Toast.show('Caméra ajoutée', meta.label, 'info');
};

// ── Édition de la source ───────────────────────────────────────────────────
export const edit = (camId) => {
    const meta = state.getCameras().get(camId);
    if (!meta) return;

    Modal.openEdit(meta, async ({ label, source, sourceType }) => {
        const wasRunning = meta.running;

        // Arrêt si active
        if (wasRunning) await stop(camId);

        // Mise à jour des métadonnées
        meta.label      = label || meta.label;
        meta.source     = source;
        meta.sourceType = sourceType;

        // Mise à jour de l'affichage de la tuile
        tile.updateMeta(camId, meta.label, meta.source, meta.sourceType);

        _persist();
        Toast.show('Source modifiée', meta.label, 'info');

        // Redémarrage automatique si la caméra était active
        if (wasRunning) {
            await start(camId);
        }
    });
};

// ── Expand (pour les liens internes depuis tile.js) ─────────────────────────
export const expand = (camId) => {
    Viewer.open(camId);
};

// ── Démarrage / Arrêt ──────────────────────────────────────────────────────
export const toggle = (camId) => {
    const meta = state.getCameras().get(camId);
    if (!meta) return;
    meta.running ? stop(camId) : start(camId);
};

export const start = async (camId) => {
    const meta = state.getCameras().get(camId);
    if (!meta || meta.running) return;

    // Animation de chargement
    tile.setLoading(camId);

    try {
        const res = await api.startCamera(camId, meta.source, meta.sourceType);
        if (!res.success) {
            tile.setInactive(camId);
            Toast.show('Erreur', res.message || 'Démarrage impossible', 'error');
            return;
        }
    } catch {
        if (meta.sourceType === 'index') {
            tile.setInactive(camId);
            Toast.show('Erreur', 'Backend inaccessible', 'error');
            return;
        }
    }

    meta.running   = true;
    meta.startedAt = Date.now();
    tile.setActive(camId, meta.label);
    meta.uptimeInterval = setInterval(() => tile.updateStats(camId, 0, {}, meta.startedAt), 1000);
    _updateGlobalUI();
    Toast.show('Détection activée', `${meta.label} — Violence + Incendie`, 'success');
};

export const stop = async (camId) => {
    const meta = state.getCameras().get(camId);
    if (!meta || !meta.running) return;

    try { await api.stopCamera(camId); } catch (_) {}

    meta.running = false;
    clearInterval(meta.uptimeInterval);
    meta.uptimeInterval = null;

    if (Viewer.getCamId() === camId) Viewer.close();
    tile.setInactive(camId);
    _updateGlobalUI();
    Toast.show('Caméra arrêtée', meta.label, 'info');
};

export const stopAll = () => {
    state.getCameras().forEach((_, id) => {
        if (state.getCameras().get(id)?.running) stop(id);
    });
};

// ── Suppression ────────────────────────────────────────────────────────────
export const remove = (camId) => {
    const meta = state.getCameras().get(camId);
    if (meta?.running) stop(camId);
    state.getCameras().delete(camId);
    tile.remove(camId);
    if (state.getCameras().size === 0) _showPlaceholder();
    _updateGlobalUI();
    _persist();
};

// ── Erreur de flux ─────────────────────────────────────────────────────────
export const onStreamError = (camId) => {
    tile.setError(camId);
    Toast.show('Erreur de flux', `${camId} — flux interrompu`, 'error');
};

// ── Snapshot ───────────────────────────────────────────────────────────────
export const snapshot = (camId) => {
    const ok = downloadSnapshot(camId);
    if (ok) Toast.show('Capture', `Image sauvegardée — ${camId}`, 'success');
};

// ── Helpers privés ─────────────────────────────────────────────────────────
const _makeMeta = (camId, label, source, sourceType) => ({
    camId, label, source, sourceType,
    running: false, startedAt: null, uptimeInterval: null,
});

const _renderTile = (meta) => {
    tile.create(meta, {
        onStart:    () => toggle(meta.camId),
        onRemove:   () => remove(meta.camId),
        onExpand:   () => Viewer.open(meta.camId),
        onSnapshot: () => snapshot(meta.camId),
        onEdit:     () => edit(meta.camId),
    });
};

const _updateGlobalUI = () => {
    const running = [...state.getCameras().values()].filter(c => c.running).length;
    const el = document.getElementById('cam-count');
    if (el) el.textContent = running;
    const stopBtn = document.getElementById('btn-stop-all');
    if (stopBtn) stopBtn.disabled = running === 0;
    Nav.updateSystemStatus(running > 0);
};

const _persist = () => {
    const list = [...state.getCameras().values()].map(
        ({ camId, label, source, sourceType }) => ({ camId, label, source, sourceType })
    );
    api.saveCameras(list).catch(() => {});
};

const _removePlaceholder = () => document.getElementById('cam-placeholder')?.remove();

const _showPlaceholder = () => {
    if (document.getElementById('cam-placeholder')) return;
    const grid = document.getElementById('cam-grid');
    const ph   = document.createElement('div');
    ph.className = 'cam-placeholder';
    ph.id        = 'cam-placeholder';
    ph.innerHTML = `
        <div class="placeholder-inner">
            <svg viewBox="0 0 64 64" fill="none">
                <rect x="4" y="12" width="56" height="40" rx="4" stroke="currentColor" stroke-width="2"/>
                <circle cx="32" cy="32" r="10" stroke="currentColor" stroke-width="2"/>
                <circle cx="32" cy="32" r="3" fill="currentColor"/>
                <circle cx="50" cy="18" r="3" stroke="currentColor" stroke-width="2"/>
            </svg>
            <p class="placeholder-title">Aucune caméra configurée</p>
            <p class="placeholder-hint">Cliquez sur <strong>Ajouter une Caméra</strong> pour commencer</p>
            <button class="btn btn-primary" id="btn-add-ph">
                <svg viewBox="0 0 16 16" fill="none">
                    <path d="M8 3v10M3 8h10" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
                </svg>
                Ajouter une Caméra
            </button>
        </div>`;
    grid?.appendChild(ph);
    document.getElementById('btn-add-ph')
        ?.addEventListener('click', () => document.getElementById('btn-add-camera')?.click());
};