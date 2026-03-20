/**
 * ui/nav.js
 * Navigation par onglets, horloge système et badge des menaces dans la nav.
 */

export const init = ({ onTabChange } = {}) => {
    _initTabs(onTabChange);
    _initClock();
};

// ── Onglets ────────────────────────────────────────────────────────────────
const _initTabs = (onTabChange) => {
    document.querySelectorAll('.nav-link').forEach(btn => {
        btn.addEventListener('click', () => {
            document.querySelectorAll('.nav-link').forEach(b => b.classList.remove('active'));
            document.querySelectorAll('.tab-content').forEach(t => t.classList.remove('active'));
            btn.classList.add('active');
            const tabEl = document.getElementById(`tab-${btn.dataset.tab}`);
            if (tabEl) tabEl.classList.add('active');
            onTabChange?.(btn.dataset.tab);
        });
    });
};

// ── Horloge ────────────────────────────────────────────────────────────────
const _initClock = () => {
    const el   = document.getElementById('sys-clock');
    if (!el) return;
    const tick = () => {
        el.textContent = new Date().toLocaleTimeString('fr-FR', { hour12: false });
    };
    tick();
    setInterval(tick, 1000);
};

// ── Badge menaces (nav) ────────────────────────────────────────────────────
export const updateThreatBadge = (total) => {
    const badge = document.getElementById('threats-nav-badge');
    if (!badge) return;
    badge.textContent    = total;
    badge.style.display  = total > 0 ? 'inline-flex' : 'none';
};

// ── Badge statut système ───────────────────────────────────────────────────
export const updateSystemStatus = (anyRunning) => {
    const badge = document.getElementById('sys-status-badge');
    const text  = document.getElementById('sys-status-text');
    badge?.classList.toggle('running', anyRunning);
    if (text) text.textContent = anyRunning ? 'SURVEILLANCE' : 'STANDBY';
};
