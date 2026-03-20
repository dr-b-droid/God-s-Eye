/**
 * notifications/telegram.js
 * Panneau de configuration et de test du bot Telegram.
 * Gère : chargement config, sauvegarde, test de connexion, indicateur de statut.
 */

import * as Toast from '../ui/toast.js';

const API_BASE = '/api/notifications';

// ── Init du panneau ────────────────────────────────────────────────────────
export const init = () => {
    document.getElementById('btn-save-telegram')
        ?.addEventListener('click', save);

    document.getElementById('btn-test-telegram')
        ?.addEventListener('click', test);

    document.getElementById('tg-enabled')
        ?.addEventListener('change', _onToggle);
};

// ── Chargement depuis le backend ───────────────────────────────────────────
export const load = async () => {
    try {
        const data = await fetch(`${API_BASE}/config`).then(r => r.json());
        _fill(data.telegram ?? {});
    } catch (_) {
        console.warn('[Telegram] Impossible de charger la config.');
    }
};

// ── Sauvegarde ─────────────────────────────────────────────────────────────
export const save = async () => {
    const cfg = _read();
    try {
        const res = await fetch(`${API_BASE}/config`, {
            method:  'POST',
            headers: { 'Content-Type': 'application/json' },
            body:    JSON.stringify({ telegram: cfg }),
        }).then(r => r.json());

        if (res.success) {
            Toast.show('Telegram', 'Configuration sauvegardée', 'success');
            _updateStatusBadge(cfg.enabled);
        } else {
            Toast.show('Erreur', res.message || 'Sauvegarde impossible', 'error');
        }
    } catch (_) {
        Toast.show('Erreur', 'Backend inaccessible', 'error');
    }
};

// ── Test de connexion ──────────────────────────────────────────────────────
export const test = async () => {
    const btn = document.getElementById('btn-test-telegram');
    if (btn) { btn.disabled = true; btn.textContent = 'Envoi…'; }

    const { token, chat_id } = _read();

    try {
        const res = await fetch(`${API_BASE}/test/telegram`, {
            method:  'POST',
            headers: { 'Content-Type': 'application/json' },
            body:    JSON.stringify({ token, chat_id }),
        }).then(r => r.json());

        if (res.success) {
            Toast.show(' Test réussi', res.message, 'success');
            _setTestResult(true, res.message);
        } else {
            Toast.show('❌ Test échoué', res.message, 'error');
            _setTestResult(false, res.message);
        }
    } catch (_) {
        Toast.show('Erreur', 'Backend inaccessible', 'error');
        _setTestResult(false, 'Backend inaccessible');
    } finally {
        if (btn) { btn.disabled = false; btn.textContent = 'Tester la connexion'; }
    }
};

// ── Helpers DOM ────────────────────────────────────────────────────────────
const _fill = (tg) => {
    _setVal('tg-enabled',          !!tg.enabled,          'check');
    _setVal('tg-token',            tg.token          ?? '', 'text');
    _setVal('tg-chat-id',          tg.chat_id        ?? '', 'text');
    _setVal('tg-send-snapshot',    tg.send_snapshot  ?? true,  'check');
    _setVal('tg-send-video',       tg.send_video     ?? true,  'check');
    _setVal('tg-notify-violence',  tg.notify_violence ?? true, 'check');
    _setVal('tg-notify-fire',      tg.notify_fire     ?? true, 'check');
    _updateStatusBadge(!!tg.enabled);
    _updateFieldsState(!!tg.enabled);
};

const _read = () => ({
    enabled:         !!document.getElementById('tg-enabled')?.checked,
    token:           document.getElementById('tg-token')?.value.trim()   ?? '',
    chat_id:         document.getElementById('tg-chat-id')?.value.trim() ?? '',
    send_snapshot:   !!document.getElementById('tg-send-snapshot')?.checked,
    send_video:      !!document.getElementById('tg-send-video')?.checked,
    notify_violence: !!document.getElementById('tg-notify-violence')?.checked,
    notify_fire:     !!document.getElementById('tg-notify-fire')?.checked,
});

const _setVal = (id, val, type) => {
    const el = document.getElementById(id);
    if (!el) return;
    if (type === 'check') el.checked = val;
    else el.value = val;
};

const _onToggle = (e) => {
    _updateFieldsState(e.target.checked);
};

const _updateFieldsState = (enabled) => {
    const fields = ['tg-token','tg-chat-id','tg-send-snapshot','tg-send-video',
                    'tg-notify-violence','tg-notify-fire','btn-test-telegram'];
    fields.forEach(id => {
        const el = document.getElementById(id);
        if (el) el.disabled = !enabled;
    });
};

const _updateStatusBadge = (enabled) => {
    const badge = document.getElementById('tg-status-badge');
    if (!badge) return;
    badge.textContent = enabled ? 'ACTIF' : 'INACTIF';
    badge.className   = `notif-status-badge ${enabled ? 'active' : 'inactive'}`;
};

const _setTestResult = (ok, msg) => {
    const el = document.getElementById('tg-test-result');
    if (!el) return;
    el.textContent  = msg;
    el.className    = `notif-test-result ${ok ? 'ok' : 'fail'}`;
    el.style.display = 'block';
    setTimeout(() => { el.style.display = 'none'; }, 6000);
};
