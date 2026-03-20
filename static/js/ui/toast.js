/**
 * ui/toast.js
 * Système de notifications toast — indépendant de tout autre module.
 */

import { esc } from '../core/utils.js';

const ICONS = {
    success: '<path d="M2 7l4 4 8-8" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>',
    error:   '<path d="M4 4l8 8M12 4l-8 8" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>',
    warning: '<path d="M8 2L1 14h14L8 2z" stroke="currentColor" stroke-width="1.4" stroke-linejoin="round"/><path d="M8 6v4M8 11.5h.01" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/>',
    info:    '<circle cx="8" cy="8" r="7" stroke="currentColor" stroke-width="1.5"/><path d="M8 5v3.5M8 10.5h.01" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>',
};

/**
 * Affiche un toast pendant ~3,4 s puis le retire.
 * @param {string} title
 * @param {string} message
 * @param {'success'|'error'|'warning'|'info'} type
 */
export const show = (title, message, type = 'info') => {
    const container = document.getElementById('toast-container');
    if (!container) return;

    const el = document.createElement('div');
    el.className = `toast ${type}`;
    el.innerHTML = `
        <svg class="toast-icon" viewBox="0 0 16 16" fill="none">
            ${ICONS[type] ?? ICONS.info}
        </svg>
        <div class="toast-content">
            <div class="toast-title">${esc(title)}</div>
            <div class="toast-message">${esc(message)}</div>
        </div>`;

    container.appendChild(el);

    setTimeout(() => {
        el.style.animation = 'slideOutRight 0.22s ease-out forwards';
        setTimeout(() => el.remove(), 240);
    }, 3400);
};
