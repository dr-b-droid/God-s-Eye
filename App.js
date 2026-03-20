import React, { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import VideoStream from './components/VideoStream';
import ControlPanel from './components/ControlPanel';
import StatsPanel from './components/StatsPanel';
import ConfigPanel from './components/ConfigPanel';
import MobileNav from './components/MobileNav';
import Toast from './components/Toast';
import { useSurveillance } from './hooks/useSurveillance';
import './styles/App.css';

function App() {
  const [activeTab, setActiveTab] = useState('surveillance');
  const [isMobile, setIsMobile] = useState(window.innerWidth < 768);
  const [menuOpen, setMenuOpen] = useState(false);
  
  const {
    isRunning,
    stats,
    config,
    startSurveillance,
    stopSurveillance,
    updateConfig,
    toast,
    dismissToast
  } = useSurveillance();

  // Détecter mobile/desktop
  useEffect(() => {
    const handleResize = () => {
      setIsMobile(window.innerWidth < 768);
    };
    
    window.addEventListener('resize', handleResize);
    return () => window.removeEventListener('resize', handleResize);
  }, []);

  // Animations de page
  const pageVariants = {
    initial: { opacity: 0, y: 20 },
    animate: { opacity: 1, y: 0 },
    exit: { opacity: 0, y: -20 }
  };

  return (
    <div className="app">
      {/* Fond animé */}
      <div className="app-background">
        <div className="grid-overlay"></div>
        <div className="gradient-overlay"></div>
      </div>

      {/* Header */}
      <header className="app-header">
        <motion.div 
          className="logo"
          initial={{ opacity: 0, x: -20 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: 0.5 }}
        >
          <div className="logo-icon">
            <svg viewBox="0 0 24 24" fill="none">
              <circle cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="2"/>
              <circle cx="12" cy="12" r="3" fill="currentColor"/>
              <path d="M12 2v4M12 18v4M2 12h4M18 12h4" stroke="currentColor" strokeWidth="2"/>
            </svg>
          </div>
          <h1>YOLO<span className="accent">Watch</span></h1>
        </motion.div>

        {/* Status indicator */}
        <motion.div 
          className="status-badge"
          animate={{ 
            scale: isRunning ? [1, 1.1, 1] : 1,
            opacity: isRunning ? 1 : 0.6
          }}
          transition={{ duration: 2, repeat: isRunning ? Infinity : 0 }}
        >
          <div className={`status-dot ${isRunning ? 'active' : ''}`}></div>
          <span>{isRunning ? 'ACTIF' : 'INACTIF'}</span>
        </motion.div>
      </header>

      {/* Navigation - Desktop */}
      {!isMobile && (
        <nav className="desktop-nav">
          {['surveillance', 'stats', 'config'].map((tab) => (
            <motion.button
              key={tab}
              className={`nav-btn ${activeTab === tab ? 'active' : ''}`}
              onClick={() => setActiveTab(tab)}
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
            >
              {getTabIcon(tab)}
              <span>{getTabLabel(tab)}</span>
            </motion.button>
          ))}
        </nav>
      )}

      {/* Contenu principal */}
      <main className="app-main">
        <AnimatePresence mode="wait">
          {activeTab === 'surveillance' && (
            <motion.div
              key="surveillance"
              variants={pageVariants}
              initial="initial"
              animate="animate"
              exit="exit"
              transition={{ duration: 0.3 }}
              className="tab-content"
            >
              <VideoStream 
                isRunning={isRunning}
                stats={stats}
              />
              <ControlPanel
                isRunning={isRunning}
                onStart={startSurveillance}
                onStop={stopSurveillance}
              />
            </motion.div>
          )}

          {activeTab === 'stats' && (
            <motion.div
              key="stats"
              variants={pageVariants}
              initial="initial"
              animate="animate"
              exit="exit"
              transition={{ duration: 0.3 }}
              className="tab-content"
            >
              <StatsPanel stats={stats} />
            </motion.div>
          )}

          {activeTab === 'config' && (
            <motion.div
              key="config"
              variants={pageVariants}
              initial="initial"
              animate="animate"
              exit="exit"
              transition={{ duration: 0.3 }}
              className="tab-content"
            >
              <ConfigPanel
                config={config}
                onUpdate={updateConfig}
                isRunning={isRunning}
              />
            </motion.div>
          )}
        </AnimatePresence>
      </main>

      {/* Navigation Mobile */}
      {isMobile && (
        <MobileNav
          activeTab={activeTab}
          onTabChange={setActiveTab}
        />
      )}

      {/* Toast notifications */}
      <AnimatePresence>
        {toast && (
          <Toast
            message={toast.message}
            type={toast.type}
            onDismiss={dismissToast}
          />
        )}
      </AnimatePresence>
    </div>
  );
}

// Helper functions
function getTabIcon(tab) {
  const icons = {
    surveillance: (
      <svg viewBox="0 0 24 24" fill="none">
        <path d="M15 10l-4 4-4-4" stroke="currentColor" strokeWidth="2"/>
        <circle cx="12" cy="12" r="3" stroke="currentColor" strokeWidth="2"/>
      </svg>
    ),
    stats: (
      <svg viewBox="0 0 24 24" fill="none">
        <path d="M3 17v4h4M3 17l6-6 4 4 8-8" stroke="currentColor" strokeWidth="2"/>
      </svg>
    ),
    config: (
      <svg viewBox="0 0 24 24" fill="none">
        <circle cx="12" cy="12" r="3" stroke="currentColor" strokeWidth="2"/>
        <path d="M12 1v3m0 16v3M4.22 4.22l2.12 2.12m11.32 11.32l2.12 2.12M1 12h3m16 0h3M4.22 19.78l2.12-2.12m11.32-11.32l2.12-2.12" stroke="currentColor" strokeWidth="2"/>
      </svg>
    )
  };
  return icons[tab];
}

function getTabLabel(tab) {
  const labels = {
    surveillance: 'Surveillance',
    stats: 'Statistiques',
    config: 'Configuration'
  };
  return labels[tab];
}

export default App;
