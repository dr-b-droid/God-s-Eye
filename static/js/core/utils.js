/**
 * core/utils.js
 * Petits utilitaires partagés par tous les modules.
 */

/** Echappe les caractères HTML dangereux pour les injections de chaînes. */
export const esc = (str) =>
    String(str)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;');

/**
 * Formate une durée en secondes → "HH:MM:SS".
 * @param {number} totalSec
 */
export const formatUptime = (totalSec) => {
    const h = Math.floor(totalSec / 3600);
    const m = Math.floor((totalSec % 3600) / 60);
    const s = totalSec % 60;
    return [h, m, s].map(v => String(v).padStart(2, '0')).join(':');
};

/**
 * Joue un bip synthétique via l'API Web Audio.
 * @param {number} freq      Fréquence de base (Hz)
 * @param {string} type      Type d'oscillateur ('square' | 'sawtooth' | 'sine')
 * @param {number} duration  Durée totale (secondes)
 */
export const playBeep = (freq, type, duration) => {
    try {
        const ctx  = new (window.AudioContext || window.webkitAudioContext)();
        const osc  = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.type = type;
        osc.frequency.setValueAtTime(freq,           ctx.currentTime);
        osc.frequency.setValueAtTime(freq * 0.6,     ctx.currentTime + duration * 0.4);
        osc.frequency.setValueAtTime(freq,           ctx.currentTime + duration * 0.7);
        gain.gain.setValueAtTime(0.22,               ctx.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + duration);
        osc.start(ctx.currentTime);
        osc.stop(ctx.currentTime + duration);
    } catch (_) { /* AudioContext non disponible */ }
};

/**
 * Déclenche le téléchargement d'un snapshot depuis un élément <img>.
 * @param {string} camId
 */
export const downloadSnapshot = (camId) => {
    const img = document.getElementById(`img-${camId}`);
    if (!img) return false;
    const canvas = document.createElement('canvas');
    canvas.width  = img.naturalWidth  || 640;
    canvas.height = img.naturalHeight || 480;
    canvas.getContext('2d').drawImage(img, 0, 0);
    canvas.toBlob(blob => {
        const url = URL.createObjectURL(blob);
        Object.assign(document.createElement('a'), {
            href: url,
            download: `capture_${camId}_${Date.now()}.jpg`,
        }).click();
        URL.revokeObjectURL(url);
    }, 'image/jpeg', 0.95);
    return true;
};
