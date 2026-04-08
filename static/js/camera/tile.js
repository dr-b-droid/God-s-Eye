/**
 * Crée et gEre le DOM d'une tuile caméra dans la grille.
 */

import { esc, formatUptime } from '../core/utils.js';

/**
 * Crée et insEre une tuile dans #cam-grid.
 * @param {object}   meta        Métadonnées de la caméra.
 * @param {Function} onStart     Callback démarrage/arret.
 * @param {Function} onRemove    Callback suppression.
 * @param {Function} onExpand    Callback ouverture visionneuse.
 * @param {Function} onSnapshot  Callback capture.
 */
export const create = (meta, { onStart, onRemove, onExpand, onSnapshot, onEdit }) => {
    const { camId, label, source, sourceType } = meta;
    const srcLabel = sourceType === 'index' ? `Indice ${source}` : source;

    const tile = document.createElement('div');
    tile.className = 'cam-tile';
    tile.id        = `tile-${camId}`;

    tile.innerHTML = `
        <div class="cam-tile-header">
            <div class="cam-tile-info">
                <div class="cam-status-dot" id="dot-${camId}"></div>
                <div>
                    <div class="cam-tile-name" id="name-${camId}">${esc(label)}</div>
                    <div class="cam-tile-source" id="source-${camId}" title="${esc(String(source))}">${esc(srcLabel)}</div>
                </div>
            </div>
            <div style="display:flex;align-items:center;gap:8px;">
                <div class="cam-tile-badges">
                    <span class="badge badge-fps" id="fps-${camId}">-- FPS</span>
                </div>
                <div class="cam-tile-actions">
                    <button class="cam-action-btn edit" id="editbtn-${camId}" title="Modifier la source">
                        <svg viewBox="0 0 12 12" fill="none">
                            <path d="M8.5 1.5L10.5 3.5L4 10H2V8L8.5 1.5Z"
                                stroke="currentColor" stroke-width="1.3"
                                stroke-linecap="round" stroke-linejoin="round"/>
                        </svg>
                    </button>
                    <button class="cam-action-btn expand" id="expandbtn-${camId}" title="Vue plein écran">
                        <svg viewBox="0 0 16 16" fill="none">
                            <path d="M2 6V2h4M10 2h4v4M14 10v4h-4M6 14H2v-4"
                                stroke="currentColor" stroke-width="1.5"
                                stroke-linecap="round" stroke-linejoin="round"/>
                        </svg>
                    </button>
                    <button class="cam-action-btn remove" title="Supprimer">
                        <svg viewBox="0 0 12 12" fill="none">
                            <path d="M2 2l8 8M10 2l-8 8" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
                        </svg>
                    </button>
                </div>
            </div>
        </div>

        <div class="cam-video-area" id="area-${camId}">
            ${_inactiveHTML()}
            <div class="expand-hint">
                <svg viewBox="0 0 24 24" fill="none">
                    <path d="M3 9V3h6M15 3h6v6M21 15v6h-6M9 21H3v-6"
                        stroke="currentColor" stroke-width="2"
                        stroke-linecap="round" stroke-linejoin="round"/>
                </svg>
                <span>VUE PLEIN ECRAN</span>
            </div>
        </div>

        <div class="cam-tile-footer">
            <div class="cam-footer-left">
                <button class="cam-start-btn" id="startbtn-${camId}">
                    <svg viewBox="0 0 12 12" fill="none">
                        <polygon points="2,1 11,6 2,11" fill="currentColor"/>
                    </svg>
                    Démarrer
                </button>
                <button class="cam-snap-btn" id="snapbtn-${camId}" disabled title="Capture">
                    <svg viewBox="0 0 16 16" fill="none">
                        <rect x="2" y="4" width="12" height="9" rx="1.5" stroke="currentColor" stroke-width="1.5"/>
                        <circle cx="8" cy="8.5" r="2.5" stroke="currentColor" stroke-width="1.5"/>
                        <path d="M5 4V3h6v1" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
                    </svg>
                </button>
            </div>
            <span class="cam-uptime" id="uptime-${camId}">—</span>
        </div>`;

    document.getElementById('cam-grid')?.appendChild(tile);

    tile.querySelector(`#startbtn-${camId}`)?.addEventListener('click',    onStart);
    tile.querySelector(`#snapbtn-${camId}`)?.addEventListener('click',     onSnapshot);
    tile.querySelector('.cam-action-btn.remove')?.addEventListener('click', onRemove);
    tile.querySelector(`#expandbtn-${camId}`)?.addEventListener('click',   onExpand);
    tile.querySelector(`#editbtn-${camId}`)?.addEventListener('click',     onEdit);
    tile.querySelector(`#area-${camId}`)?.addEventListener('dblclick',     onExpand);
    tile.querySelector('.expand-hint')?.addEventListener('click',          onExpand);
};

