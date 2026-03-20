/**
 * camera/poller.js
 * Polling des statistiques caméra — interroge /api/stats toutes les 1,2 s
 * et met à jour les badges des tuiles actives.
 */

import { fetchStats } from '../core/api.js';
import { getCameras } from '../core/state.js';
import * as tile      from './tile.js';

let _kpiCallback = null;   // appelé avec { avgFps, totalFrames, activeCams }

/** Démarre la boucle de polling. */
export const start = (onKpiUpdate) => {
    _kpiCallback = onKpiUpdate;
    setInterval(_tick, 1200);
};

const _tick = async () => {
    const running = [...getCameras().values()].filter(c => c.running);
    if (!running.length) return;

    try {
        const all = await fetchStats();
        if (!Array.isArray(all)) return;

        let totalFps = 0, totalFrames = 0;

        all.forEach(s => {
            const meta = getCameras().get(s.cam_id);
            if (!meta?.running) return;

            totalFps    += s.fps || 0;
            totalFrames += s.total_frames || 0;

            tile.updateStats(s.cam_id, s.fps, s.threats, meta.startedAt);
        });

        _kpiCallback?.({
            avgFps:      running.length ? totalFps / running.length : 0,
            totalFrames,
            activeCams:  running.length,
        });

    } catch (_) {}
};
