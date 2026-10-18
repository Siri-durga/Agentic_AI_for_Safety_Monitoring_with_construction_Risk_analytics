import React from 'react';
import { useLocation, Link } from 'react-router-dom';
import { Bell, ChevronRight, HardHat, ShieldCheck } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

const routeTitleMap = {
  '/app': 'Portfolio Overview',
  '/app/projects': 'Projects Management',
  '/app/site-risks': 'Site Risks & Hazard Detection',
  '/app/incidents': 'Safety Incidents Log',
  '/app/compliance': 'Compliance & Audits',
  '/app/insurance': 'Insurance & Underwriting Risk',
  '/app/agents': 'Agentic Risk Intelligence',
  '/app/alerts': 'Safety Notifications & Alerts',
};

const TopBar = ({ unreadCount = 0 }) => {
  const location = useLocation();
  const { user } = useAuth();
  const pageTitle = routeTitleMap[location.pathname] || 'Workspace';

  return (
    <header className="h-16 bg-white border-b border-slate-200 px-8 flex items-center justify-between shrink-0 shadow-sm/50">
      {/* Breadcrumbs */}
      <div className="flex items-center gap-2 text-sm">
        <span className="font-semibold text-slate-400 flex items-center gap-1.5">
          <HardHat className="w-4 h-4 text-blue-600" />
          <span>BuildSure AI</span>
        </span>
        <ChevronRight className="w-4 h-4 text-slate-300" />
        <span className="font-bold text-slate-800">{pageTitle}</span>
      </div>

      {/* Right controls */}
      <div className="flex items-center gap-4">
        {/* Environment status indicator */}
        <div className="hidden sm:flex items-center gap-2 px-3 py-1 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 text-xs font-semibold">
          <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
          <span>Site Risk Agent: Active</span>
        </div>

        {/* Notifications Bell */}
        <Link
          to="/app/alerts"
          className="relative p-2 rounded-xl text-slate-500 hover:text-slate-700 hover:bg-slate-100 transition-colors"
          title="Alerts and notifications"
        >
          <Bell className="w-5 h-5" />
          {unreadCount > 0 && (
            <span className="absolute top-1 right-1 w-4 h-4 rounded-full bg-red-500 text-white text-[10px] font-bold flex items-center justify-center animate-bounce">
              {unreadCount > 9 ? '9+' : unreadCount}
            </span>
          )}
        </Link>

        {/* User badge */}
        <div className="flex items-center gap-2.5 pl-3 border-l border-slate-200">
          <div className="w-8 h-8 rounded-full bg-blue-600 text-white flex items-center justify-center font-bold text-xs shadow-sm">
            {user?.name ? user.name.charAt(0).toUpperCase() : 'U'}
          </div>
          <span className="hidden md:inline text-xs font-bold text-slate-700">
            {user?.name || 'Safety Officer'}
          </span>
        </div>
      </div>
    </header>
  );
};

export default TopBar;
