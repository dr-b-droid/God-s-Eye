/**
 * threats/panel.js
 * Rendu du panneau "Historique des Menaces" dans l'onglet Analytiques.
 */

import { esc } from '../core/utils.js';

const _LABELS = {
    violence: 'VIOLENCE',
    fire:     'INCENDIE / FUMEE',
};

/**
 * Re-rend la liste filtrée des alertes.
 * @param {Array}  alerts  Tableau complet des alertes.
 * @param {string} filter  'all' | 'violence' | 'fire'
 */
export const render = (alerts, filter = 'all') => {
    const container = document.getElementById('threats-alerts-list');
    if (!container) return;

    const filtered = filter === 'all' ? alerts : alerts.filter(a => a.type === filter);

    if (!filtered.length) {
        container.innerHTML = '<div class="log-empty">Aucune alerte détectée.</div>';
        return;
    }

    container.innerHTML = filtered.map(_cardHTML).join('');
};

// ── Carte individuelle ─────────────────────────────────────────────────────
const _cardHTML = (a) => {
    const typeLabel = _LABELS[a.type] ?? a.type.toUpperCase();
    const dets      = Object.entries(a.detections || {})
        .map(([k, v]) => `${esc(k)} ×${v}`).join(' · ') || '—';

    const snapHtml = a.snapshot
        ? `<div class="threat-media-block">
               <div class="threat-media-label">
                   <svg viewBox="0 0 14 14" fill="none">
                       <rect x="1" y="2" width="12" height="10" rx="1" stroke="currentColor" stroke-width="1.3"/>
                       <circle cx="7" cy="7" r="2.5" stroke="currentColor" stroke-width="1.3"/>
                   </svg>
                   Capture d'écran
               </div>
               <img class="threat-snap" src="${esc(a.snapshot)}" alt="Snapshot"
                    onclick="window.open('${esc(a.snapshot)}','_blank')">
           </div>`
        : '';

    const videoHtml = a.video
        ? `<div class="threat-media-block">
               <div class="threat-media-label">
                   <svg viewBox="0 0 14 14" fill="none">
                       <polygon points="2,1 13,7 2,13" fill="currentColor"/>
                   </svg>
                   Séquence vidéo
               </div>
               <video class="threat-video" src="${esc(a.video)}" controls muted playsinline></video>
           </div>`
        : `<div class="threat-media-block">
               <div class="threat-media-label">
                   <svg viewBox="0 0 14 14" fill="none">
                       <polygon points="2,1 13,7 2,13" fill="currentColor"/>
                   </svg>
                   Séquence vidéo
               </div>
               <div class="threat-video-pending">
                   <svg viewBox="0 0 24 24" fill="none">
                       <circle cx="12" cy="12" r="10" stroke="currentColor" stroke-width="1.5"/>
                       <path d="M12 6v6l4 2" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
                   </svg>
                   Enregistrement en cours…
               </div>
           </div>`;

    return `
        <div class="threat-alert-card type-${esc(a.type)}">
            <div class="threat-alert-header">
                <span class="threat-alert-type-badge">${typeLabel}</span>
                <span class="threat-alert-cam">${esc(a.cam_id)}</span>
                <span class="threat-alert-time">${new Date(a.timestamp).toLocaleString('fr-FR')}</span>
                <span class="threat-alert-dets">${dets}</span>
            </div>
            <div class="threat-alert-media">
                ${snapHtml}
                ${videoHtml}
            </div>
        </div>`;
};
