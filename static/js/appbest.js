class SurveillanceApp {
    constructor() {
        this.cameras      = new Map();   // camId → metadata obj
        this.nextSeq      = 1;
        this.charts       = {};
        this.detectionLog = [];
        this.fullscreen   = false;

        this.viewerCamId = null;
        this.viewerStatsInterval = null;

        // Violence
        this._alerts               = [];   // toutes alertes (violence+feu+fumée)
        this._alertsCount          = 0;
        this._alertBannerTimeout   = null;
        this._alertsFilter         = '';    // filtre actif ('', 'violence', 'fire', 'smoke')

        this._initNav();
        this._initClock();
        this._initToolbar();
        this._initModal();
        this._initConfig();
        this._initViewer();
        this._initCharts();
        this._initViolenceUI();
        this._loadConfig();
        this._startStatsPoll();
        this._startViolencePoll();
        this._loadSavedCameras();

        // Keyboard shortcuts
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

    /* ─────────────────────────────────────────
       CAMERAS PERSISTENCE
    ───────────────────────────────────────── */
    async _loadSavedCameras() {
        try {
            const saved = await fetch('/api/cameras').then(r => r.json());
            if (!Array.isArray(saved) || !saved.length) return;

            saved.forEach(cam => {
                const meta = {
                    camId:         cam.camId,
                    label:         cam.label,
                    source:        cam.source,
                    sourceType:    cam.sourceType,
                    running:       false,
                    startedAt:     null,
                    uptimeInterval: null,
                };
                this.cameras.set(cam.camId, meta);

                // Ajuster le compteur de séquence
                const num = parseInt(cam.camId.replace('CAM-', ''), 10);
                if (!isNaN(num) && num >= this.nextSeq) this.nextSeq = num + 1;
            });

            if (this.cameras.size > 0) {
                this._removePlaceholder();
                this.cameras.forEach(meta => this._renderTile(meta));
                this._updateGlobalUI();
                this._toast('Caméras restaurées', `${this.cameras.size} caméra(s) chargée(s)`, 'info');
            }
        } catch (e) {
            console.warn('[GOD\'S EYE] Impossible de charger les caméras sauvegardées :', e);
        }
    }

    _persistCameras() {
        const list = [...this.cameras.values()].map(({ camId, label, source, sourceType }) =>
            ({ camId, label, source, sourceType })
        );
        fetch('/api/cameras/save', {
            method:  'POST',
            headers: { 'Content-Type': 'application/json' },
            body:    JSON.stringify(list),
        }).catch(() => {});
    }

    /* ─────────────────────────────────────────
       VIOLENCE UI INIT
    ───────────────────────────────────────── */
    _initViolenceUI() {
        // Banner close button
        const closeBtn = document.getElementById('alert-banner-close');
        if (closeBtn) closeBtn.addEventListener('click', () =>
            document.getElementById('alert-banner').classList.remove('show')
        );

        // Clear alerts button
        const clearBtn = document.getElementById('btn-clear-alerts');
        if (clearBtn) clearBtn.addEventListener('click', () => this._clearAlerts());
        // Boutons filtre
        document.querySelectorAll('.alert-filter-btn').forEach(btn => {
            btn.addEventListener('click', () => {
                document.querySelectorAll('.alert-filter-btn').forEach(b => b.classList.remove('active'));
                btn.classList.add('active');
                this._alertsFilter = btn.dataset.type || '';
                this._renderAlerts();
            });
        });
    }

    /* ─────────────────────────────────────────
       VIOLENCE POLLING
    ───────────────────────────────────────── */
    _startViolencePoll() {   // conservé pour compatibilité — appelle le nouveau
        this._startAlertsPoll();
    }

    _startAlertsPoll() {
        setInterval(async () => {
            try {
                const data = await fetch('/api/alerts').then(r => r.json());
                if (data.count > this._alertsCount) {
                    const newAlerts = data.alerts.slice(0, data.count - this._alertsCount);
                    newAlerts.forEach(a => this._triggerAlertBanner(a));
                    this._alertsCount = data.count;
                    this._alerts      = data.alerts;
                    this._renderAlerts();
                } else if (data.count < this._alertsCount) {
                    this._alertsCount = data.count;
                    this._alerts      = data.alerts;
                    this._renderAlerts();
                }
            } catch (_) {}
        }, 2000);
    }

    _triggerViolenceBanner(alert) { this._triggerAlertBanner(alert); } // alias

    _triggerAlertBanner(alert) {
        const banner  = document.getElementById('alert-banner');
        const titleEl = document.getElementById('alert-banner-title');
        const iconEl  = document.getElementById('alert-banner-icon');
        const camEl   = document.getElementById('alert-banner-cam');
        const timeEl  = document.getElementById('alert-banner-time');
        const causeEl = document.getElementById('alert-banner-cause');
        if (!banner) return;

        // ── Type et couleurs ────────────────────────────
        const type   = alert.type || 'violence';
        const CONFIG = {
            violence: {
                title: ' VIOLENCE DETECTEE',
                icon:  `<svg viewBox="0 0 24 24" fill="none">
                            <path d="M12 2L2 21h20L12 2z" stroke="currentColor" stroke-width="1.8"
                                  stroke-linejoin="round" fill="rgba(239,68,68,0.15)"/>
                            <path d="M12 9v5M12 17h.01" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
                        </svg>`,
            },
            fire: {
                title: '🔥 FEU DETECTE',
                icon:  `<svg viewBox="0 0 24 24" fill="none">
                            <path d="M12 2c0 0-5 5-5 10a5 5 0 0010 0c0-3-2-5-2-5s0 3-3 3-2-3-2-5c0-3 2-3 2-3z"
                                  stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"
                                  fill="rgba(249,115,22,0.2)"/>
                        </svg>`,
            },
            smoke: {
                title: '💨 FUMEE DETECTEE',
                icon:  `<svg viewBox="0 0 24 24" fill="none">
                            <path d="M8 19c0-4 8-4 8-8s-4-8-8-8" stroke="currentColor" stroke-width="1.8"
                                  stroke-linecap="round" fill="none"/>
                            <path d="M12 19c0-3 6-3 6-6" stroke="currentColor" stroke-width="1.8"
                                  stroke-linecap="round" fill="none"/>
                        </svg>`,
            },
        };
        const cfg = CONFIG[type] || CONFIG.violence;

        // ── Mettre à jour le DOM ─────────────────────────
        banner.className = `alert-banner show type-${type}`;
        if (titleEl) titleEl.textContent = cfg.title;
        if (iconEl)  iconEl.innerHTML    = cfg.icon;
        if (camEl)   camEl.textContent   = alert.cam_id;
        if (timeEl)  timeEl.textContent  = new Date(alert.timestamp).toLocaleTimeString('fr-FR');
        if (causeEl) causeEl.textContent = Object.entries(alert.detections || {})
            .map(([k, v]) => `${k} ×${v}`).join(' · ') || '—';

        clearTimeout(this._alertBannerTimeout);
        this._alertBannerTimeout = setTimeout(
            () => banner.classList.remove('show'), 10000
        );
        this._playAlertSound(type);
    }

    _playAlertSound(type = 'violence') {
        try {
            const ctx  = new (window.AudioContext || window.webkitAudioContext)();
            const osc  = ctx.createOscillator();
            const gain = ctx.createGain();
            osc.connect(gain);
            gain.connect(ctx.destination);
            // Sons différents par type
            if (type === 'fire') {
                osc.type = 'sawtooth';
                osc.frequency.setValueAtTime(440, ctx.currentTime);
                osc.frequency.setValueAtTime(660, ctx.currentTime + 0.1);
                osc.frequency.setValueAtTime(440, ctx.currentTime + 0.2);
                osc.frequency.setValueAtTime(660, ctx.currentTime + 0.3);
            } else if (type === 'smoke') {
                osc.type = 'sine';
                osc.frequency.setValueAtTime(330, ctx.currentTime);
                osc.frequency.setValueAtTime(440, ctx.currentTime + 0.2);
            } else { // violence
                osc.type = 'square';
                osc.frequency.setValueAtTime(880, ctx.currentTime);
                osc.frequency.setValueAtTime(550, ctx.currentTime + 0.12);
                osc.frequency.setValueAtTime(880, ctx.currentTime + 0.24);
            }
            gain.gain.setValueAtTime(0.22, ctx.currentTime);
            gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.5);
            osc.start(ctx.currentTime);
            osc.stop(ctx.currentTime + 0.5);
        } catch (_) {}
    }

    _renderViolenceAlerts() { this._renderAlerts(); }  // alias

    _renderAlerts() {
        const container = document.getElementById('alerts-list');
        const badge     = document.getElementById('alerts-count-badge');
        const navBadge  = document.getElementById('alert-nav-badge');
        if (!container) return;

        // Appliquer le filtre actif
        const filtered = this._alertsFilter
            ? this._alerts.filter(a => a.type === this._alertsFilter)
            : this._alerts;

        if (badge)    badge.textContent    = `${this._alerts.length} ALERTE(S)`;
        if (navBadge) navBadge.textContent = this._alerts.length || '';
        if (navBadge) navBadge.style.display = this._alerts.length ? '' : 'none';

        if (!filtered.length) {
            container.innerHTML = `<div class="log-empty">Aucune alerte${this._alertsFilter ? ' de ce type' : ''} détectée.</div>`;
            return;
        }

        const TYPE_CONFIG = {
            violence: { icon: '', label: 'VIOLENCE',  cls: 'badge-violence' },
            fire:     { icon: '🔥', label: 'FEU',       cls: 'badge-fire'     },
            smoke:    { icon: '💨', label: 'FUMEE',     cls: 'badge-smoke'    },
        };

        container.innerHTML = filtered.map(a => {
            const tc = TYPE_CONFIG[a.type] || TYPE_CONFIG.violence;
            const dets = Object.entries(a.detections || {})
                .map(([k, v]) => `${this._esc(k)} ×${v}`).join(' · ') || '—';
            return `
            <div class="alert-card">
                <div class="alert-card-header">
                    <span class="alert-type-badge ${tc.cls}">${tc.icon} ${tc.label}</span>
                    <span class="alert-cam">${this._esc(a.cam_id)}</span>
                    <span class="alert-time">${new Date(a.timestamp).toLocaleString('fr-FR')}</span>
                    <span class="alert-dets">${dets}</span>
                </div>
                <div class="alert-media">
                    ${a.snapshot ? `
                        <div class="alert-media-block">
                            <div class="alert-media-label">
                                <svg viewBox="0 0 14 14" fill="none"><rect x="1" y="2" width="12" height="10" rx="1" stroke="currentColor" stroke-width="1.3"/><circle cx="7" cy="7" r="2.5" stroke="currentColor" stroke-width="1.3"/></svg>
                                Capture
                            </div>
                            <img class="alert-snap" src="${this._esc(a.snapshot)}"
                                 alt="Snapshot ${tc.label}"
                                 onclick="window.open('${this._esc(a.snapshot)}','_blank')">
                        </div>` : ''}
                    <div class="alert-media-block">
                        <div class="alert-media-label">
                            <svg viewBox="0 0 14 14" fill="none"><polygon points="2,1 13,7 2,13" fill="currentColor"/></svg>
                            Séquence vidéo
                        </div>
                        ${a.video
                            ? `<video class="alert-video" src="${this._esc(a.video)}" controls muted playsinline></video>`
                            : `<div class="alert-video-pending">
                                   <svg viewBox="0 0 24 24" fill="none"><circle cx="12" cy="12" r="10" stroke="currentColor" stroke-width="1.5"/><path d="M12 6v6l4 2" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
                                   Enregistrement en cours…
                               </div>`}
                    </div>
                </div>
            </div>`;
        }).join('');
    }

    async _clearViolenceAlerts() { await this._clearAlerts(); }  // alias

    async _clearAlerts(type = null) {
        try {
            await fetch('/api/alerts/clear', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify(type ? {type} : {}),
            });
            if (type) {
                this._alerts = this._alerts.filter(a => a.type !== type);
            } else {
                this._alerts      = [];
                this._alertsCount = 0;
            }
            this._renderAlerts();
            if (!type || !this._alerts.length)
                document.getElementById('alert-banner')?.classList.remove('show');
            this._toast('Alertes', type ? `Alertes "${type}" effacées` : 'Historique effacé', 'info');
        } catch (_) { this._toast('Erreur', 'Backend inaccessible', 'error'); }
    }

    /* ─────────────────────────────────────────
       NAVIGATION
    ───────────────────────────────────────── */
    _initNav() {
        document.querySelectorAll('.nav-link').forEach(btn => {
            btn.addEventListener('click', () => {
                document.querySelectorAll('.nav-link').forEach(b => b.classList.remove('active'));
                document.querySelectorAll('.tab-content').forEach(t => t.classList.remove('active'));
                btn.classList.add('active');
                document.getElementById(`tab-${btn.dataset.tab}`).classList.add('active');
                if (btn.dataset.tab === 'stats') {
                    this._refreshCharts();
                    this._renderViolenceAlerts();
                }
            });
        });
    }

    /* ─────────────────────────────────────────
       CLOCK
    ───────────────────────────────────────── */
    _initClock() {
        const el   = document.getElementById('sys-clock');
        const tick = () => { el.textContent = new Date().toLocaleTimeString('fr-FR', { hour12: false }); };
        tick(); setInterval(tick, 1000);
    }

    /* ─────────────────────────────────────────
       TOOLBAR
    ───────────────────────────────────────── */
    _initToolbar() {
        document.getElementById('btn-add-camera').addEventListener('click', () => this._openModal());
        document.getElementById('btn-add-ph').addEventListener('click',     () => this._openModal());
        document.getElementById('btn-stop-all').addEventListener('click',   () => this._stopAll());
        document.getElementById('btn-grid-fs').addEventListener('click',    () => this._toggleGridFs());
        document.getElementById('btn-exit-fs').addEventListener('click',    () => this._toggleGridFs());

        document.querySelectorAll('.layout-btn').forEach(btn => {
            btn.addEventListener('click', () => {
                document.querySelectorAll('.layout-btn').forEach(b => b.classList.remove('active'));
                btn.classList.add('active');
                const grid = document.getElementById('cam-grid');
                grid.className = `cam-grid layout-${btn.dataset.layout}`;
            });
        });
    }

    /* ─────────────────────────────────────────
       PLEIN ECRAN GRILLE
    ───────────────────────────────────────── */
    _toggleGridFs() {
        this.fullscreen = !this.fullscreen;
        document.body.classList.toggle('fullscreen', this.fullscreen);
        this._refreshGridHeight();
    }

    _refreshGridHeight() {
        const grid = document.getElementById('cam-grid');
        grid.style.display = 'none';
        requestAnimationFrame(() => { grid.style.display = ''; });
    }

    /* ==========================================
       VISIONNEUSE PLEIN ECRAN PAR CAMERA
    ========================================== */
    _initViewer() {
        document.getElementById('cam-viewer-close').addEventListener('click', () => this._closeViewer());
        document.getElementById('cam-viewer-snap').addEventListener('click',  () => {
            if (this.viewerCamId) this._snapshot(this.viewerCamId);
        });
    }

    _openViewer(camId) {
        const meta = this.cameras.get(camId);
        if (!meta?.running) {
            this._toast('Caméra inactive', 'Démarrez la caméra pour accéder au plein écran', 'info');
            return;
        }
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

    /* ─────────────────────────────────────────
       MODAL
    ───────────────────────────────────────── */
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

    /* ─────────────────────────────────────────
       ADD CAMERA
    ───────────────────────────────────────── */
    _addCamera() {
        const activeTab  = document.querySelector('.source-tab.active').dataset.source;
        const labelInput = document.getElementById('cam-label').value.trim();
        const seq        = this.nextSeq++;
        const camId      = `CAM-${String(seq).padStart(2,'0')}`;
        const label      = labelInput || camId;

        let source, sourceType;
        if (activeTab === 'index') {
            source     = parseInt(document.getElementById('cam-index').value) || 0;
            sourceType = 'index';
        } else {
            source     = document.getElementById('cam-url').value.trim();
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

    /* ─────────────────────────────────────────
       RENDER TILE
    ───────────────────────────────────────── */
    _renderTile(meta) {
        const { camId, label, source, sourceType } = meta;
        const srcLabel = sourceType === 'index' ? `Indice ${source}` : source;

        const tile = document.createElement('div');
        tile.className  = 'cam-tile';
        tile.id         = `tile-${camId}`;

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
                        <span class="badge badge-obj" id="obj-${camId}">0 obj.</span>
                    </div>
                    <div class="cam-tile-actions">
                        <button class="cam-action-btn expand" id="expandbtn-${camId}" title="Vue plein écran (double-clic)">
                            <svg viewBox="0 0 16 16" fill="none">
                                <path d="M2 6V2h4M10 2h4v4M14 10v4h-4M6 14H2v-4"
                                    stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
                            </svg>
                        </button>
                        <button class="cam-action-btn remove" title="Supprimer cette caméra" data-cam="${camId}">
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
                    <span>VUE PLEIN ECRAN</span>
                </div>
            </div>

            <div class="cam-tile-footer">
                <div class="cam-footer-left">
                    <button class="cam-start-btn" id="startbtn-${camId}" data-cam="${camId}">
                        <svg viewBox="0 0 12 12" fill="none"><polygon points="2,1 11,6 2,11" fill="currentColor"/></svg>
                        Démarrer
                    </button>
                    <button class="cam-snap-btn" id="snapbtn-${camId}" data-cam="${camId}" disabled title="Capture d'écran">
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

        tile.querySelector(`[id="startbtn-${camId}"]`).addEventListener('click',  () => this._toggleCamera(camId));
        tile.querySelector(`[id="snapbtn-${camId}"]`).addEventListener('click',   () => this._snapshot(camId));
        tile.querySelector('.cam-action-btn.remove').addEventListener('click',    () => this._removeCamera(camId));
        tile.querySelector(`#expandbtn-${camId}`).addEventListener('click',      () => this._openViewer(camId));
        tile.querySelector(`#area-${camId}`).addEventListener('dblclick',        () => this._openViewer(camId));
        tile.querySelector('.expand-hint').addEventListener('click',              () => this._openViewer(camId));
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

    /* ─────────────────────────────────────────
       START / STOP CAMERA
    ───────────────────────────────────────── */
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
                method:  'POST',
                headers: { 'Content-Type': 'application/json' },
                body:    JSON.stringify({ cam_id: camId, source: meta.source, source_type: meta.sourceType }),
            });
            const data = await res.json();

            if (!data.success) {
                this._toast('Erreur', data.message || 'Démarrage impossible', 'error');
                return;
            }
        } catch (e) {
            if (meta.sourceType === 'index') {
                this._toast('Erreur', 'Backend inaccessible', 'error');
                return;
            }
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
        this._toast('Caméra démarrée', meta.label, 'success');
    }

    async _stopCamera(camId) {
        const meta = this.cameras.get(camId);
        if (!meta || !meta.running) return;

        try {
            await fetch('/api/stop', {
                method:  'POST',
                headers: { 'Content-Type': 'application/json' },
                body:    JSON.stringify({ cam_id: camId }),
            });
        } catch (_) {}

        meta.running = false;
        clearInterval(meta.uptimeInterval);
        if (this.viewerCamId === camId) this._closeViewer();
        meta.uptimeInterval = null;

        const tile = document.getElementById(`tile-${camId}`);
        if (tile) {
            tile.classList.remove('active', 'error');
            document.getElementById(`area-${camId}`).innerHTML = this._inactiveHTML();

            const startBtn = document.getElementById(`startbtn-${camId}`);
            startBtn.classList.remove('stop');
            startBtn.innerHTML = `<svg viewBox="0 0 12 12" fill="none"><polygon points="2,1 11,6 2,11" fill="currentColor"/></svg> Démarrer`;

            document.getElementById(`snapbtn-${camId}`).disabled = true;
            document.getElementById(`fps-${camId}`).textContent    = '-- FPS';
            document.getElementById(`obj-${camId}`).textContent    = '0 obj.';
            document.getElementById(`uptime-${camId}`).textContent = '—';
        }

        this._updateGlobalUI();
        this._toast('Caméra arrêtée', meta.label, 'info');
    }

    _stopAll() {
        this.cameras.forEach((_, id) => {
            if (this.cameras.get(id).running) this._stopCamera(id);
        });
    }

    _removeCamera(camId) {
        const meta = this.cameras.get(camId);
        if (meta && meta.running) this._stopCamera(camId);
        this.cameras.delete(camId);

        const tile = document.getElementById(`tile-${camId}`);
        if (tile) tile.remove();

        if (this.cameras.size === 0) this._showPlaceholder();
        this._updateGlobalUI();
        this._persistCameras();   //  sauvegarder après suppression
    }

    _onStreamError(camId) {
        const tile = document.getElementById(`tile-${camId}`);
        if (tile) tile.classList.add('error');
        this._toast('Erreur de flux', `CAM ${camId} — flux interrompu`, 'error');
    }

    /* ─────────────────────────────────────────
       UPTIME
    ───────────────────────────────────────── */
    _updateUptime(camId) {
        const meta = this.cameras.get(camId);
        if (!meta || !meta.startedAt) return;
        const sec = Math.floor((Date.now() - meta.startedAt) / 1000);
        const h   = String(Math.floor(sec / 3600)).padStart(2,'0');
        const m   = String(Math.floor((sec % 3600) / 60)).padStart(2,'0');
        const s   = String(sec % 60).padStart(2,'0');
        const el  = document.getElementById(`uptime-${camId}`);
        if (el) el.textContent = `${h}:${m}:${s}`;
    }

    /* ─────────────────────────────────────────
       SNAPSHOT
    ───────────────────────────────────────── */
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

    /* ─────────────────────────────────────────
       GLOBAL STATS POLL
    ───────────────────────────────────────── */
    _startStatsPoll() {
        setInterval(async () => {
            const running = [...this.cameras.values()].filter(c => c.running);
            if (!running.length) return;

            try {
                const res = await fetch('/api/stats');
                const all = await res.json();

                let totalFps = 0, totalObj = 0, totalFrames = 0;
                const mergedDetections = {};

                all.forEach(s => {
                    const meta = this.cameras.get(s.cam_id);
                    if (!meta || !meta.running) return;

                    totalFps    += s.fps || 0;
                    totalObj    += s.objects_count || 0;
                    totalFrames += s.total_frames  || 0;

                    const fpsEl = document.getElementById(`fps-${s.cam_id}`);
                    const objEl = document.getElementById(`obj-${s.cam_id}`);
                    if (fpsEl) fpsEl.textContent = `${(s.fps||0).toFixed(1)} FPS`;
                    if (objEl) objEl.textContent = `${s.objects_count||0} obj.`;

                    Object.entries(s.detections||{}).forEach(([k,v]) => {
                        mergedDetections[k] = (mergedDetections[k]||0) + v;
                    });

                    if (s.objects_count > 0)
                        this._addLogEntry(s.cam_id, s.objects_count, s.detections||{});
                });

                const activeCams = running.length;
                const avgFps     = activeCams ? totalFps / activeCams : 0;

                document.getElementById('kpi-fps').textContent     = avgFps.toFixed(1);
                document.getElementById('kpi-objects').textContent = totalObj;
                document.getElementById('kpi-frames').textContent  = totalFrames;
                document.getElementById('kpi-cams').textContent    = activeCams;

            } catch (_) {}
        }, 1200);
    }

    _addLogEntry(camId, count, detections) {
        const now  = new Date().toLocaleTimeString('fr-FR', { hour12: false });
        const objs = Object.entries(detections).map(([k,v]) => `${k}×${v}`).join(', ');
        this.detectionLog.unshift({ time: now, camId, count, objs });
        if (this.detectionLog.length > 80) this.detectionLog.pop();
        this._renderLog();
    }

    _renderLog() {
        const el    = document.getElementById('detection-log');
        const count = document.getElementById('log-count');
        count.textContent = `${this.detectionLog.length} EVENEMENTS`;
        if (!this.detectionLog.length) {
            el.innerHTML = '<div class="log-empty">Aucun événement enregistré.</div>';
            return;
        }
        el.innerHTML = this.detectionLog.map(e => `
            <div class="log-entry">
                <span class="log-time">${e.time}</span>
                <span class="log-cam">${e.camId}</span>
                <span class="log-text">${e.objs || '—'}</span>
                <span class="log-count">+${e.count}</span>
            </div>`).join('');
    }

    /* ─────────────────────────────────────────
       CHARTS
    ───────────────────────────────────────── */
    _initCharts() {
        Chart.defaults.color        = '#3d5068';
        Chart.defaults.borderColor  = 'rgba(255,255,255,0.055)';
        Chart.defaults.font.family  = "'IBM Plex Mono', monospace";
        Chart.defaults.font.size    = 10;

        this.charts.detections = new Chart(document.getElementById('detections-chart'), {
            type: 'bar',
            data: { labels: [], datasets: [{ data: [], backgroundColor:'rgba(56,189,248,0.55)', borderColor:'rgba(56,189,248,1)', borderWidth:1, borderRadius:3 }] },
            options: {
                responsive: true, maintainAspectRatio: false,
                plugins: { legend: { display: false } },
                scales: {
                    y: { beginAtZero:true, ticks:{ color:'#3d5068' }, grid:{ color:'rgba(255,255,255,0.04)' } },
                    x: { ticks:{ color:'#7e95af' }, grid:{ display:false } }
                }
            }
        });

        this.charts.history = new Chart(document.getElementById('history-chart'), {
            type: 'line',
            data: { labels: [], datasets: [{ data: [], borderColor:'#38bdf8', backgroundColor:'rgba(56,189,248,0.07)', borderWidth:2, fill:true, tension:0.4, pointRadius:2, pointBackgroundColor:'#38bdf8' }] },
            options: {
                responsive: true, maintainAspectRatio: false,
                plugins: { legend: { display: false } },
                scales: {
                    y: { beginAtZero:true, ticks:{ color:'#3d5068' }, grid:{ color:'rgba(255,255,255,0.04)' } },
                    x: { ticks:{ color:'#3d5068', maxTicksLimit:8 }, grid:{ display:false } }
                }
            }
        });
    }

    async _refreshCharts() {
        try {
            const [allStats, histRes] = await Promise.all([
                fetch('/api/stats').then(r => r.json()),
                (this.cameras.size > 0
                    ? fetch(`/api/history?cam_id=${[...this.cameras.keys()][0]}`).then(r => r.json())
                    : Promise.resolve([]))
            ]);

            const merged = {};
            (Array.isArray(allStats) ? allStats : []).forEach(s => {
                Object.entries(s.detections||{}).forEach(([k,v]) => {
                    merged[k] = (merged[k]||0) + v;
                });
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

    /* ─────────────────────────────────────────
       CONFIG  (avec chargement dynamique modèles)
    ───────────────────────────────────────── */
    _initConfig() {
        const slider = document.getElementById('conf-threshold');
        slider.addEventListener('input', () => {
            document.getElementById('conf-value').textContent = parseFloat(slider.value).toFixed(2);
        });
        document.getElementById('btn-save-config').addEventListener('click', () => this._saveConfig());
        document.getElementById('btn-reset-config').addEventListener('click', () => this._loadConfig());
        document.getElementById('btn-refresh-stats').addEventListener('click', () => this._refreshCharts());
    }

    async _loadConfig() {
        try {
            const [{ config }, { models }] = await Promise.all([
                fetch('/api/config').then(r => r.json()),
                fetch('/api/models').then(r => r.json()),
            ]);

            // Peupler le sélecteur de modèles dynamiquement
            const sel = document.getElementById('model-select');
            sel.innerHTML = models.map(m => {
                const tag = m.custom ? ' 🔧' : '';
                const cls = m.violence ? ' class="violence-model-opt"' : '';
                return `<option value="${this._esc(m.name)}"${cls}>${this._esc(m.name)}${tag} — ${this._esc(m.description)}</option>`;
            }).join('');
            sel.value = config.model_name;

            document.getElementById('conf-threshold').value    = config.conf_threshold;
            document.getElementById('conf-value').textContent  = config.conf_threshold.toFixed(2);
            document.getElementById('enable-tracking').checked = config.enable_tracking;
            document.getElementById('resolution').value        = `${config.resolution[0]},${config.resolution[1]}`;
        } catch (_) {}
    }

    async _saveConfig() {
        try {
            const cfg = {
                model_name:      document.getElementById('model-select').value,
                conf_threshold:  parseFloat(document.getElementById('conf-threshold').value),
                enable_tracking: document.getElementById('enable-tracking').checked,
                resolution:      document.getElementById('resolution').value.split(',').map(Number),
                fps_limit:       parseInt(document.getElementById('fps-limit').value),
            };
            const data = await fetch('/api/config', {
                method: 'POST', headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(cfg)
            }).then(r => r.json());
            this._toast(
                data.success ? 'Configuration' : 'Erreur',
                data.success ? 'Enregistrée avec succès' : (data.message || 'Erreur'),
                data.success ? 'success' : 'error'
            );
        } catch (_) { this._toast('Erreur', 'Backend inaccessible', 'error'); }
    }

    /* ─────────────────────────────────────────
       UI HELPERS
    ───────────────────────────────────────── */
    _updateGlobalUI() {
        const total   = this.cameras.size;
        const running = [...this.cameras.values()].filter(c => c.running).length;

        document.getElementById('cam-count').textContent = running;
        document.getElementById('kpi-cams').textContent  = running;

        const anyRunning = running > 0;
        document.getElementById('btn-stop-all').disabled = !anyRunning;

        const badge = document.getElementById('sys-status-badge');
        const text  = document.getElementById('sys-status-text');
        badge.classList.toggle('running', anyRunning);
        text.textContent = anyRunning ? 'SURVEILLANCE' : 'STANDBY';
    }

    _removePlaceholder() {
        const ph = document.getElementById('cam-placeholder');
        if (ph) ph.remove();
    }

    _showPlaceholder() {
        const grid = document.getElementById('cam-grid');
        if (document.getElementById('cam-placeholder')) return;
        const ph = document.createElement('div');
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
        return String(str)
            .replace(/&/g,'&amp;').replace(/</g,'&lt;')
            .replace(/>/g,'&gt;').replace(/"/g,'&quot;');
    }

    /* ─────────────────────────────────────────
       TOAST
    ───────────────────────────────────────── */
    _toast(title, message, type = 'info') {
        const container = document.getElementById('toast-container');
        const toast     = document.createElement('div');
        toast.className = `toast ${type}`;

        const icons = {
            success: '<path d="M2 7l4 4 8-8" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>',
            error:   '<path d="M4 4l8 8M12 4l-8 8" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>',
            info:    '<circle cx="8" cy="8" r="7" stroke="currentColor" stroke-width="1.5"/><path d="M8 5v3.5M8 10.5h.01" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>',
        };

        toast.innerHTML = `
            <svg class="toast-icon" viewBox="0 0 16 16" fill="none">${icons[type]||icons.info}</svg>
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