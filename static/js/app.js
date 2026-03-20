/**
 * GOD'S EYE — Frontend multi-menaces
 * Gère : Violence (Yolo_nano_weights.pt) + Incendie/Fumée (fire_best.pt)
 */
class SurveillanceApp {
    constructor() {
        this.cameras      = new Map();
        this.nextSeq      = 1;
        this.charts       = {};
        this.fullscreen   = false;
        this.viewerCamId  = null;
        this.viewerStatsInterval = null;

        // ── Système de menaces unifié ──
        this._threatAlerts      = [];      // alertes toutes catégories confondues
        this._threatCounts      = {};      // { violence: N, fire: N }
        this._totalSeen         = 0;       // total vu (pour détecter les nouvelles alertes)
        this._bannerQueue       = [];      // file de bannières à afficher
        this._bannerActive      = false;
        this._bannerTimeout     = null;
        this._currentFilter     = 'all';   // filtre actif dans le panneau

        // Configs UI par type (icônes + couleurs)
        this._threatUICfg = {
            violence: {
                label:    'Violence',
                title:    'VIOLENCE DÉTECTÉE',
                iconHTML: `<svg viewBox="0 0 24 24" fill="none">
                    <path d="M12 2L2 21h20L12 2z" stroke="currentColor" stroke-width="2"
                          stroke-linejoin="round" fill="rgba(239,68,68,0.15)"/>
                    <path d="M12 9v5M12 17h.01" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
                </svg>`,
                sound: () => this._playBeep(880, 'square', 0.45),
                toastType: 'error',
            },
            fire: {
                label:    'Incendie / Fumée',
                title:    'FEU / FUMÉE DÉTECTÉ',
                iconHTML: `<svg viewBox="0 0 24 24" fill="none">
                    <path d="M12 2C12 2 17 8 17 13C17 16.3 14.5 19 12 19C9.5 19 7 16.3 7 13C7 8 12 2 12 2Z"
                          stroke="currentColor" stroke-width="1.8" fill="none"/>
                    <path d="M12 22C16.4 22 20 18.4 20 14C20 11 18 8.5 16 7C15.5 10 13.5 12 12 12C10.5 12 8.5 10 8 7C6 8.5 4 11 4 14C4 18.4 7.6 22 12 22Z"
                          stroke="currentColor" stroke-width="1.8" fill="none"/>
                </svg>`,
                sound: () => this._playBeep(660, 'sawtooth', 0.5),
                toastType: 'warning',
            },
        };

        this._initNav();
        this._initClock();
        this._initToolbar();
        this._initModal();
        this._initConfig();
        this._initViewer();
        this._initCharts();
        this._initThreatsUI();
        this._loadConfig();
        this._startStatsPoll();
        this._startThreatsPoll();
        this._loadSavedCameras();

        // Raccourcis clavier
        document.addEventListener('keydown', e => {
            if (e.target.matches('input,select,textarea')) return;
            if (e.key === 'n' || e.key === 'N') this._openModal();
            if (e.key === 'f' || e.key === 'F') this._toggleGridFs();
            if (e.key === 'Escape') {
                if (this.viewerCamId) { this._closeViewer(); return; }
                if (this.fullscreen)  this._toggleGridFs();
            }
            if ((e.key === 's' || e.key === 'S') && this.viewerCamId)
                this._snapshot(this.viewerCamId);
        });
    }

    /* ═══════════════════════════════════════════
       PERSISTANCE CAMÉRAS
    ═══════════════════════════════════════════ */
    async _loadSavedCameras() {
        try {
            const saved = await fetch('/api/cameras').then(r => r.json());
            if (!Array.isArray(saved) || !saved.length) return;
            saved.forEach(cam => {
                const meta = { camId: cam.camId, label: cam.label, source: cam.source, sourceType: cam.sourceType, running: false, startedAt: null, uptimeInterval: null };
                this.cameras.set(cam.camId, meta);
                const num = parseInt(cam.camId.replace('CAM-', ''), 10);
                if (!isNaN(num) && num >= this.nextSeq) this.nextSeq = num + 1;
            });
            if (this.cameras.size > 0) {
                this._removePlaceholder();
                this.cameras.forEach(meta => this._renderTile(meta));
                this._updateGlobalUI();
                this._toast('Caméras restaurées', `${this.cameras.size} caméra(s) chargée(s)`, 'info');
            }
        } catch (e) { console.warn('[GOD\'S EYE] Caméras sauvegardées introuvables:', e); }
    }

    _persistCameras() {
        const list = [...this.cameras.values()].map(({ camId, label, source, sourceType }) =>
            ({ camId, label, source, sourceType })
        );
        fetch('/api/cameras/save', {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(list),
        }).catch(() => {});
    }

