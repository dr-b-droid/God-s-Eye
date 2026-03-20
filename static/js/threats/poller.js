/**
 * threats/poller.js
 * Polling des alertes menaces — interroge /api/threats toutes les 2 s.
 * Détecte les nouvelles alertes par diff du total et alimente la file de bannières.
 */

import { fetchThreats, clearThreats as apiClear } from '../core/api.js';
import { getState, setState }                      from '../core/state.js';
import * as Banner                                 from './banner.js';
import * as Panel                                  from './panel.js';
import * as Nav                                    from '../ui/nav.js';

export const start = () => setInterval(_tick, 2000);

const _tick = async () => {
    try {
        const data     = await fetchThreats();
        const newTotal = data.total || 0;
        const { threatTotal } = getState();

        // Nouvelles alertes depuis le dernier tick → bannières
        if (newTotal > threatTotal) {
            const delta    = newTotal - threatTotal;
            const newItems = (data.alerts || []).slice(0, delta);
            newItems.forEach(alert => Banner.enqueue(alert));
        }

        setState({
            threatAlerts: data.alerts || [],
            threatCounts: data.counts || {},
            threatTotal:  newTotal,
        });

        _updateIndicators(data.counts || {}, newTotal);
        Panel.render(getState().threatAlerts, getState().activeFilter);

    } catch (_) { /* backend inaccessible */ }
};

export const clear = async (typeFilter = null) => {
    await apiClear(typeFilter);
    const counts = { ...getState().threatCounts };

    if (typeFilter) {
        const alerts = getState().threatAlerts.filter(a => a.type !== typeFilter);
        counts[typeFilter] = 0;
        const total = Object.values(counts).reduce((a, b) => a + b, 0);
        setState({ threatAlerts: alerts, threatCounts: counts, threatTotal: total });
    } else {
        Object.keys(counts).forEach(k => (counts[k] = 0));
        setState({ threatAlerts: [], threatCounts: counts, threatTotal: 0 });
    }

    Banner.close();
    _updateIndicators(counts, getState().threatTotal);
    Panel.render(getState().threatAlerts, getState().activeFilter);
};

// ── Mise à jour des indicateurs visuels ───────────────────────────────────
const _set = (id, val) => {
    const el = document.getElementById(id);
    if (el) el.textContent = val;
};

const _updateIndicators = (counts, total) => {
    Nav.updateThreatBadge(total);

    Object.entries(counts).forEach(([t, n]) => {
        _set(`count-${t}`, n);
        _set(`kpi-${t}`, n);
        _set(`filter-count-${t}`, n);
    });

    _set('threats-total-badge', `${total} ALERTE(S)`);
    _set('filter-count-all', total);
};
