import React from 'react';
import { NavLink, useNavigate } from 'react-router-dom';
import {
  LayoutDashboard,
  FolderKanban,
  AlertTriangle,
  ShieldAlert,
  FileCheck2,
  Coins,
  Bot,
  Bell,
  LogOut,
  HardHat,
  Camera,
  Users
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';

const navItems = [
  { name: 'Overview', path: '/app', icon: LayoutDashboard },
  { name: 'Safety Monitoring', path: '/app/safety-monitoring', icon: ShieldAlert },
  { name: 'Projects', path: '/app/projects', icon: FolderKanban },
  { name: 'Site Risks', path: '/app/site-risks', icon: AlertTriangle },
  { name: 'AI Vision', path: '/app/vision', icon: Camera },
  { name: 'Safety Incidents', path: '/app/incidents', icon: HardHat },
  { name: 'Compliance', path: '/app/agents/safety_compliance', icon: FileCheck2 },
  { name: 'Insurance', path: '/app/agents/insurance_risk', icon: Coins },
  { name: 'AI Agents', path: '/app/agents', icon: Bot },
  { name: 'Alerts', path: '/app/alerts', icon: Bell },
];

const Sidebar = ({ unreadCount = 0 }) => {
  const { logout, user } = useAuth();
  const navigate = useNavigate();

  const handleSignOut = () => {
    logout();
    navigate('/login');
  };

  const isAdmin = user?.role?.toLowerCase() === 'admin';
  const items = isAdmin
    ? [...navItems, { name: 'User Access', path: '/app/admin/users', icon: Users }]
    : navItems;

  return (
    <aside className="w-64 bg-navy-950 text-slate-300 flex flex-col shrink-0 border-r border-slate-800 select-none">
      {/* Brand Header */}
      <div className="h-16 flex items-center px-6 gap-3 border-b border-slate-800/80 bg-navy-900/40">
        <div className="w-9 h-9 rounded-xl bg-blue-600 flex items-center justify-center text-white shadow-md shadow-blue-500/20">
          <HardHat className="w-5 h-5" />
        </div>
        <div>
          <span className="font-extrabold text-base text-white tracking-tight flex items-center gap-1.5">
            BuildSure <span className="text-blue-400 font-semibold text-xs px-1.5 py-0.5 rounded bg-blue-500/10 border border-blue-500/20">AI</span>
          </span>
          <span className="text-[10px] text-slate-400 block -mt-0.5 tracking-wider uppercase font-semibold">
            Risk Intelligence
          </span>
        </div>
      </div>

      {/* Navigation Links */}
      <nav className="flex-1 px-3 py-6 space-y-1.5 overflow-y-auto">
        <div className="px-3 pb-2 text-[11px] font-bold uppercase tracking-wider text-slate-500">
          Main Workspace
        </div>
        {items.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.name}
              to={item.path}
              end={item.path === '/app' || item.path === '/app/agents'}
              className={({ isActive }) =>
                `flex items-center justify-between px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all duration-150 ${
                  isActive
                    ? 'bg-blue-600 text-white font-semibold shadow-md shadow-blue-600/25'
                    : 'text-slate-400 hover:text-slate-100 hover:bg-slate-800/60'
                }`
              }
            >
              <div className="flex items-center gap-3">
                <Icon className="w-4 h-4 shrink-0" />
                <span>{item.name}</span>
              </div>
              <div className="flex items-center gap-2">
                {item.name === 'Alerts' && unreadCount > 0 && (
                  <span className="px-2 py-0.5 text-xs font-bold bg-red-500 text-white rounded-full">
                    {unreadCount}
                  </span>
                )}
              </div>
            </NavLink>
          );
        })}
      </nav>

      {/* User profile & sign out */}
      <div className="p-4 border-t border-slate-800/80 bg-navy-900/60">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2.5 min-w-0">
            <div className="w-8 h-8 rounded-full bg-blue-600/20 text-blue-400 border border-blue-500/30 flex items-center justify-center font-bold text-xs shrink-0">
              {user?.name ? user.name.charAt(0).toUpperCase() : 'U'}
            </div>
            <div className="min-w-0">
              <p className="text-xs font-semibold text-slate-200 truncate">{user?.name || 'Safety Officer'}</p>
              <p className="text-[10px] text-blue-400 font-semibold truncate">{user?.role || 'User'}</p>
            </div>
          </div>
          <button
            onClick={handleSignOut}
            title="Sign out"
            className="p-1.5 rounded-lg text-slate-400 hover:text-red-400 hover:bg-slate-800/80 transition-colors"
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>
      </div>
    </aside>
  );
};

export default Sidebar;
