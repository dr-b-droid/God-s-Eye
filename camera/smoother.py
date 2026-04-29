from collections import deque

class DetectionSmoother:
    """
    Exige K détections positives dans une fenêtre de N frames
    avant de valider une menace.
    """
    def __init__(self, window: int = 5, threshold: int = 3):
        self._window    = window
        self._threshold = threshold
        # { threat_type: deque([bool, bool, ...]) }
        self._bufs: dict[str, deque] = {}

    def update(self, threat_type: str, detected: bool) -> bool:
        if threat_type not in self._bufs:
            self._bufs[threat_type] = deque(maxlen=self._window)
        self._bufs[threat_type].append(detected)
        votes = sum(self._bufs[threat_type])
        return votes >= self._threshold

    def reset(self, threat_type: str | None = None) -> None:
        if threat_type:
            self._bufs.pop(threat_type, None)
        else:
            self._bufs.clear()