    /* ═══════════════════════════════════════════
       INIT UI MENACES
    ═══════════════════════════════════════════ */
    _initThreatsUI() {
        // Bannière close
        const closeBtn = document.getElementById('threat-banner-close');
        if (closeBtn) closeBtn.addEventListener('click', () => this._closeBanner());

        // Filtres
        document.querySelectorAll('.threat-filter-btn').forEach(btn => {
            btn.addEventListener('click', () => {
                document.querySelectorAll('.threat-filter-btn').forEach(b => b.classList.remove('active'));
                btn.classList.add('active');
                this._currentFilter = btn.dataset.filter;
                this._renderThreatAlerts();
            });
        });

        // Clear boutons
        const clearBtn    = document.getElementById('btn-clear-threats');
        const clearAllBtn = document.getElementById('btn-clear-all-threats');
        if (clearBtn)    clearBtn.addEventListener('click', () => this._clearThreats(this._currentFilter === 'all' ? null : this._currentFilter));
        if (clearAllBtn) clearAllBtn.addEventListener('click', () => this._clearThreats(null));
    }

    /* ═══════════════════════════════════════════
       POLLING MENACES
    ═══════════════════════════════════════════ */
    _startThreatsPoll() {
        setInterval(async () => {
            try {
                const data = await fetch('/api/threats').then(r => r.json());
                const newTotal = data.total || 0;

                // Nouvelles alertes ?
                if (newTotal > this._totalSeen) {
                    const delta = newTotal - this._totalSeen;
                    // Les delta premières alertes sont les nouvelles (triées par timestamp desc)
                    const newAlerts = (data.alerts || []).slice(0, delta);
                    newAlerts.forEach(alert => this._bannerQueue.push(alert));
                    if (!this._bannerActive) this._showNextBanner();
                }

                this._totalSeen    = newTotal;
                this._threatAlerts = data.alerts || [];
                this._threatCounts = data.counts || {};

                this._updateThreatIndicators();
                this._renderThreatAlerts();
            } catch (_) {}
        }, 2000);
    }

    /* ═══════════════════════════════════════════
       BANNIÈRE D'ALERTE (file d'attente)
    ═══════════════════════════════════════════ */
    _showNextBanner() {
        if (!this._bannerQueue.length) {
            this._bannerActive = false;
            return;
        }
        this._bannerActive = true;
        const alert = this._bannerQueue.shift();
        this._displayBanner(alert);
    }

    _displayBanner(alert) {
        const banner = document.getElementById('threat-banner');
        const inner  = document.getElementById('threat-banner-inner');
        const iconEl = document.getElementById('threat-banner-icon');
        const titleEl= document.getElementById('threat-banner-title');
        const camEl  = document.getElementById('threat-banner-cam');
        const timeEl = document.getElementById('threat-banner-time');
        const detsEl = document.getElementById('threat-banner-dets');
        if (!banner) return;

        const cfg = this._threatUICfg[alert.type] || this._threatUICfg.violence;

        // Appliquer la classe de type sur l'inner
        inner.className = `threat-banner-inner type-${alert.type}`;
        iconEl.innerHTML = cfg.iconHTML;
        titleEl.textContent = cfg.title;
        if (camEl)  camEl.textContent  = alert.cam_id;
        if (timeEl) timeEl.textContent = new Date(alert.timestamp).toLocaleTimeString('fr-FR');
        if (detsEl) detsEl.textContent = Object.entries(alert.detections || {})
            .map(([k, v]) => `${k} ×${v}`).join('  ·  ') || '—';

        banner.classList.add('show');
        clearTimeout(this._bannerTimeout);
        this._bannerTimeout = setTimeout(() => {
            banner.classList.remove('show');
            setTimeout(() => this._showNextBanner(), 400);
        }, 7000);

        cfg.sound();

        // Toast
        this._toast(
            `🚨 ${cfg.label}`,
            `CAM ${alert.cam_id} · ${new Date(alert.timestamp).toLocaleTimeString('fr-FR')}`,
            cfg.toastType,
        );
    }

    _closeBanner() {
        document.getElementById('threat-banner')?.classList.remove('show');
        clearTimeout(this._bannerTimeout);
        setTimeout(() => this._showNextBanner(), 400);
    }

    /* ═══════════════════════════════════════════
       INDICATEURS HEADER
    ═══════════════════════════════════════════ */
    _updateThreatIndicators() {
        const total = Object.values(this._threatCounts).reduce((a, b) => a + b, 0);

        // Nav badge
        const navBadge = document.getElementById('threats-nav-badge');
        if (navBadge) {
            navBadge.textContent = total;
            navBadge.style.display = total > 0 ? 'inline-flex' : 'none';
        }

        // Header indicators
        Object.entries(this._threatCounts).forEach(([t, count]) => {
            const countEl = document.getElementById(`count-${t}`);
            if (countEl) countEl.textContent = count;
        });

        // KPI cards
        Object.entries(this._threatCounts).forEach(([t, count]) => {
            const kpiEl = document.getElementById(`kpi-${t}`);
            if (kpiEl) kpiEl.textContent = count;
        });

        // Filter counts
        document.getElementById('filter-count-all')?.let?.(el => el.textContent = total);
        const fcAll = document.getElementById('filter-count-all');
        if (fcAll) fcAll.textContent = total;
        Object.entries(this._threatCounts).forEach(([t, count]) => {
            const el = document.getElementById(`filter-count-${t}`);
            if (el) el.textContent = count;
        });

        // Threats total badge
        const tb = document.getElementById('threats-total-badge');
        if (tb) tb.textContent = `${total} ALERTE(S)`;
    }

