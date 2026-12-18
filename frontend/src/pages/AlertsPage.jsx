import React, { useState, useEffect } from 'react';
import {
  Bell,
  CheckCircle2,
  AlertTriangle,
  Info,
  ShieldAlert,
  Clock,
  Filter,
  Repeat,
  Check
} from 'lucide-react';
import { alertsApi, projectsApi } from '../api/client';
import Modal from '../components/Modal';

const AlertsPage = () => {
  const [alerts, setAlerts] = useState([]);
  const [projects, setProjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState('all'); // 'all', 'open', 'critical', 'resolved'

  // Resolve modal state
  const [resolveTarget, setResolveTarget] = useState(null);
  const [resolutionNotes, setResolutionNotes] = useState('');
  const [resolving, setResolving] = useState(false);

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

  const handleAcknowledge = async (id) => {
    try {
      await alertsApi.acknowledge(id, { officer_name: 'Safety Officer Sarah Jenkins' });
      await fetchData();
    } catch (err) {
      alert('Failed to acknowledge alert.');
    }
  };

  const handleOpenResolve = (alertItem) => {
    setResolveTarget(alertItem);
    setResolutionNotes(`Violation addressed for worker ${alertItem.worker_id || 'site'}; corrective action completed.`);
  };

  const handleConfirmResolve = async () => {
    if (!resolveTarget) return;
    setResolving(true);
    try {
      await alertsApi.resolve(resolveTarget.id, {
        resolution_notes: resolutionNotes,
        officer_name: 'Safety Officer Sarah Jenkins'
      });
      setResolveTarget(null);
      await fetchData();
    } catch (err) {
      alert('Failed to resolve alert.');
    } finally {
      setResolving(false);
    }
  };

  const getProjectName = (pid) => {
    if (!pid) return 'Portfolio Level';
    const p = projects.find((proj) => proj.id === pid);
    return p ? p.name : `Project #${pid}`;
  };

  const filteredAlerts = alerts.filter((a) => {
    if (filter === 'open') return a.status === 'Open' || (!a.is_read && !a.status);
    if (filter === 'critical') return a.risk_level === 'High' || a.level === 'critical';
    if (filter === 'resolved') return a.status === 'Resolved';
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
            Real-time proactive escalations from IoT telemetry, PPE detection, and Site Risk Agent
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
            onClick={() => setFilter('open')}
            className={`px-3 py-1.5 rounded-lg transition-colors ${
              filter === 'open' ? 'bg-blue-600 text-white shadow-sm' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            Open ({alerts.filter((a) => a.status === 'Open' || (!a.status && !a.is_read)).length})
          </button>
          <button
            onClick={() => setFilter('critical')}
            className={`px-3 py-1.5 rounded-lg transition-colors ${
              filter === 'critical' ? 'bg-red-600 text-white shadow-sm' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            Critical
          </button>
          <button
            onClick={() => setFilter('resolved')}
            className={`px-3 py-1.5 rounded-lg transition-colors ${
              filter === 'resolved' ? 'bg-emerald-600 text-white shadow-sm' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            Resolved ({alerts.filter((a) => a.status === 'Resolved').length})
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
                alert.status === 'Open' || !alert.is_read
                  ? 'bg-white shadow-md border-slate-200'
                  : 'bg-slate-50/70 border-slate-200/70 opacity-90'
              }`}
            >
              <div className="flex items-start gap-4">
                <div className={`p-2.5 rounded-xl shrink-0 ${
                  alert.risk_level === 'High' || alert.level === 'critical'
                    ? 'bg-red-100 text-red-600'
                    : alert.risk_level === 'Medium' || alert.level === 'warning'
                    ? 'bg-amber-100 text-amber-600'
                    : 'bg-blue-100 text-blue-600'
                }`}>
                  {alert.risk_level === 'High' || alert.level === 'critical' ? (
                    <ShieldAlert className="w-5 h-5" />
                  ) : alert.risk_level === 'Medium' || alert.level === 'warning' ? (
                    <AlertTriangle className="w-5 h-5" />
                  ) : (
                    <Info className="w-5 h-5" />
                  )}
                </div>

                <div className="space-y-1.5">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className={`px-2 py-0.5 rounded text-[10px] font-black uppercase tracking-wider ${
                      alert.risk_level === 'High' || alert.level === 'critical'
                        ? 'bg-red-100 text-red-800'
                        : alert.risk_level === 'Medium' || alert.level === 'warning'
                        ? 'bg-amber-100 text-amber-800'
                        : 'bg-blue-100 text-blue-800'
                    }`}>
                      {alert.risk_level || alert.level}
                    </span>

                    {alert.status && (
                      <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                        alert.status === 'Open'
                          ? 'bg-rose-100 text-rose-700'
                          : alert.status === 'Acknowledged'
                          ? 'bg-amber-100 text-amber-700'
                          : 'bg-emerald-100 text-emerald-700'
                      }`}>
                        {alert.status}
                      </span>
                    )}

                    {alert.repeat_count > 1 && (
                      <span className="px-2 py-0.5 rounded bg-blue-100 text-blue-800 text-[10px] font-bold flex items-center gap-1">
                        <Repeat className="w-3 h-3" /> {alert.repeat_count}x Detections
                      </span>
                    )}

                    {alert.worker_id && (
                      <span className="text-xs font-bold text-slate-800">
                        Worker: {alert.worker_id}
                      </span>
                    )}

                    {alert.zone && (
                      <span className="text-xs text-slate-500 font-semibold">
                        ({alert.zone})
                      </span>
                    )}

                    <span className="text-slate-300">•</span>
                    <span className="text-[11px] text-slate-400">
                      {new Date(alert.created_at).toLocaleString()}
                    </span>
                  </div>

                  <p className="text-sm font-bold text-slate-800 leading-snug">
                    {alert.message}
                  </p>

                  {alert.recommended_action && (
                    <p className="text-xs text-slate-600">
                      <strong>Recommended:</strong> {alert.recommended_action}
                    </p>
                  )}

                  {alert.resolution_notes && (
                    <p className="text-xs text-emerald-700 font-semibold">
                      ✓ Resolved: {alert.resolution_notes}
                    </p>
                  )}
                </div>
              </div>

              {/* Status Action Buttons */}
              <div className="flex items-center gap-2 shrink-0 self-start sm:self-auto">
                {alert.status === 'Open' && (
                  <button
                    onClick={() => handleAcknowledge(alert.id)}
                    className="px-3 py-1.5 bg-amber-500 hover:bg-amber-600 text-white rounded-xl text-xs font-bold transition-colors shadow-sm"
                  >
                    Acknowledge
                  </button>
                )}

                {alert.status !== 'Resolved' && (
                  <button
                    onClick={() => handleOpenResolve(alert)}
                    className="px-3 py-1.5 bg-emerald-600 hover:bg-emerald-700 text-white rounded-xl text-xs font-bold transition-colors shadow-sm"
                  >
                    Resolve
                  </button>
                )}

                {alert.status === 'Resolved' && (
                  <span className="text-xs font-bold text-emerald-600 px-3 flex items-center gap-1">
                    <CheckCircle2 className="w-4 h-4" /> Resolved
                  </span>
                )}
              </div>
            </div>
          ))
        )}
      </div>

      {/* RESOLUTION MODAL */}
      <Modal
        isOpen={Boolean(resolveTarget)}
        onClose={() => setResolveTarget(null)}
        title={`Resolve Alert #${resolveTarget?.id}`}
      >
        <div className="space-y-4">
          <p className="text-xs text-slate-500">
            Document corrective safety actions. Resolved alerts remain in historical audits.
          </p>
          <div>
            <label className="block text-xs font-bold text-slate-700 mb-1">Resolution Notes</label>
            <textarea
              rows={3}
              value={resolutionNotes}
              onChange={(e) => setResolutionNotes(e.target.value)}
              className="w-full text-xs font-semibold px-3 py-2 border border-slate-300 rounded-xl focus:ring-2 focus:ring-blue-500 focus:outline-none"
              required
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button
              onClick={() => setResolveTarget(null)}
              className="px-4 py-2 border border-slate-300 rounded-xl text-xs font-bold text-slate-700 hover:bg-slate-50"
            >
              Cancel
            </button>
            <button
              disabled={resolving || !resolutionNotes.trim()}
              onClick={handleConfirmResolve}
              className="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white rounded-xl text-xs font-bold"
            >
              {resolving ? 'Resolving...' : 'Confirm Resolution'}
            </button>
          </div>
        </div>
      </Modal>
    </div>
  );
};

export default AlertsPage;
