import { useState, useEffect, useCallback } from 'react';
import axios from 'axios';

const API_BASE = process.env.REACT_APP_API_URL || 'http://localhost:5000';

export function useSurveillance() {
  const [isRunning, setIsRunning] = useState(false);
  const [stats, setStats] = useState({
    fps: 0,
    objects_count: 0,
    detections: {},
    total_frames: 0,
    status: 'stopped'
  });
  const [config, setConfig] = useState({
    model_name: 'yolov8n.pt',
    conf_threshold: 0.3,
    enable_tracking: true,
    camera_index: 0,
    resolution: [640, 480]
  });
  const [toast, setToast] = useState(null);

  // Charger la configuration initiale
  useEffect(() => {
    loadConfig();
  }, []);

  // Polling des stats si actif
  useEffect(() => {
    if (!isRunning) return;

    const interval = setInterval(() => {
      fetchStats();
    }, 1000);

    return () => clearInterval(interval);
  }, [isRunning]);

  const loadConfig = async () => {
    try {
      const response = await axios.get(`${API_BASE}/api/config`);
      if (response.data.config) {
        setConfig(response.data.config);
      }
    } catch (error) {
      console.error('Erreur chargement config:', error);
    }
  };

  const fetchStats = async () => {
    try {
      const response = await axios.get(`${API_BASE}/api/stats`);
      setStats(response.data);
      
      // Mise à jour du statut
      if (response.data.status === 'running' && !isRunning) {
        setIsRunning(true);
      } else if (response.data.status === 'stopped' && isRunning) {
        setIsRunning(false);
      }
    } catch (error) {
      console.error('Erreur fetch stats:', error);
    }
  };

  const startSurveillance = useCallback(async () => {
    try {
      const response = await axios.post(`${API_BASE}/api/start`);
      
      if (response.data.success) {
        setIsRunning(true);
        showToast('Surveillance démarrée', 'success');
      } else {
        showToast(response.data.message || 'Erreur de démarrage', 'error');
      }
    } catch (error) {
      console.error('Erreur démarrage:', error);
      showToast('Impossible de démarrer la surveillance', 'error');
    }
  }, []);

  const stopSurveillance = useCallback(async () => {
    try {
      const response = await axios.post(`${API_BASE}/api/stop`);
      
      if (response.data.success) {
        setIsRunning(false);
        showToast('Surveillance arretée', 'success');
      } else {
        showToast(response.data.message || 'Erreur d\'arret', 'error');
      }
    } catch (error) {
      console.error('Erreur arret:', error);
      showToast('Impossible d\'arreter la surveillance', 'error');
    }
  }, []);

  const updateConfig = useCallback(async (newConfig) => {
    try {
      const response = await axios.post(`${API_BASE}/api/config`, newConfig);
      
      if (response.data.success) {
        setConfig(response.data.config);
        showToast('Configuration mise à jour', 'success');
      } else {
        showToast(response.data.message || 'Erreur de configuration', 'error');
      }
    } catch (error) {
      console.error('Erreur update config:', error);
      showToast('Impossible de mettre à jour la configuration', 'error');
    }
  }, []);

  const showToast = (message, type = 'info') => {
    setToast({ message, type });
  };

  const dismissToast = () => {
    setToast(null);
  };

  return {
    isRunning,
    stats,
    config,
    startSurveillance,
    stopSurveillance,
    updateConfig,
    toast,
    dismissToast
  };
}
