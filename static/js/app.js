/**
 * app.js — Point d'entrée de GOD'S EYE
 *
 * Ce fichier ne contient AUCUNE logique métier.
 * Il câble les modules entre eux et initialise les listeners globaux.
 *
 * Architecture :
 *   core/       api · state · utils
 *   ui/         toast · nav · modal · viewer
 *   camera/     tile · controller · poller
 *   threats/    banner · panel · poller
 *   config/     settings · charts
 */

import * as Nav          from './ui/nav.js';
import * as Modal        from './ui/modal.js';
import * as Viewer       from './ui/viewer.js';
import * as Camera       from './camera/controller.js';
import * as CamPoller    from './camera/poller.js';
import * as Threats      from './threats/poller.js';
import * as Panel        from './threats/panel.js';
import * as Settings     from './config/settings.js';
import * as Charts       from './config/charts.js';
import * as TelegramCfg  from './notifications/telegram.js';
import { getState, setState } from './core/state.js';
import { downloadSnapshot }   from './core/utils.js';

// ── Initialisation ─────────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', async () => {

    // Expose le controller caméra pour les onerror inline des <img>
    window._app = { camera: Camera };

    // Navigation + horloge
    Nav.init({
        onTabChange: (tab) => { if (tab === 'stats') Charts.refresh(); },
    });

    // Visionneuse plein écran
    Viewer.init();

    // Modal ajout caméra
    Modal.init((formData) => Camera.add(formData));
    document.getElementById('btn-add-camera')?.addEventListener('click', Modal.open);

    // Toolbar
    document.getElementById('btn-stop-all')
        ?.addEventListener('click', Camera.stopAll);
    document.getElementById('btn-grid-fs')
        ?.addEventListener('click', _toggleFullscreen);
    document.getElementById('btn-exit-fs')
        ?.addEventListener('click', _toggleFullscreen);
    document.getElementById('btn-refresh-stats')
        ?.addEventListener('click', Charts.refresh);

    // Layouts de grille
    document.querySelectorAll('.layout-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            document.querySelectorAll('.layout-btn').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            const grid = document.getElementById('cam-grid');
            if (grid) grid.className = `cam-grid layout-${btn.dataset.layout}`;
        });
    });

    // Filtres du panneau menaces
    document.querySelectorAll('.threat-filter-btn').forEach(btn => {
        btn.addEventListener('click', _onFilterClick);
    });

    // Boutons "Effacer" les alertes
    document.getElementById('btn-clear-threats')
        ?.addEventListener('click', _onClearThreats);
    document.getElementById('btn-clear-all-threats')
        ?.addEventListener('click', () => Threats.clear(null));

    // Configuration YOLO + caméra
    Settings.init();
    await Settings.load();

    // Notifications Telegram
    TelegramCfg.init();
    await TelegramCfg.load();

    // Charts (initialisés APRÈS que Chart.js est chargé via CDN)
    Charts.init();

    // Démarrer les pollings
    CamPoller.start(({ avgFps }) => {
        const el = document.getElementById('kpi-fps');
        if (el) el.textContent = avgFps.toFixed(1);
    });
    Threats.start();

    // Charger les caméras persistées
    await Camera.loadSaved();

    // Raccourcis clavier
    document.addEventListener('keydown', _onKeyDown);
});

// ── Filtres menaces (handler nommé = pas d'async dans forEach) ─────────────
const _onFilterClick = (e) => {
    const btn = e.currentTarget;
    document.querySelectorAll('.threat-filter-btn').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    const filter = btn.dataset.filter;
    setState({ activeFilter: filter });
    const { threatAlerts } = getState();
    Panel.render(threatAlerts, filter);
};

const _onClearThreats = () => {
    const { activeFilter } = getState();
    Threats.clear(activeFilter === 'all' ? null : activeFilter);
};

// ── Plein écran grille ─────────────────────────────────────────────────────
let _fullscreen = false;

const _toggleFullscreen = () => {
    _fullscreen = !_fullscreen;
    document.body.classList.toggle('fullscreen', _fullscreen);
    const grid = document.getElementById('cam-grid');
    if (grid) {
        grid.style.display = 'none';
        requestAnimationFrame(() => { grid.style.display = ''; });
    }
};

// ── Raccourcis clavier ─────────────────────────────────────────────────────
const _onKeyDown = (e) => {
    if (e.target.matches('input,select,textarea')) return;

    switch (e.key.toLowerCase()) {
        case 'n':
            Modal.open();
            break;
        case 'f':
            _toggleFullscreen();
            break;
        case 's':
            if (Viewer.isOpen()) downloadSnapshot(Viewer.getCamId());
            break;
        case 'escape':
            if (Viewer.isOpen())      Viewer.close();
            else if (_fullscreen)     _toggleFullscreen();
            break;
    }
};
