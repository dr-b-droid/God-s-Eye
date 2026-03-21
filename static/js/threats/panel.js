/**
 * threats/panel.js
 * Rendu du panneau "Historique des Menaces" dans l'onglet Analytiques.
 * Cards redessinées, grille responsive adaptative.
 */

import { esc } from '../core/utils.js';

const _META = {
    violence: {
        label:    'VIOLENCE',
        icon: `<svg viewBox="0 0 16 16" fill="none">
            <path d="M8 2L2 14h12L8 2z" stroke="currentColor" stroke-width="1.5"
                  stroke-linejoin="round" fill="rgba(239,68,68,0.15)"/>
            <path d="M8 6.5v3M8 11.5h.01" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
        </svg>`,
    },
    fire: {
        label:    'INCENDIE / FUMÉE',
        icon: `<svg viewBox="0 0 16 16" fill="none">
            <path d="M8 1C8 1 11 5 11 8C11 10.2 9 12 8 12C7 12 5 10.2 5 8C5 5 8 1 8 1Z"
                  stroke="currentColor" stroke-width="1.3"/>
            <path d="M8 15C10.8 15 13 12.8 13 10C13 8 11.5 6.5 10.5 5.5C10 7.5 9 9 8 9C7 9 6 7.5 5.5 5.5C4.5 6.5 3 8 3 10C3 12.8 5.2 15 8 15Z"
                  stroke="currentColor" stroke-width="1.3"/>
        </svg>`,
    },
};

/**
 * Re-rend la liste filtrée des alertes dans une grille adaptative.
 */
export const render = (alerts, filter = 'all') => {
    const container = document.getElementById('threats-alerts-list');
    if (!container) return;

    const filtered = filter === 'all' ? alerts : alerts.filter(a => a.type === filter);

    if (!filtered.length) {
        container.innerHTML = `
            <div class="alerts-empty">
                <svg viewBox="0 0 48 48" fill="none">
                    <circle cx="24" cy="24" r="20" stroke="currentColor" stroke-width="1.5"/>
                    <path d="M24 14v12M24 32h.01" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
                </svg>
                <p>Aucune alerte détectée</p>
            </div>`;
        // Adapter la grille pour l'état vide
        container.dataset.count = '0';
        return;
    }

    // Indiquer le nombre pour l'adaptation CSS
    container.dataset.count = String(filtered.length);

    container.innerHTML = filtered.map(_cardHTML).join('');
};

// ── Carte individuelle redessinée ──────────────────────────────────────────
const _cardHTML = (a) => {
    const meta     = _META[a.type] ?? { label: a.type.toUpperCase(), icon: '' };
    const dets     = Object.entries(a.detections || {})
        .map(([k, v]) => `<span class="det-chip">${esc(k)}<em>${v}</em></span>`)
        .join('') || '<span class="det-chip det-chip--empty">—</span>';

    const timeStr  = new Date(a.timestamp).toLocaleString('fr-FR', {
        day: '2-digit', month: '2-digit', year: 'numeric',
        hour: '2-digit', minute: '2-digit', second: '2-digit',
    });

    const snapHtml = a.snapshot
        ? `<div class="alert-media-block">
               <div class="alert-media-label">
                   <svg viewBox="0 0 12 12" fill="none">
                       <rect x="1" y="2" width="10" height="8" rx="1" stroke="currentColor" stroke-width="1.2"/>
                       <circle cx="6" cy="6" r="2" stroke="currentColor" stroke-width="1.2"/>
                   </svg>
                   Capture
               </div>
               <img class="alert-snap" src="${esc(a.snapshot)}" alt="Snapshot"
                    loading="lazy"
                    onclick="window.open('${esc(a.snapshot)}','_blank')">
           </div>`
        : '';

    const videoHtml = a.video
        ? `<div class="alert-media-block">
               <div class="alert-media-label">
                   <svg viewBox="0 0 12 12" fill="none">
                       <polygon points="1,1 11,6 1,11" fill="currentColor"/>
                   </svg>
                   Séquence
               </div>
               <video class="alert-video" src="${esc(a.video)}" controls muted playsinline
                      preload="none"></video>
           </div>`
        : `<div class="alert-media-block">
               <div class="alert-media-label">
                   <svg viewBox="0 0 12 12" fill="none">
                       <polygon points="1,1 11,6 1,11" fill="currentColor"/>
                   </svg>
                   Séquence
               </div>
               <div class="alert-video-pending">
                   <svg viewBox="0 0 24 24" fill="none">
                       <circle cx="12" cy="12" r="10" stroke="currentColor" stroke-width="1.5"/>
                       <path d="M12 6v6l4 2" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
                   </svg>
                   Enregistrement…
               </div>
           </div>`;

    return `
        <div class="alert-card alert-card--${esc(a.type)}">
            <div class="alert-card-accent"></div>
            <div class="alert-card-body">
                <div class="alert-card-header">
                    <div class="alert-type-badge">
                        <span class="alert-type-icon">${meta.icon}</span>
                        <span class="alert-type-label">${meta.label}</span>
                    </div>
                    <div class="alert-card-meta">
                        <span class="alert-cam-id">
                            <svg viewBox="0 0 12 12" fill="none">
                                <rect x="1" y="2" width="10" height="8" rx="1" stroke="currentColor" stroke-width="1.2"/>
                                <circle cx="6" cy="6" r="2" stroke="currentColor" stroke-width="1.2"/>
                            </svg>
                            ${esc(a.cam_id)}
                        </span>
                        <span class="alert-time">${timeStr}</span>
                    </div>
                </div>
                <div class="alert-detections">${dets}</div>
                <div class="alert-media">${snapHtml}${videoHtml}</div>
            </div>
        </div>`;
};