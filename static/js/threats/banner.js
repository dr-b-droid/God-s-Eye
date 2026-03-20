/**
 * threats/banner.js
 * Bannière d'alerte en haut de l'écran — file d'attente FIFO,
 * une bannière s'auto-ferme après 7 s puis la suivante s'affiche.
 */

import { playBeep } from '../core/utils.js';
import * as Toast   from '../ui/toast.js';

const _CONFIGS = {
    violence: {
        title:    'VIOLENCE DETECTEE',
        iconHTML: `<svg viewBox="0 0 24 24" fill="none">
            <path d="M12 2L2 21h20L12 2z" stroke="currentColor" stroke-width="2"
                  stroke-linejoin="round" fill="rgba(239,68,68,0.15)"/>
            <path d="M12 9v5M12 17h.01" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
        </svg>`,
        sound:     () => playBeep(880, 'square', 0.45),
        toastType: 'error',
    },
    fire: {
        title:    'FEU / FUMEE DETECTE',
        iconHTML: `<svg viewBox="0 0 24 24" fill="none">
            <path d="M12 2C12 2 17 8 17 13C17 16.3 14.5 19 12 19C9.5 19 7 16.3 7 13C7 8 12 2 12 2Z"
                  stroke="currentColor" stroke-width="1.8"/>
            <path d="M12 22C16.4 22 20 18.4 20 14C20 11 18 8.5 16 7C15.5 10 13.5 12 12 12
                     C10.5 12 8.5 10 8 7C6 8.5 4 11 4 14C4 18.4 7.6 22 12 22Z"
                  stroke="currentColor" stroke-width="1.8"/>
        </svg>`,
        sound:     () => playBeep(660, 'sawtooth', 0.5),
        toastType: 'warning',
    },
};

let _queue   = [];
let _active  = false;
let _timeout = null;

export const enqueue = (alert) => {
    _queue.push(alert);
    if (!_active) _showNext();
};

export const close = () => {
    document.getElementById('threat-banner')?.classList.remove('show');
    clearTimeout(_timeout);
    _active = false;
    _queue  = [];
};

const _showNext = () => {
    if (!_queue.length) { _active = false; return; }
    _active = true;
    _display(_queue.shift());
};

const _display = (alert) => {
    const banner  = document.getElementById('threat-banner');
    const inner   = document.getElementById('threat-banner-inner');
    const iconEl  = document.getElementById('threat-banner-icon');
    const titleEl = document.getElementById('threat-banner-title');
    const camEl   = document.getElementById('threat-banner-cam');
    const timeEl  = document.getElementById('threat-banner-time');
    const detsEl  = document.getElementById('threat-banner-dets');
    if (!banner) return;

    const cfg = _CONFIGS[alert.type] ?? _CONFIGS.violence;

    inner.className       = `threat-banner-inner type-${alert.type}`;
    iconEl.innerHTML      = cfg.iconHTML;
    titleEl.textContent   = cfg.title;
    if (camEl)  camEl.textContent  = alert.cam_id;
    if (timeEl) timeEl.textContent = new Date(alert.timestamp).toLocaleTimeString('fr-FR');
    if (detsEl) detsEl.textContent =
        Object.entries(alert.detections || {}).map(([k, v]) => `${k} ×${v}`).join('  ·  ') || '—';

    banner.classList.add('show');
    clearTimeout(_timeout);
    _timeout = setTimeout(() => {
        banner.classList.remove('show');
        setTimeout(_showNext, 400);
    }, 7000);

    cfg.sound();
    const label = _CONFIGS[alert.type]?.title ?? 'Menace détectée';
    Toast.show(` ${label}`,
        `CAM ${alert.cam_id} · ${new Date(alert.timestamp).toLocaleTimeString('fr-FR')}`,
        cfg.toastType);
};

// Bouton fermer de la bannière
document.addEventListener('DOMContentLoaded', () => {
    document.getElementById('threat-banner-close')?.addEventListener('click', () => {
        document.getElementById('threat-banner')?.classList.remove('show');
        clearTimeout(_timeout);
        setTimeout(_showNext, 400);
    });
});