    /* ═══════════════════════════════════════════
       RENDU DES ALERTES MENACES
    ═══════════════════════════════════════════ */
    _renderThreatAlerts() {
        const container = document.getElementById('threats-alerts-list');
        if (!container) return;

        // Filtrage
        const filtered = this._currentFilter === 'all'
            ? this._threatAlerts
            : this._threatAlerts.filter(a => a.type === this._currentFilter);

        if (!filtered.length) {
            container.innerHTML = '<div class="log-empty">Aucune alerte détectée.</div>';
            return;
        }

        container.innerHTML = filtered.map(a => {
            const cfg     = this._threatUICfg[a.type] || this._threatUICfg.violence;
            const detsStr = Object.entries(a.detections || {})
                .map(([k, v]) => `${this._esc(k)} ×${v}`).join(' · ') || '—';

            const snapHtml = a.snapshot
                ? `<div class="threat-media-block">
                       <div class="threat-media-label">
                           <svg viewBox="0 0 14 14" fill="none">
                               <rect x="1" y="2" width="12" height="10" rx="1" stroke="currentColor" stroke-width="1.3"/>
                               <circle cx="7" cy="7" r="2.5" stroke="currentColor" stroke-width="1.3"/>
                           </svg>
                           Capture d'écran
                       </div>
                       <img class="threat-snap" src="${this._esc(a.snapshot)}" alt="Snapshot"
                            onclick="window.open('${this._esc(a.snapshot)}','_blank')">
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
                       <video class="threat-video" src="${this._esc(a.video)}" controls muted playsinline></video>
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
                <div class="threat-alert-card type-${a.type}">
                    <div class="threat-alert-header">
                        <span class="threat-alert-type-badge">${this._esc(cfg.label.toUpperCase())}</span>
                        <span class="threat-alert-cam">${this._esc(a.cam_id)}</span>
                        <span class="threat-alert-time">${new Date(a.timestamp).toLocaleString('fr-FR')}</span>
                        <span class="threat-alert-dets">${detsStr}</span>
                    </div>
                    <div class="threat-alert-media">
                        ${snapHtml}
                        ${videoHtml}
                    </div>
                </div>`;
        }).join('');
    }

    async _clearThreats(typeFilter) {
        try {
            const body = typeFilter ? JSON.stringify({ type: typeFilter }) : '{}';
            await fetch('/api/threats/clear', {
                method: 'POST', headers: { 'Content-Type': 'application/json' }, body,
            });
            // Reset local state
            if (typeFilter) {
                this._threatAlerts = this._threatAlerts.filter(a => a.type !== typeFilter);
                this._threatCounts[typeFilter] = 0;
            } else {
                this._threatAlerts = [];
                Object.keys(this._threatCounts).forEach(k => this._threatCounts[k] = 0);
                this._totalSeen = 0;
            }
            this._updateThreatIndicators();
            this._renderThreatAlerts();
            document.getElementById('threat-banner')?.classList.remove('show');
            this._bannerQueue = [];
            this._toast('Alertes', 'Historique effacé', 'info');
        } catch (_) { this._toast('Erreur', 'Backend inaccessible', 'error'); }
    }

