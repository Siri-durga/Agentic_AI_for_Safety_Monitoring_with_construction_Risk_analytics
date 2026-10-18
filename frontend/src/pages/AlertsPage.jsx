import React, { useState, useEffect } from 'react';
import {
  Bell,
  CheckCircle2,
  AlertTriangle,
  Info,
  ShieldAlert,
  Clock,
  Filter
} from 'lucide-react';
import { alertsApi, projectsApi } from '../api/client';

const AlertsPage = () => {
  const [alerts, setAlerts] = useState([]);
  const [projects, setProjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState('all'); // 'all', 'unread', 'critical'

  const fetchData = async () => {
    try {
      const [altRes, projRes] = await Promise.all([
        alertsApi.list(),
        projectsApi.list(),
      ]);
      setAlerts(altRes.data);
      setProjects(projRes.data);
    } catch (err) {
      console.error('Failed to load alerts:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  const handleMarkRead = async (id) => {
    try {
      await alertsApi.markRead(id);
      setAlerts((prev) =>
        prev.map((a) => (a.id === id ? { ...a, is_read: true } : a))
      );
    } catch (err) {
      alert('Failed to update alert status.');
    }
  };

  const getProjectName = (pid) => {
    if (!pid) return 'Portfolio Level';
    const p = projects.find((proj) => proj.id === pid);
    return p ? p.name : `Project #${pid}`;
  };

  const filteredAlerts = alerts.filter((a) => {
    if (filter === 'unread') return !a.is_read;
    if (filter === 'critical') return a.level === 'critical';
    return true;
  });

  return (
    <div className="space-y-8 animate-fadeIn">
      {/* Top Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-black text-slate-900 tracking-tight">
            Safety Notifications &amp; Alerts
          </h1>
          <p className="text-xs text-slate-500 mt-1">
            Real-time proactive escalations from IoT telemetry, weather spikes, and Site Risk Agent
          </p>
        </div>

        {/* Filter Pills */}
        <div className="flex items-center gap-2 p-1 bg-white border border-slate-200 rounded-xl shadow-sm text-xs font-bold">
          <button
            onClick={() => setFilter('all')}
            className={`px-3 py-1.5 rounded-lg transition-colors ${
              filter === 'all' ? 'bg-blue-600 text-white shadow-sm' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            All ({alerts.length})
          </button>
          <button
            onClick={() => setFilter('unread')}
            className={`px-3 py-1.5 rounded-lg transition-colors ${
              filter === 'unread' ? 'bg-blue-600 text-white shadow-sm' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            Unread ({alerts.filter((a) => !a.is_read).length})
          </button>
          <button
            onClick={() => setFilter('critical')}
            className={`px-3 py-1.5 rounded-lg transition-colors ${
              filter === 'critical' ? 'bg-red-600 text-white shadow-sm' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            Critical
          </button>
        </div>
      </div>

      {/* Alerts List */}
      <div className="space-y-3">
        {loading ? (
          <div className="py-16 text-center">
            <div className="w-8 h-8 border-4 border-blue-600 border-t-transparent rounded-full animate-spin mx-auto mb-2"></div>
            <p className="text-xs text-slate-500 font-semibold">Loading safety notifications...</p>
          </div>
        ) : filteredAlerts.length === 0 ? (
          <div className="p-12 text-center bg-white rounded-2xl border border-slate-200 space-y-3">
            <CheckCircle2 className="w-10 h-10 text-emerald-500 mx-auto" />
            <h3 className="text-sm font-bold text-slate-700">No active alerts</h3>
            <p className="text-xs text-slate-500 max-w-sm mx-auto">
              All safety thresholds are normal and there are no unacknowledged warnings.
            </p>
          </div>
        ) : (
          filteredAlerts.map((alert) => (
            <div
              key={alert.id}
              className={`p-5 rounded-2xl border transition-all flex flex-col sm:flex-row sm:items-center justify-between gap-4 ${
                !alert.is_read ? 'bg-white shadow-md border-slate-200' : 'bg-slate-50/70 border-slate-200/70 opacity-80'
              }`}
            >
              <div className="flex items-start gap-4">
                <div className={`p-2.5 rounded-xl shrink-0 ${
                  alert.level === 'critical'
                    ? 'bg-red-100 text-red-600'
                    : alert.level === 'warning'
                    ? 'bg-amber-100 text-amber-600'
                    : 'bg-blue-100 text-blue-600'
                }`}>
                  {alert.level === 'critical' ? (
                    <ShieldAlert className="w-5 h-5" />
                  ) : alert.level === 'warning' ? (
                    <AlertTriangle className="w-5 h-5" />
                  ) : (
                    <Info className="w-5 h-5" />
                  )}
                </div>

                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span className={`px-2 py-0.5 rounded text-[10px] font-black uppercase tracking-wider ${
                      alert.level === 'critical'
                        ? 'bg-red-100 text-red-800'
                        : alert.level === 'warning'
                        ? 'bg-amber-100 text-amber-800'
                        : 'bg-blue-100 text-blue-800'
                    }`}>
                      {alert.level}
                    </span>
                    <span className="text-xs font-semibold text-slate-600">
                      {getProjectName(alert.project_id)}
                    </span>
                    <span className="text-slate-300">•</span>
                    <span className="text-[11px] text-slate-400">
                      {new Date(alert.created_at).toLocaleString()}
                    </span>
                  </div>

                  <p className="text-sm font-bold text-slate-800 leading-snug">
                    {alert.message}
                  </p>
                </div>
              </div>

              {!alert.is_read ? (
                <button
                  onClick={() => handleMarkRead(alert.id)}
                  className="px-4 py-2 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-bold transition-colors shrink-0 self-start sm:self-auto"
                >
                  Mark as read
                </button>
              ) : (
                <span className="text-xs text-slate-400 font-semibold px-4 shrink-0">
                  Read
                </span>
              )}
            </div>
          ))
        )}
      </div>
    </div>
  );
};

export default AlertsPage;
