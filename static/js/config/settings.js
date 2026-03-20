/**
 * config/settings.js
 * Panneau Configuration — chargement, sauvegarde des paramètres YOLO et caméra.
 */

import { fetchConfig, saveConfig } from '../core/api.js';
import * as Toast                  from '../ui/toast.js';

export const init = () => {
    // Slider seuil de confiance
    const confSlider = document.getElementById('conf-threshold');
    confSlider?.addEventListener('input', () => {
        const el = document.getElementById('conf-value');
        if (el) el.textContent = parseFloat(confSlider.value).toFixed(2);
    });

    // Slider infer_every
    const inferEvery = document.getElementById('infer-every');
    inferEvery?.addEventListener('input', () => {
        const el = document.getElementById('infer-every-value');
        if (el) el.textContent = inferEvery.value;
    });

    document.getElementById('btn-save-config')?.addEventListener('click',  save);
    document.getElementById('btn-reset-config')?.addEventListener('click', load);
};

export const load = async () => {
    try {
        const { config } = await fetchConfig();
        _fill(config);
    } catch (_) {}
};

export const save = async () => {
    try {
        const cfg = _read();
        const data = await saveConfig(cfg);
        Toast.show(
            data.success ? 'Configuration' : 'Erreur',
            data.success ? 'Enregistrée avec succès' : (data.message || 'Erreur'),
            data.success ? 'success' : 'error',
        );
    } catch (_) { Toast.show('Erreur', 'Backend inaccessible', 'error'); }
};

// ── Helpers privés ─────────────────────────────────────────────────────────
const _fill = (cfg) => {
    const set = (id, val) => { const el = document.getElementById(id); if (el) el.value = val; };
    const setText = (id, val) => { const el = document.getElementById(id); if (el) el.textContent = val; };
    const setCheck = (id, val) => { const el = document.getElementById(id); if (el) el.checked = val; };

    set('conf-threshold', cfg.conf_threshold);
    setText('conf-value', parseFloat(cfg.conf_threshold).toFixed(2));
    setCheck('enable-tracking', cfg.enable_tracking);
    set('resolution', `${cfg.resolution[0]},${cfg.resolution[1]}`);
    set('fps-limit', cfg.fps_limit ?? 30);
    set('infer-size', cfg.infer_size ?? 320);
    set('infer-every', cfg.infer_every ?? 2);
    setText('infer-every-value', cfg.infer_every ?? 2);
};

const _read = () => ({
    conf_threshold:  parseFloat(document.getElementById('conf-threshold')?.value ?? 0.35),
    enable_tracking: document.getElementById('enable-tracking')?.checked ?? false,
    resolution:      (document.getElementById('resolution')?.value ?? '640,480').split(',').map(Number),
    fps_limit:       parseInt(document.getElementById('fps-limit')?.value ?? 30),
    infer_size:      parseInt(document.getElementById('infer-size')?.value ?? 320),
    infer_every:     parseInt(document.getElementById('infer-every')?.value ?? 2),
});