/** Affiche l'animation de chargement dans la zone vidéo. */
export const setLoading = (camId) => {
    const area = document.getElementById(`area-${camId}`);
    if (!area) return;

    // Retirer les classes de menace
    const tile = document.getElementById(`tile-${camId}`);
    if (tile) tile.classList.remove('threat-violence', 'threat-fire', 'error');

    area.innerHTML = `
        <div class="cam-loading-state" id="loading-${camId}">
            <div class="cam-loading-ring">
                <svg viewBox="0 0 40 40" fill="none">
                    <circle cx="20" cy="20" r="16" stroke="rgba(56,189,248,0.15)" stroke-width="2.5"/>
                    <circle cx="20" cy="20" r="16" stroke="var(--primary)" stroke-width="2.5"
                        stroke-linecap="round" stroke-dasharray="30 70"
                        class="cam-loading-arc"/>
                </svg>
            </div>
            <p class="cam-loading-text">Connexion en cours…</p>
        </div>`;

    // Mettre à jour le bouton
    const btn = document.getElementById(`startbtn-${camId}`);
    if (btn) {
        btn.classList.add('loading');
        btn.disabled = true;
        btn.innerHTML = `
            <svg viewBox="0 0 12 12" fill="none" class="btn-spinner">
                <circle cx="6" cy="6" r="4" stroke="currentColor" stroke-width="1.5"
                    stroke-dasharray="10 16" stroke-linecap="round"/>
            </svg>
            Démarrage…`;
    }
};

/** Passe la tuile en mode "actif" avec le flux vidéo. */
export const setActive = (camId, label) => {
    const tile = document.getElementById(`tile-${camId}`);
    if (!tile) return;
    tile.classList.add('active');

    const url  = `/video_feed?cam_id=${encodeURIComponent(camId)}&t=${Date.now()}`;
    const area = document.getElementById(`area-${camId}`);

    // Créer le conteneur avec overlay de chargement + img
    area.innerHTML = `
        <div class="cam-stream-wrapper" id="stream-wrapper-${camId}">
            <img src="${url}" alt="${esc(label)}" id="img-${camId}"
                 class="cam-stream-img cam-stream-loading"
                 onerror="window._app?.camera.onStreamError('${camId}')">
            <div class="cam-stream-overlay" id="stream-overlay-${camId}">
                <div class="cam-loading-ring cam-loading-ring--sm">
                    <svg viewBox="0 0 40 40" fill="none">
                        <circle cx="20" cy="20" r="16" stroke="rgba(56,189,248,0.15)" stroke-width="2.5"/>
                        <circle cx="20" cy="20" r="16" stroke="var(--primary)" stroke-width="2.5"
                            stroke-linecap="round" stroke-dasharray="30 70"
                            class="cam-loading-arc"/>
                    </svg>
                </div>
            </div>
        </div>
        <div class="expand-hint">
            <svg viewBox="0 0 24 24" fill="none">
                <path d="M3 9V3h6M15 3h6v6M21 15v6h-6M9 21H3v-6"
                    stroke="currentColor" stroke-width="2"
                    stroke-linecap="round" stroke-linejoin="round"/>
            </svg>
            <span>VUE PLEIN ECRAN</span>
        </div>`;

    // Quand la 1re frame arrive, retirer l'overlay
    const img     = document.getElementById(`img-${camId}`);
    const overlay = document.getElementById(`stream-overlay-${camId}`);
    if (img && overlay) {
        img.addEventListener('load', () => {
            overlay.classList.add('cam-stream-overlay--hidden');
            img.classList.remove('cam-stream-loading');
        }, { once: true });
    }

    // Relier l'expand-hint
    area.querySelector('.expand-hint')?.addEventListener('click', () => {
        import('./controller.js').then(m => m.expand?.(camId));
    });
    area.addEventListener('dblclick', () => {
        import('./controller.js').then(m => m.expand?.(camId));
    });

    // Mettre à jour le bouton démarrer → arreter
    const btn = document.getElementById(`startbtn-${camId}`);
    if (btn) {
        btn.disabled = false;
        btn.classList.remove('loading');
        btn.classList.add('stop');
        btn.innerHTML = `
            <svg viewBox="0 0 12 12" fill="none">
                <rect x="1" y="1" width="10" height="10" rx="1" fill="currentColor"/>
            </svg> Arreter`;
    }
    const snap = document.getElementById(`snapbtn-${camId}`);
    if (snap) snap.disabled = false;
};