    /* ═══════════════════════════════════════════
       SON D'ALERTE (audio web)
    ═══════════════════════════════════════════ */
    _playBeep(freq, type, duration) {
        try {
            const ctx  = new (window.AudioContext || window.webkitAudioContext)();
            const osc  = ctx.createOscillator();
            const gain = ctx.createGain();
            osc.connect(gain);
            gain.connect(ctx.destination);
            osc.type = type;
            osc.frequency.setValueAtTime(freq, ctx.currentTime);
            osc.frequency.setValueAtTime(freq * 0.6, ctx.currentTime + duration * 0.4);
            osc.frequency.setValueAtTime(freq, ctx.currentTime + duration * 0.7);
            gain.gain.setValueAtTime(0.22, ctx.currentTime);
            gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + duration);
            osc.start(ctx.currentTime);
            osc.stop(ctx.currentTime + duration);
        } catch (_) {}
    }

    /* ═══════════════════════════════════════════
       NAVIGATION
    ═══════════════════════════════════════════ */
    _initNav() {
        document.querySelectorAll('.nav-link').forEach(btn => {
            btn.addEventListener('click', () => {
                document.querySelectorAll('.nav-link').forEach(b => b.classList.remove('active'));
                document.querySelectorAll('.tab-content').forEach(t => t.classList.remove('active'));
                btn.classList.add('active');
                document.getElementById(`tab-${btn.dataset.tab}`).classList.add('active');
                if (btn.dataset.tab === 'stats') {
                    this._refreshCharts();
                    this._renderThreatAlerts();
                }
            });
        });
    }

    /* ═══════════════════════════════════════════
       HORLOGE
    ═══════════════════════════════════════════ */
    _initClock() {
        const el   = document.getElementById('sys-clock');
        const tick = () => { if (el) el.textContent = new Date().toLocaleTimeString('fr-FR', { hour12: false }); };
        tick(); setInterval(tick, 1000);
    }

    /* ═══════════════════════════════════════════
       TOOLBAR
    ═══════════════════════════════════════════ */
    _initToolbar() {
        document.getElementById('btn-add-camera').addEventListener('click', () => this._openModal());
        document.getElementById('btn-add-ph')?.addEventListener('click',   () => this._openModal());
        document.getElementById('btn-stop-all').addEventListener('click',  () => this._stopAll());
        document.getElementById('btn-grid-fs').addEventListener('click',   () => this._toggleGridFs());
        document.getElementById('btn-exit-fs').addEventListener('click',   () => this._toggleGridFs());

        document.querySelectorAll('.layout-btn').forEach(btn => {
            btn.addEventListener('click', () => {
                document.querySelectorAll('.layout-btn').forEach(b => b.classList.remove('active'));
                btn.classList.add('active');
                document.getElementById('cam-grid').className = `cam-grid layout-${btn.dataset.layout}`;
            });
        });
    }

    _toggleGridFs() {
        this.fullscreen = !this.fullscreen;
        document.body.classList.toggle('fullscreen', this.fullscreen);
        const grid = document.getElementById('cam-grid');
        grid.style.display = 'none';
        requestAnimationFrame(() => { grid.style.display = ''; });
    }

    /* ═══════════════════════════════════════════
       VISIONNEUSE PLEIN ÉCRAN
    ═══════════════════════════════════════════ */
    _initViewer() {
        document.getElementById('cam-viewer-close').addEventListener('click', () => this._closeViewer());
        document.getElementById('cam-viewer-snap').addEventListener('click',  () => {
            if (this.viewerCamId) this._snapshot(this.viewerCamId);
        });
    }

    _openViewer(camId) {
        const meta = this.cameras.get(camId);
        if (!meta?.running) { this._toast(`Caméra inactive', 'Démarrez la caméra d'abord`,'info'); return; }
        this.viewerCamId = camId;

        document.getElementById('cam-viewer-name').textContent   = meta.label;
        document.getElementById('cam-viewer-source').textContent =
            meta.sourceType === 'index' ? `Indice ${meta.source}` : String(meta.source);

        const img = document.getElementById('cam-viewer-img');
        img.src   = `/video_feed?cam_id=${encodeURIComponent(camId)}&t=${Date.now()}`;
        img.onerror = () => this._toast('Erreur flux', `${camId} inaccessible`, 'error');

        document.getElementById('cam-viewer-overlay').classList.add('open');

        this._viewerStatsTick(camId);
        this.viewerStatsInterval = setInterval(() => this._viewerStatsTick(camId), 900);
    }

    _closeViewer() {
        document.getElementById('cam-viewer-overlay').classList.remove('open');
        document.getElementById('cam-viewer-img').src = '';
        clearInterval(this.viewerStatsInterval);
        this.viewerStatsInterval = null;
        this.viewerCamId = null;
    }

    async _viewerStatsTick(camId) {
        try {
            const s = await fetch(`/api/stats?cam_id=${encodeURIComponent(camId)}`).then(r => r.json());
            document.getElementById('cam-viewer-fps').textContent = `${(s.fps || 0).toFixed(1)} FPS`;
            document.getElementById('cam-viewer-obj').textContent = `${s.objects_count || 0} obj.`;
            const dets = s.detections || {};
            document.getElementById('cam-viewer-dets').textContent =
                Object.entries(dets).map(([k, v]) => `${k} ×${v}`).join('   ·   ') || '—';
            const meta = this.cameras.get(camId);
            if (meta?.startedAt) {
                const sec = Math.floor((Date.now() - meta.startedAt) / 1000);
                document.getElementById('cam-viewer-uptime').textContent =
                    `${String(Math.floor(sec/3600)).padStart(2,'0')}:${String(Math.floor((sec%3600)/60)).padStart(2,'0')}:${String(sec%60).padStart(2,'0')}`;
            }
        } catch (_) {}
    }

    /* ═══════════════════════════════════════════
       MODAL
    ═══════════════════════════════════════════ */
    _initModal() {
        const overlay = document.getElementById('modal-overlay');
        const close   = () => overlay.classList.remove('open');

        document.getElementById('modal-close').addEventListener('click', close);
        document.getElementById('btn-modal-cancel').addEventListener('click', close);
        overlay.addEventListener('click', e => { if (e.target === overlay) close(); });

        document.querySelectorAll('.source-tab').forEach(tab => {
            tab.addEventListener('click', () => {
                document.querySelectorAll('.source-tab').forEach(t => t.classList.remove('active'));
                document.querySelectorAll('.source-panel').forEach(p => p.classList.remove('active'));
                tab.classList.add('active');
                document.getElementById(`source-${tab.dataset.source}-panel`).classList.add('active');
            });
        });

        document.getElementById('btn-modal-confirm').addEventListener('click', () => {
            this._addCamera(); close();
        });
    }

    _openModal() {
        document.getElementById('cam-label').value = '';
        document.getElementById('cam-index').value = '0';
        document.getElementById('cam-url').value   = '';
        document.getElementById('modal-overlay').classList.add('open');
        setTimeout(() => document.getElementById('cam-label').focus(), 80);
    }

    /* ═══════════════════════════════════════════
       AJOUT CAMÉRA
    ═══════════════════════════════════════════ */
    _addCamera() {
        const activeTab  = document.querySelector('.source-tab.active').dataset.source;
        const labelInput = document.getElementById('cam-label').value.trim();
        const seq        = this.nextSeq++;
        const camId      = `CAM-${String(seq).padStart(2, '0')}`;
        const label      = labelInput || camId;

        let source, sourceType;
        if (activeTab === 'index') {
            source = parseInt(document.getElementById('cam-index').value) || 0;
            sourceType = 'index';
        } else {
            source = document.getElementById('cam-url').value.trim();
            sourceType = 'url';
            if (!source) { this._toast('Erreur', 'URL requise', 'error'); return; }
        }

        const meta = { camId, label, source, sourceType, running: false, startedAt: null, uptimeInterval: null };
        this.cameras.set(camId, meta);
        this._removePlaceholder();
        this._renderTile(meta);
        this._updateGlobalUI();
        this._persistCameras();
        this._toast('Caméra ajoutée', label, 'info');
    }

    /* ═══════════════════════════════════════════
       RENDU TILE CAMÉRA
    ═══════════════════════════════════════════ */
    _renderTile(meta) {
        const { camId, label, source, sourceType } = meta;
        const srcLabel = sourceType === 'index' ? `Indice ${source}` : source;

        const tile = document.createElement('div');
        tile.className = 'cam-tile';
        tile.id        = `tile-${camId}`;

        tile.innerHTML = `
            <div class="cam-tile-header">
                <div class="cam-tile-info">
                    <div class="cam-status-dot" id="dot-${camId}"></div>
                    <div>
                        <div class="cam-tile-name">${this._esc(label)}</div>
                        <div class="cam-tile-source" title="${this._esc(String(source))}">${this._esc(srcLabel)}</div>
                    </div>
                </div>
                <div style="display:flex;align-items:center;gap:8px;">
                    <div class="cam-tile-badges">
                        <span class="badge badge-fps" id="fps-${camId}">-- FPS</span>
                    </div>
                    <div class="cam-tile-actions">
                        <button class="cam-action-btn expand" id="expandbtn-${camId}" title="Vue plein écran">
                            <svg viewBox="0 0 16 16" fill="none">
                                <path d="M2 6V2h4M10 2h4v4M14 10v4h-4M6 14H2v-4"
                                    stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
                            </svg>
                        </button>
                        <button class="cam-action-btn remove" title="Supprimer" data-cam="${camId}">
                            <svg viewBox="0 0 12 12" fill="none">
                                <path d="M2 2l8 8M10 2l-8 8" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
                            </svg>
                        </button>
                    </div>
                </div>
            </div>
            <div class="cam-video-area" id="area-${camId}">
                ${this._inactiveHTML()}
                <div class="expand-hint">
                    <svg viewBox="0 0 24 24" fill="none"><path d="M3 9V3h6M15 3h6v6M21 15v6h-6M9 21H3v-6" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>
                    <span>VUE PLEIN ÉCRAN</span>
                </div>
            </div>
            <div class="cam-tile-footer">
                <div class="cam-footer-left">
                    <button class="cam-start-btn" id="startbtn-${camId}" data-cam="${camId}">
                        <svg viewBox="0 0 12 12" fill="none"><polygon points="2,1 11,6 2,11" fill="currentColor"/></svg>
                        Démarrer
                    </button>
                    <button class="cam-snap-btn" id="snapbtn-${camId}" data-cam="${camId}" disabled title="Capture">
                        <svg viewBox="0 0 16 16" fill="none">
                            <rect x="2" y="4" width="12" height="9" rx="1.5" stroke="currentColor" stroke-width="1.5"/>
                            <circle cx="8" cy="8.5" r="2.5" stroke="currentColor" stroke-width="1.5"/>
                            <path d="M5 4V3h6v1" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
                        </svg>
                    </button>
                </div>
                <span class="cam-uptime" id="uptime-${camId}">—</span>
            </div>
        `;

        document.getElementById('cam-grid').appendChild(tile);

        tile.querySelector(`#startbtn-${camId}`).addEventListener('click',  () => this._toggleCamera(camId));
        tile.querySelector(`#snapbtn-${camId}`).addEventListener('click',   () => this._snapshot(camId));
        tile.querySelector('.cam-action-btn.remove').addEventListener('click', () => this._removeCamera(camId));
        tile.querySelector(`#expandbtn-${camId}`).addEventListener('click', () => this._openViewer(camId));
        tile.querySelector(`#area-${camId}`).addEventListener('dblclick',   () => this._openViewer(camId));
        tile.querySelector('.expand-hint').addEventListener('click',         () => this._openViewer(camId));
    }

    _inactiveHTML() {
        return `<div class="cam-video-inactive">
            <svg viewBox="0 0 24 24" fill="none">
                <rect x="2" y="5" width="20" height="14" rx="2" stroke="currentColor" stroke-width="1.5"/>
                <circle cx="12" cy="12" r="3" stroke="currentColor" stroke-width="1.5"/>
            </svg>
            <p>EN VEILLE</p>
        </div>`;
    }

    /* ═══════════════════════════════════════════
       DÉMARRAGE / ARRÊT CAMÉRA
    ═══════════════════════════════════════════ */
    _toggleCamera(camId) {
        const meta = this.cameras.get(camId);
        if (!meta) return;
        meta.running ? this._stopCamera(camId) : this._startCamera(camId);
    }

    async _startCamera(camId) {
        const meta = this.cameras.get(camId);
        if (!meta || meta.running) return;
        try {
            const res  = await fetch('/api/start', {
                method: 'POST', headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ cam_id: camId, source: meta.source, source_type: meta.sourceType }),
            });
            const data = await res.json();
            if (!data.success) { this._toast('Erreur', data.message || 'Démarrage impossible', 'error'); return; }
        } catch (e) {
            if (meta.sourceType === 'index') { this._toast('Erreur', 'Backend inaccessible', 'error'); return; }
        }

        meta.running   = true;
        meta.startedAt = Date.now();
        document.getElementById(`tile-${camId}`).classList.add('active');

        const streamUrl = `/video_feed?cam_id=${encodeURIComponent(camId)}&t=${Date.now()}`;
        document.getElementById(`area-${camId}`).innerHTML =
            `<img src="${streamUrl}" alt="${this._esc(meta.label)}" id="img-${camId}"
                  onerror="window.app._onStreamError('${camId}')">`;

        const startBtn = document.getElementById(`startbtn-${camId}`);
        startBtn.classList.add('stop');
        startBtn.innerHTML = `<svg viewBox="0 0 12 12" fill="none"><rect x="1" y="1" width="10" height="10" rx="1" fill="currentColor"/></svg> Arrêter`;

        document.getElementById(`snapbtn-${camId}`).disabled = false;
        meta.uptimeInterval = setInterval(() => this._updateUptime(camId), 1000);

        this._updateGlobalUI();
        this._toast('Détection activée', `${meta.label} — Violence + Incendie`, 'success');
    }

    async _stopCamera(camId) {
        const meta = this.cameras.get(camId);
        if (!meta || !meta.running) return;
        try {
            await fetch('/api/stop', {
                method: 'POST', headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ cam_id: camId }),
            });
        } catch (_) {}

        meta.running = false;
        clearInterval(meta.uptimeInterval);
        if (this.viewerCamId === camId) this._closeViewer();
        meta.uptimeInterval = null;

        const tile = document.getElementById(`tile-${camId}`);
        if (tile) {
            tile.classList.remove('active', 'error', 'threat-violence', 'threat-fire');
            document.getElementById(`area-${camId}`).innerHTML = this._inactiveHTML();
            const startBtn = document.getElementById(`startbtn-${camId}`);
            startBtn.classList.remove('stop');
            startBtn.innerHTML = `<svg viewBox="0 0 12 12" fill="none"><polygon points="2,1 11,6 2,11" fill="currentColor"/></svg> Démarrer`;
            document.getElementById(`snapbtn-${camId}`).disabled = true;
            document.getElementById(`fps-${camId}`).textContent     = '-- FPS';
            document.getElementById(`uptime-${camId}`).textContent  = '—';
        }
        this._updateGlobalUI();
        this._toast('Caméra arrêtée', meta.label, 'info');
    }

    _stopAll() { this.cameras.forEach((_, id) => { if (this.cameras.get(id).running) this._stopCamera(id); }); }

    _removeCamera(camId) {
        if (this.cameras.get(camId)?.running) this._stopCamera(camId);
        this.cameras.delete(camId);
        document.getElementById(`tile-${camId}`)?.remove();
        if (this.cameras.size === 0) this._showPlaceholder();
        this._updateGlobalUI();
        this._persistCameras();
    }

    _onStreamError(camId) {
        document.getElementById(`tile-${camId}`)?.classList.add('error');
        this._toast('Erreur de flux', `${camId} — flux interrompu`, 'error');
    }

    /* ═══════════════════════════════════════════
       UPTIME
    ═══════════════════════════════════════════ */
    _updateUptime(camId) {
        const meta = this.cameras.get(camId);
        if (!meta || !meta.startedAt) return;
        const sec = Math.floor((Date.now() - meta.startedAt) / 1000);
        const h = String(Math.floor(sec / 3600)).padStart(2, '0');
        const m = String(Math.floor((sec % 3600) / 60)).padStart(2, '0');
        const s = String(sec % 60).padStart(2, '0');
        const el = document.getElementById(`uptime-${camId}`);
        if (el) el.textContent = `${h}:${m}:${s}`;
    }

    /* ═══════════════════════════════════════════
       SNAPSHOT
    ═══════════════════════════════════════════ */
    _snapshot(camId) {
        const img = document.getElementById(`img-${camId}`);
        if (!img) return;
        const canvas = document.createElement('canvas');
        canvas.width  = img.naturalWidth  || 640;
        canvas.height = img.naturalHeight || 480;
        canvas.getContext('2d').drawImage(img, 0, 0);
        canvas.toBlob(blob => {
            const url = URL.createObjectURL(blob);
            Object.assign(document.createElement('a'), {
                href: url, download: `capture_${camId}_${Date.now()}.jpg`
            }).click();
            URL.revokeObjectURL(url);
        }, 'image/jpeg', 0.95);
        this._toast('Capture', `Image sauvegardée — ${camId}`, 'success');
    }

    /* ═══════════════════════════════════════════
       STATS POLL
    ═══════════════════════════════════════════ */
    _startStatsPoll() {
        setInterval(async () => {
            const running = [...this.cameras.values()].filter(c => c.running);
            if (!running.length) return;
            try {
                const all = await fetch('/api/stats').then(r => r.json());
                let totalFps = 0, totalFrames = 0;
                const mergedDets = {};

                all.forEach(s => {
                    const meta = this.cameras.get(s.cam_id);
                    if (!meta || !meta.running) return;

                    totalFps    += s.fps || 0;
                    totalFrames += s.total_frames  || 0;

                    const fpsEl = document.getElementById(`fps-${s.cam_id}`);
                    if (fpsEl) fpsEl.textContent = `${(s.fps || 0).toFixed(1)} FPS`;

                    // Bordure de la tuile selon menaces actives
                    const tile = document.getElementById(`tile-${s.cam_id}`);
                    if (tile) {
                        tile.classList.remove('threat-violence', 'threat-fire');
                        const threats = s.threats || {};
                        if (threats.fire)     tile.classList.add('threat-fire');
                        if (threats.violence) tile.classList.add('threat-violence');
                    }

                    Object.entries(s.detections || {}).forEach(([k, v]) => {
                        mergedDets[k] = (mergedDets[k] || 0) + v;
                    });
                });

                const activeCams = running.length;
                const avgFps     = activeCams ? totalFps / activeCams : 0;
                document.getElementById('kpi-fps').textContent = avgFps.toFixed(1);

            } catch (_) {}
        }, 1200);
    }

    /* ═══════════════════════════════════════════
       CHARTS
    ═══════════════════════════════════════════ */
    _initCharts() {
        Chart.defaults.color       = '#3d5068';
        Chart.defaults.borderColor = 'rgba(255,255,255,0.055)';
        Chart.defaults.font.family = "'IBM Plex Mono', monospace";
        Chart.defaults.font.size   = 10;

        this.charts.detections = new Chart(document.getElementById('detections-chart'), {
            type: 'bar',
            data: { labels: [], datasets: [{ data: [], backgroundColor: 'rgba(56,189,248,0.55)', borderColor: 'rgba(56,189,248,1)', borderWidth: 1, borderRadius: 3 }] },
            options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true, ticks: { color: '#3d5068' }, grid: { color: 'rgba(255,255,255,0.04)' } }, x: { ticks: { color: '#7e95af' }, grid: { display: false } } } }
        });

        this.charts.history = new Chart(document.getElementById('history-chart'), {
            type: 'line',
            data: { labels: [], datasets: [{ data: [], borderColor: '#38bdf8', backgroundColor: 'rgba(56,189,248,0.07)', borderWidth: 2, fill: true, tension: 0.4, pointRadius: 2, pointBackgroundColor: '#38bdf8' }] },
            options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true, ticks: { color: '#3d5068' }, grid: { color: 'rgba(255,255,255,0.04)' } }, x: { ticks: { color: '#3d5068', maxTicksLimit: 8 }, grid: { display: false } } } }
        });
    }

    async _refreshCharts() {
        try {
            const [allStats, histRes] = await Promise.all([
                fetch('/api/stats').then(r => r.json()),
                this.cameras.size > 0
                    ? fetch(`/api/history?cam_id=${[...this.cameras.keys()][0]}`).then(r => r.json())
                    : Promise.resolve([]),
            ]);
            const merged = {};
            (Array.isArray(allStats) ? allStats : []).forEach(s => {
                Object.entries(s.detections || {}).forEach(([k, v]) => { merged[k] = (merged[k] || 0) + v; });
            });
            this.charts.detections.data.labels = Object.keys(merged);
            this.charts.detections.data.datasets[0].data = Object.values(merged);
            this.charts.detections.update();

            if (histRes.length) {
                this.charts.history.data.labels = histRes.map(e => new Date(e.timestamp).toLocaleTimeString('fr-FR'));
                this.charts.history.data.datasets[0].data = histRes.map(e => e.count);
                this.charts.history.update();
            }
        } catch (_) {}
    }

    /* ═══════════════════════════════════════════
       CONFIG
    ═══════════════════════════════════════════ */
    _initConfig() {
        const slider = document.getElementById('conf-threshold');
        slider.addEventListener('input', () => {
            document.getElementById('conf-value').textContent = parseFloat(slider.value).toFixed(2);
        });

        const inferEvery = document.getElementById('infer-every');
        if (inferEvery) {
            inferEvery.addEventListener('input', () => {
                document.getElementById('infer-every-value').textContent = inferEvery.value;
            });
        }

        document.getElementById('btn-save-config').addEventListener('click',  () => this._saveConfig());
        document.getElementById('btn-reset-config').addEventListener('click', () => this._loadConfig());
        document.getElementById('btn-refresh-stats').addEventListener('click',() => this._refreshCharts());
    }

    async _loadConfig() {
        try {
            const { config } = await fetch('/api/config').then(r => r.json());
            document.getElementById('conf-threshold').value    = config.conf_threshold;
            document.getElementById('conf-value').textContent  = parseFloat(config.conf_threshold).toFixed(2);
            document.getElementById('enable-tracking').checked = config.enable_tracking;
            document.getElementById('resolution').value        = `${config.resolution[0]},${config.resolution[1]}`;
            document.getElementById('fps-limit').value         = config.fps_limit || 30;

            const inferEvery = document.getElementById('infer-every');
            if (inferEvery) {
                inferEvery.value = config.infer_every || 2;
                document.getElementById('infer-every-value').textContent = config.infer_every || 2;
            }
            const inferSize = document.getElementById('infer-size');
            if (inferSize) {
                inferSize.value = config.infer_size || 320;
            }
        } catch (_) {}
    }

    async _saveConfig() {
        try {
            const cfg = {
                conf_threshold:  parseFloat(document.getElementById('conf-threshold').value),
                enable_tracking: document.getElementById('enable-tracking').checked,
                resolution:      document.getElementById('resolution').value.split(',').map(Number),
                fps_limit:       parseInt(document.getElementById('fps-limit').value),
                infer_size:      parseInt(document.getElementById('infer-size')?.value || 320),
                infer_every:     parseInt(document.getElementById('infer-every')?.value || 2),
            };
            const data = await fetch('/api/config', {
                method: 'POST', headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(cfg),
            }).then(r => r.json());
            this._toast(
                data.success ? 'Configuration' : 'Erreur',
                data.success ? 'Enregistrée avec succès' : (data.message || 'Erreur'),
                data.success ? 'success' : 'error',
            );
        } catch (_) { this._toast('Erreur', 'Backend inaccessible', 'error'); }
    }

    /* ═══════════════════════════════════════════
       UI HELPERS
    ═══════════════════════════════════════════ */
    _updateGlobalUI() {
        const running = [...this.cameras.values()].filter(c => c.running).length;
        document.getElementById('cam-count').textContent = running;
        document.getElementById('btn-stop-all').disabled = running === 0;
        const badge = document.getElementById('sys-status-badge');
        const text  = document.getElementById('sys-status-text');
        badge.classList.toggle('running', running > 0);
        text.textContent = running > 0 ? 'SURVEILLANCE' : 'STANDBY';
    }

    _removePlaceholder() { document.getElementById('cam-placeholder')?.remove(); }

    _showPlaceholder() {
        if (document.getElementById('cam-placeholder')) return;
        const grid = document.getElementById('cam-grid');
        const ph   = document.createElement('div');
        ph.className = 'cam-placeholder'; ph.id = 'cam-placeholder';
        ph.innerHTML = `
            <div class="placeholder-inner">
                <svg viewBox="0 0 64 64" fill="none">
                    <rect x="4" y="12" width="56" height="40" rx="4" stroke="currentColor" stroke-width="2"/>
                    <circle cx="32" cy="32" r="10" stroke="currentColor" stroke-width="2"/>
                    <circle cx="32" cy="32" r="3"  fill="currentColor"/>
                    <circle cx="50" cy="18" r="3"  stroke="currentColor" stroke-width="2"/>
                </svg>
                <p class="placeholder-title">Aucune caméra configurée</p>
                <p class="placeholder-hint">Cliquez sur <strong>Ajouter une Caméra</strong> pour commencer</p>
                <button class="btn btn-primary" id="btn-add-ph">
                    <svg viewBox="0 0 16 16" fill="none">
                        <path d="M8 3v10M3 8h10" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
                    </svg>
                    Ajouter une Caméra
                </button>
            </div>`;
        grid.appendChild(ph);
        document.getElementById('btn-add-ph').addEventListener('click', () => this._openModal());
    }

    _esc(str) {
        return String(str).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
    }

    /* ═══════════════════════════════════════════
       TOAST
    ═══════════════════════════════════════════ */
    _toast(title, message, type = 'info') {
        const container = document.getElementById('toast-container');
        const toast     = document.createElement('div');
        toast.className = `toast ${type}`;

        const icons = {
            success: '<path d="M2 7l4 4 8-8" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>',
            error:   '<path d="M4 4l8 8M12 4l-8 8" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>',
            warning: '<path d="M8 2L1 14h14L8 2z" stroke="currentColor" stroke-width="1.4" stroke-linejoin="round"/><path d="M8 6v4M8 11.5h.01" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/>',
            info:    '<circle cx="8" cy="8" r="7" stroke="currentColor" stroke-width="1.5"/><path d="M8 5v3.5M8 10.5h.01" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>',
        };
        toast.innerHTML = `
            <svg class="toast-icon" viewBox="0 0 16 16" fill="none">${icons[type] || icons.info}</svg>
            <div class="toast-content">
                <div class="toast-title">${this._esc(title)}</div>
                <div class="toast-message">${this._esc(message)}</div>
            </div>`;
        container.appendChild(toast);
        setTimeout(() => {
            toast.style.animation = 'slideOutRight 0.22s ease-out forwards';
            setTimeout(() => toast.remove(), 240);
        }, 3400);
    }
}

document.addEventListener('DOMContentLoaded', () => {
    window.app = new SurveillanceApp();
});