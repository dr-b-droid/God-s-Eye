/**
 * ui/modal.js
 * Modal "Ajouter une caméra" — gestion ouverture / fermeture / validation.
 */

/**
 * Initialise le modal.
 * @param {Function} onConfirm  Appelé avec { label, source, sourceType } à la validation.
 */
export const init = (onConfirm) => {
    const overlay = document.getElementById('modal-overlay');
    if (!overlay) return;

    // Fermeture
    const close = () => overlay.classList.remove('open');
    document.getElementById('modal-close')?.addEventListener('click', close);
    document.getElementById('btn-modal-cancel')?.addEventListener('click', close);
    overlay.addEventListener('click', e => { if (e.target === overlay) close(); });

    // Onglets source (Locale / Réseau)
    document.querySelectorAll('.source-tab').forEach(tab => {
        tab.addEventListener('click', () => {
            document.querySelectorAll('.source-tab').forEach(t => t.classList.remove('active'));
            document.querySelectorAll('.source-panel').forEach(p => p.classList.remove('active'));
            tab.classList.add('active');
            document.getElementById(`source-${tab.dataset.source}-panel`)?.classList.add('active');
        });
    });

    // Confirmation
    document.getElementById('btn-modal-confirm')?.addEventListener('click', () => {
        const result = _readForm();
        if (!result) return;
        onConfirm(result);
        close();
    });
};

export const open = () => {
    document.getElementById('cam-label').value = '';
    document.getElementById('cam-index').value = '0';
    document.getElementById('cam-url').value   = '';
    document.getElementById('modal-overlay')?.classList.add('open');
    setTimeout(() => document.getElementById('cam-label')?.focus(), 80);
};

// ── Lecture du formulaire ──────────────────────────────────────────────────
const _readForm = () => {
    const activeTab = document.querySelector('.source-tab.active')?.dataset.source ?? 'index';
    const label     = document.getElementById('cam-label')?.value.trim() ?? '';

    if (activeTab === 'index') {
        const source = parseInt(document.getElementById('cam-index')?.value) || 0;
        return { label, source, sourceType: 'index' };
    } else {
        const source = document.getElementById('cam-url')?.value.trim() ?? '';
        if (!source) { alert('URL requise'); return null; }
        return { label, source, sourceType: 'url' };
    }
};
