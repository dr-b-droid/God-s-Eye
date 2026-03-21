/**
 * Etat centralisé de l'application
 */

const _state = {
    cameras:      new Map(),   // camId -> { camId, label, source, sourceType, running, startedAt, uptimeInterval }
    nextSeq:      1,
    fullscreen:   false,
    viewerCamId:  null,

    threatAlerts: [],          // toutes les alertes (triées timestamp desc)
    threatCounts: {},          // { violence: N, fire: N }
    threatTotal:  0,           // total vu depuis le dernier clear (pour diff polling)

    activeFilter: 'all',       // filtre actif dans le panneau analytiques
};

const _listeners = new Set();

/** Retourne une copie de l'état*/
export const getState = () => ({ ..._state });

/** Retourne la Map cameras */
export const getCameras = () => _state.cameras;

/** Applique un patch partiel à l'état et notifie les listeners. */
export const setState = (patch) => {
    Object.assign(_state, patch);
    _listeners.forEach(fn => fn(_state));
};

/** S'abonner aux changements d'état. Retourne une fonction de désabonnement. */
export const subscribe = (fn) => {
    _listeners.add(fn);
    return () => _listeners.delete(fn);
};

// ── Helpers caméras ────────────────────────────────────────────────────────
export const nextCamId = () => {
    const id = `CAM-${String(_state.nextSeq).padStart(2, '0')}`;
    _state.nextSeq++;
    return id;
};

export const syncSeq = (camId) => {
    const num = parseInt(camId.replace('CAM-', ''), 10);
    if (!isNaN(num) && num >= _state.nextSeq) _state.nextSeq = num + 1;
};
