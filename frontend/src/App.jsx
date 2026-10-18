import React, { useState, useEffect } from 'react';
import { BrowserRouter, Routes, Route, Navigate, Outlet } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import { alertsApi } from './api/client';

import Sidebar from './components/Sidebar';
import TopBar from './components/TopBar';

import LandingPage from './pages/LandingPage';
import LoginPage from './pages/LoginPage';
import RegisterPage from './pages/RegisterPage';
import OverviewPage from './pages/OverviewPage';
import ProjectsPage from './pages/ProjectsPage';
import SiteRisksPage from './pages/SiteRisksPage';
import AiVisionPage from './pages/AiVisionPage';
import SafetyIncidentsPage from './pages/SafetyIncidentsPage';
import AiAgentsPage from './pages/AiAgentsPage';
import AlertsPage from './pages/AlertsPage';
import MilestonePlaceholderPage from './pages/MilestonePlaceholderPage';
import { FileCheck2, Coins } from 'lucide-react';

const ProtectedLayout = () => {
  const { isAuthenticated, loading } = useAuth();
  const [unreadCount, setUnreadCount] = useState(0);

  const fetchUnreadAlerts = async () => {
    try {
      const res = await alertsApi.list();
      const unread = res.data.filter((a) => !a.is_read).length;
      setUnreadCount(unread);
    } catch (err) {
      // Ignore background notification fetch errors
    }
  };

  useEffect(() => {
    if (isAuthenticated) {
      fetchUnreadAlerts();
      const interval = setInterval(fetchUnreadAlerts, 15000);
      return () => clearInterval(interval);
    }
  }, [isAuthenticated]);

  if (loading) {
    return (
      <div className="min-h-screen bg-slate-900 flex items-center justify-center">
        <div className="w-10 h-10 border-4 border-blue-500 border-t-transparent rounded-full animate-spin"></div>
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  return (
    <div className="flex h-screen bg-slate-50 overflow-hidden font-sans">
      <Sidebar unreadCount={unreadCount} />
      <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
        <TopBar unreadCount={unreadCount} />
        <main className="flex-1 overflow-y-auto p-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
};

function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          {/* Public Routes */}
          <Route path="/" element={<LandingPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />

          {/* Protected Workspace Routes */}
          <Route path="/app" element={<ProtectedLayout />}>
            <Route index element={<OverviewPage />} />
            <Route path="projects" element={<ProjectsPage />} />
            <Route path="site-risks" element={<SiteRisksPage />} />
            <Route path="vision" element={<AiVisionPage />} />
            <Route path="incidents" element={<SafetyIncidentsPage />} />
            <Route
              path="compliance"
              element={
                <MilestonePlaceholderPage
                  title="Compliance & Regulatory Audit Engine"
                  milestone="Milestone 2"
                  description="Automated cross-referencing of subcontractor work permits, city safety inspections, and OSHA statutory compliance checklists."
                  icon={FileCheck2}
                />
              }
            />
            <Route
              path="insurance"
              element={
                <MilestonePlaceholderPage
                  title="Insurance Underwriting & Actuarial Risk Analysis"
                  milestone="Milestone 3"
                  description="Real-time loss projection metrics, risk mitigation credit proofs, and automated broker risk audit pack generation."
                  icon={Coins}
                />
              }
            />
            <Route path="agents" element={<AiAgentsPage />} />
            <Route path="alerts" element={<AlertsPage />} />
          </Route>

          {/* Fallback redirect */}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
