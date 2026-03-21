/**
 * ui/modal.js
 * Modal "Ajouter / Modifier une caméra" — gestion ouverture / fermeture / validation.
 */

let _editMode    = false;
let _editCamId   = null;
let _onConfirmCb = null;

/**
 * Initialise le modal.
 * @param {Function} onConfirm  Appelé avec { label, source, sourceType } à la validation.
 */
export const init = (onConfirm) => {
    _onConfirmCb = onConfirm;

    const overlay = document.getElementById('modal-overlay');
    if (!overlay) return;

    // Fermeture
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

        if (_editMode && _editCamId) {
            // Mode édition : appeler le callback stocké dans openEdit
            _editConfirmCb?.(result);
        } else {
            _onConfirmCb?.(result);
        }
        close();
    });
};

/** Ouvre le modal en mode ajout. */
export const open = () => {
    _editMode  = false;
    _editCamId = null;

    // Réinitialiser le titre
    const title = document.getElementById('modal-title');
    if (title) title.textContent = 'Ajouter une Caméra';

    const confirmBtn = document.getElementById('btn-modal-confirm');
    if (confirmBtn) confirmBtn.innerHTML = `
        <svg viewBox="0 0 16 16" fill="none">
            <path d="M2 8l4 4 8-8" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
        Ajouter`;

    // Vider les champs
    document.getElementById('cam-label').value = '';
    document.getElementById('cam-index').value = '0';
    document.getElementById('cam-url').value   = '';

    // Reset sur l'onglet "index"
    _setTab('index');

    document.getElementById('modal-overlay')?.classList.add('open');
    setTimeout(() => document.getElementById('cam-label')?.focus(), 80);
};

let _editConfirmCb = null;

/**
 * Ouvre le modal en mode édition, pré-rempli avec les métadonnées existantes.
 * @param {object}   meta       { camId, label, source, sourceType }
 * @param {Function} onConfirm  Appelé avec { label, source, sourceType } à la validation.
 */
export const openEdit = (meta, onConfirm) => {
    _editMode      = true;
    _editCamId     = meta.camId;
    _editConfirmCb = onConfirm;

    // Changer le titre
    const title = document.getElementById('modal-title');
    if (title) title.textContent = `Modifier — ${meta.camId}`;

    const confirmBtn = document.getElementById('btn-modal-confirm');
    if (confirmBtn) confirmBtn.innerHTML = `
        <svg viewBox="0 0 16 16" fill="none">
            <path d="M13 2L5 10M2 14l3-1-2-2 1-3" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
        Appliquer`;

    // Pré-remplir les champs
    const labelEl = document.getElementById('cam-label');
    if (labelEl) labelEl.value = meta.label || '';

    if (meta.sourceType === 'index') {
        _setTab('index');
        const indexEl = document.getElementById('cam-index');
        if (indexEl) indexEl.value = meta.source ?? 0;
    } else {
        _setTab('url');
        const urlEl = document.getElementById('cam-url');
        if (urlEl) urlEl.value = meta.source || '';
    }

    // Badge d'info si la caméra est en cours d'exécution
    _setEditBadge(meta);

    document.getElementById('modal-overlay')?.classList.add('open');
    setTimeout(() => document.getElementById('cam-label')?.focus(), 80);
};

/** Ferme le modal. */
export const close = () => {
    document.getElementById('modal-overlay')?.classList.remove('open');
    _removeEditBadge();
    _editMode      = false;
    _editCamId     = null;
    _editConfirmCb = null;
};

// ── Helpers DOM ────────────────────────────────────────────────────────────
const _setTab = (tabName) => {
    document.querySelectorAll('.source-tab').forEach(t => {
        t.classList.toggle('active', t.dataset.source === tabName);
    });
    document.querySelectorAll('.source-panel').forEach(p => {
        p.classList.remove('active');
    });
    document.getElementById(`source-${tabName}-panel`)?.classList.add('active');
};

const _setEditBadge = (meta) => {
    _removeEditBadge();
    if (!meta.running) return;

    const body = document.querySelector('.modal-body');
    if (!body) return;

    const badge = document.createElement('div');
    badge.id    = 'modal-edit-badge';
    badge.className = 'modal-edit-badge';
    badge.innerHTML = `
        <svg viewBox="0 0 14 14" fill="none">
            <circle cx="7" cy="7" r="6" stroke="currentColor" stroke-width="1.3"/>
            <path d="M7 4v3.5M7 9.5h.01" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"/>
        </svg>
        La caméra sera redémarrée automatiquement après modification.`;
    body.insertBefore(badge, body.firstChild);
};

const _removeEditBadge = () => {
    document.getElementById('modal-edit-badge')?.remove();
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