/** Passe la tuile en mode "inactif" (en veille). */
export const setInactive = (camId) => {
    const tile = document.getElementById(`tile-${camId}`);
    if (!tile) return;
    tile.classList.remove('active', 'error', 'threat-violence', 'threat-fire');
    document.getElementById(`area-${camId}`).innerHTML = _inactiveHTML();

    // Ré-attacher le expand-hint
    const area = document.getElementById(`area-${camId}`);
    area?.querySelector('.expand-hint')?.addEventListener('click', () => {
        import('./controller.js').then(m => m.expand?.(camId));
    });

    const btn = document.getElementById(`startbtn-${camId}`);
    if (btn) {
        btn.disabled  = false;
        btn.classList.remove('stop', 'loading');
        btn.innerHTML = `
            <svg viewBox="0 0 12 12" fill="none">
                <polygon points="2,1 11,6 2,11" fill="currentColor"/>
            </svg> Démarrer`;
    }
    const snap = document.getElementById(`snapbtn-${camId}`);
    if (snap) snap.disabled = true;

    const fps    = document.getElementById(`fps-${camId}`);
    if (fps)    fps.textContent    = '-- FPS';
    const uptime = document.getElementById(`uptime-${camId}`);
    if (uptime) uptime.textContent = '—';
};

/** Met à jour les badges et l'uptime dans l'en-tete de la tuile. */
export const updateStats = (camId, fps, threats, startedAt) => {
    const fpsEl = document.getElementById(`fps-${camId}`);
    if (fpsEl) fpsEl.textContent = `${(fps || 0).toFixed(1)} FPS`;

    const uptimeEl = document.getElementById(`uptime-${camId}`);
    if (uptimeEl && startedAt)
        uptimeEl.textContent = formatUptime(Math.floor((Date.now() - startedAt) / 1000));

    const tile = document.getElementById(`tile-${camId}`);
    if (tile) {
        tile.classList.remove('threat-violence', 'threat-fire');
        if (threats?.fire)     tile.classList.add('threat-fire');
        if (threats?.violence) tile.classList.add('threat-violence');
    }
};

/** Met à jour le nom et la source affichés dans l'en-tete de la tuile. */
export const updateMeta = (camId, label, source, sourceType) => {
    const nameEl = document.getElementById(`name-${camId}`);
    const srcEl  = document.getElementById(`source-${camId}`);
    const srcLabel = sourceType === 'index' ? `Indice ${source}` : source;
    if (nameEl) nameEl.textContent = label;
    if (srcEl) {
        srcEl.textContent = srcLabel;
        srcEl.title       = String(source);
    }
};

/** Marque la tuile en erreur de flux. */
export const setError = (camId) => {
    document.getElementById(`tile-${camId}`)?.classList.add('error');
    // Retirer l'overlay de chargement si présent
    const overlay = document.getElementById(`stream-overlay-${camId}`);
    if (overlay) overlay.classList.add('cam-stream-overlay--hidden');
};

/** Supprime la tuile du DOM. */
export const remove = (camId) => {
    document.getElementById(`tile-${camId}`)?.remove();
};

// ── Helpers internes ──────────────────────────────────────────────────────
const _inactiveHTML = () => `
    <div class="cam-video-inactive">
        <svg viewBox="0 0 24 24" fill="none">
            <rect x="2" y="5" width="20" height="14" rx="2" stroke="currentColor" stroke-width="1.5"/>
            <circle cx="12" cy="12" r="3" stroke="currentColor" stroke-width="1.5"/>
        </svg>
        <p>EN VEILLE</p>
    </div>
    <div class="expand-hint">
        <svg viewBox="0 0 24 24" fill="none">
            <path d="M3 9V3h6M15 3h6v6M21 15v6h-6M9 21H3v-6"
                stroke="currentColor" stroke-width="2"
                stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
        <span>VUE PLEIN ECRAN</span>
    </div>`;