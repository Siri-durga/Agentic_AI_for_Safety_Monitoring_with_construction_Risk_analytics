import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import {
  ShieldAlert,
  AlertTriangle,
  CheckCircle2,
  Users,
  HardHat,
  MapPin,
  Clock,
  Filter,
  RefreshCw,
  Plus,
  Info,
  XCircle,
  Eye,
  Check,
  ShieldCheck,
  AlertCircle,
  Layers,
  ArrowRight,
  ChevronRight,
  TrendingUp,
  Activity,
  History,
  Repeat,
  Camera
} from 'lucide-react';
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell, PieChart, Pie
} from 'recharts';
import { safetyAnalyticsApi, safetyEventsApi, alertsApi, projectsApi } from '../api/client';
import Modal from '../components/Modal';

const RISK_COLORS = {
  High: '#ef4444',
  Medium: '#f59e0b',
  Low: '#10b981'
};

const SafetyMonitoringPage = () => {
  // Analytics and Alerts state
  const [analytics, setAnalytics] = useState(null);
  const [alerts, setAlerts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [backendError, setBackendError] = useState(null);

  // Filters state
  const [selectedZone, setSelectedZone] = useState('');
  const [selectedRisk, setSelectedRisk] = useState('');
  const [selectedCategory, setSelectedCategory] = useState('');
  const [selectedWorker, setSelectedWorker] = useState('');
  const [selectedStatus, setSelectedStatus] = useState('all');

  // Active tab inside management: 'alerts' vs 'no_alerts' vs 'history'
  const [activeTab, setActiveTab] = useState('alerts');

  // Simulation / Event Ingestion Modal
  const [isSimulateModalOpen, setIsSimulateModalOpen] = useState(false);
  const [simProject, setSimProject] = useState('1');
  const [simWorker, setSimWorker] = useState('W-104');
  const [simZone, setSimZone] = useState('Zone B - Scaffold Level 4');
  const [simCategory, setSimCategory] = useState('Missing safety helmet');
  const [simRisk, setSimRisk] = useState('High');
  const [simulating, setSimulating] = useState(false);
  const [simulateResult, setSimulateResult] = useState(null);

  // Resolution Modal
  const [resolveModalAlert, setResolveModalAlert] = useState(null);
  const [resolutionNotes, setResolutionNotes] = useState('');
  const [resolving, setResolving] = useState(false);

  const fetchDashboardData = async () => {
    setBackendError(null);
    try {
      const params = {};
      if (selectedZone) params.zone = selectedZone;
      if (selectedRisk) params.risk_level = selectedRisk;
      if (selectedCategory) params.violation_category = selectedCategory;
      if (selectedWorker) params.worker_id = selectedWorker;
      if (selectedStatus && selectedStatus !== 'all') params.alert_status = selectedStatus;

      const [analyticsRes, alertsRes] = await Promise.all([
        safetyAnalyticsApi.getAnalytics(params),
        alertsApi.list(params),
      ]);

      setAnalytics(analyticsRes.data);
      setAlerts(alertsRes.data || []);
    } catch (err) {
      console.error('Failed to load safety monitoring data:', err);
      setBackendError(
        err.response?.data?.detail ||
        err.message ||
        'Could not connect to the BuildSure AI backend server. Please verify the service is running.'
      );
      setAnalytics(null);
      setAlerts([]);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  useEffect(() => {
    fetchDashboardData();
  }, [selectedZone, selectedRisk, selectedCategory, selectedWorker, selectedStatus]);

  const handleRefresh = () => {
    setRefreshing(true);
    fetchDashboardData();
  };

  const handleResetFilters = () => {
    setSelectedZone('');
    setSelectedRisk('');
    setSelectedCategory('');
    setSelectedWorker('');
    setSelectedStatus('all');
  };

  const handleAcknowledgeAlert = async (alertId) => {
    try {
      await alertsApi.acknowledge(alertId);
      await fetchDashboardData();
    } catch (err) {
      alert(err.response?.data?.detail || 'Failed to acknowledge alert.');
    }
  };

  const handleOpenResolveModal = (alertItem) => {
    setResolveModalAlert(alertItem);
    setResolutionNotes(`Violation addressed on-site with worker ${alertItem.worker_id}; corrective measure verified in ${alertItem.zone}.`);
  };

  const handleConfirmResolve = async () => {
    if (!resolveModalAlert) return;
    setResolving(true);
    try {
      await alertsApi.resolve(resolveModalAlert.id, {
        resolution_notes: resolutionNotes,
        officer_name: 'Safety Officer Sarah Jenkins'
      });
      setResolveModalAlert(null);
      await fetchDashboardData();
    } catch (err) {
      alert(err.response?.data?.detail || 'Failed to resolve alert.');
    } finally {
      setResolving(false);
    }
  };

  const handleSimulateSubmit = async (e) => {
    e.preventDefault();
    setSimulating(true);
    setSimulateResult(null);
    try {
      const res = await safetyEventsApi.create({
        project_id: parseInt(simProject),
        worker_id: simWorker,
        zone: simZone,
        violation_category: simCategory,
        risk_level: simRisk,
        source: 'sample_simulation'
      });
      setSimulateResult(res.data);
      await fetchDashboardData();
    } catch (err) {
      alert(err.response?.data?.detail || 'Event submission failed.');
    } finally {
      setSimulating(false);
    }
  };

  // Filter count helper
  const activeFilterCount = [
    selectedZone,
    selectedRisk,
    selectedCategory,
    selectedWorker,
    selectedStatus !== 'all' ? selectedStatus : null
  ].filter(Boolean).length;

  return (
    <div className="space-y-8 animate-fadeIn">
      {/* 1. TOP HEADER & TELEMETRY CONTROLS */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 pb-2 border-b border-slate-200">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-black text-slate-900 tracking-tight flex items-center gap-2">
              <ShieldAlert className="w-7 h-7 text-blue-600" />
              <span>Construction Safety Monitoring &amp; Risk Analytics</span>
            </h1>
            <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-blue-100 text-blue-800 border border-blue-200">
              Milestone 2
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-1">
            Real-time PPE compliance, worker behavior intelligence, duplicate-safe alerting, and dynamic site analytics.
          </p>
        </div>

        <div className="flex items-center gap-2.5 flex-wrap">
          {/* Real AI Vision Data Mode Badge */}
          <div className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-emerald-50 border border-emerald-200 text-[11px] font-bold text-emerald-800">
            <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
            <span>Live AI Vision Telemetry</span>
          </div>

          {/* Trigger Ingestion / Simulator Modal */}
          <Link
            to="/app/vision"
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-bold shadow-md shadow-blue-500/20 transition-colors"
          >
            <Camera className="w-4 h-4" />
            <span>Upload Photo to AI Vision</span>
          </Link>

          {/* Refresh Button */}
          <button
            onClick={handleRefresh}
            disabled={refreshing}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-white hover:bg-slate-50 border border-slate-200 text-xs font-bold text-slate-700 shadow-sm transition-colors"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${refreshing ? 'animate-spin text-blue-600' : ''}`} />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {/* 2. BACKEND FAILURE HANDLING (Section 10) */}
      {backendError && (
        <div className="bg-red-50 border-2 border-red-300 rounded-2xl p-6 text-red-900 shadow-sm flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
          <div className="flex items-start gap-3">
            <XCircle className="w-6 h-6 text-red-600 shrink-0 mt-0.5" />
            <div>
              <h3 className="text-sm font-extrabold text-red-900">Backend Connection Error</h3>
              <p className="text-xs text-red-700 mt-1 max-w-2xl leading-relaxed">
                {backendError}
              </p>
              <p className="text-[11px] text-red-600 mt-1 font-semibold">
                BuildSure AI strictly computes analytics from actual stored events and refuses to display fabricated zero statistics during an outage.
              </p>
            </div>
          </div>
          <button
            onClick={handleRefresh}
            className="px-4 py-2 bg-red-600 hover:bg-red-700 text-white rounded-xl text-xs font-bold transition-colors shrink-0 shadow-sm"
          >
            Retry Connection
          </button>
        </div>
      )}

      {/* 3. MULTI-DIMENSIONAL FILTER CONTROLS */}
      <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-4">
        <div className="flex items-center justify-between flex-wrap gap-2">
          <div className="flex items-center gap-2 text-xs font-bold text-slate-700">
            <Filter className="w-4 h-4 text-blue-600" />
            <span>Multi-Dimensional Safety Filters</span>
            {activeFilterCount > 0 && (
              <span className="px-2 py-0.5 text-[10px] font-extrabold bg-blue-600 text-white rounded-full">
                {activeFilterCount} active
              </span>
            )}
          </div>
          {activeFilterCount > 0 && (
            <button
              onClick={handleResetFilters}
              className="text-xs font-bold text-blue-600 hover:text-blue-800 transition-colors"
            >
              Reset Filters
            </button>
          )}
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-3">
          {/* Filter 1: Zone */}
          <div>
            <label className="block text-[11px] font-bold text-slate-500 uppercase tracking-wider mb-1">
              Construction Zone
            </label>
            <select
              value={selectedZone}
              onChange={(e) => setSelectedZone(e.target.value)}
              className="w-full text-xs font-semibold bg-slate-50 border border-slate-200 rounded-xl px-3 py-2 text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value="">All Construction Zones</option>
              {analytics?.filter_options?.zones?.map((z) => (
                <option key={z} value={z}>{z}</option>
              ))}
            </select>
          </div>

          {/* Filter 2: Risk Level */}
          <div>
            <label className="block text-[11px] font-bold text-slate-500 uppercase tracking-wider mb-1">
              Risk Level
            </label>
            <select
              value={selectedRisk}
              onChange={(e) => setSelectedRisk(e.target.value)}
              className="w-full text-xs font-semibold bg-slate-50 border border-slate-200 rounded-xl px-3 py-2 text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value="">All Risk Levels</option>
              <option value="High">High Risk Only</option>
              <option value="Medium">Medium Risk Only</option>
              <option value="Low">Low Risk Only</option>
            </select>
          </div>

          {/* Filter 3: Category */}
          <div>
            <label className="block text-[11px] font-bold text-slate-500 uppercase tracking-wider mb-1">
              Violation Category
            </label>
            <select
              value={selectedCategory}
              onChange={(e) => setSelectedCategory(e.target.value)}
              className="w-full text-xs font-semibold bg-slate-50 border border-slate-200 rounded-xl px-3 py-2 text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value="">All Violation Categories</option>
              {analytics?.filter_options?.categories?.map((c) => (
                <option key={c} value={c}>{c}</option>
              ))}
            </select>
          </div>

          {/* Filter 4: Worker ID */}
          <div>
            <label className="block text-[11px] font-bold text-slate-500 uppercase tracking-wider mb-1">
              Worker ID
            </label>
            <select
              value={selectedWorker}
              onChange={(e) => setSelectedWorker(e.target.value)}
              className="w-full text-xs font-semibold bg-slate-50 border border-slate-200 rounded-xl px-3 py-2 text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value="">All Workers</option>
              {analytics?.filter_options?.workers?.map((w) => (
                <option key={w} value={w}>{w}</option>
              ))}
            </select>
          </div>

          {/* Filter 5: Alert Status */}
          <div>
            <label className="block text-[11px] font-bold text-slate-500 uppercase tracking-wider mb-1">
              Alert Status
            </label>
            <select
              value={selectedStatus}
              onChange={(e) => setSelectedStatus(e.target.value)}
              className="w-full text-xs font-semibold bg-slate-50 border border-slate-200 rounded-xl px-3 py-2 text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value="all">All Alert Statuses</option>
              <option value="Open">Open</option>
              <option value="Acknowledged">Acknowledged</option>
              <option value="Resolved">Resolved</option>
            </select>
          </div>
        </div>
      </div>

      {/* LOADING STATE */}
      {loading && !analytics && (
        <div className="flex flex-col items-center justify-center min-h-[40vh] space-y-3">
          <div className="w-10 h-10 border-4 border-blue-600 border-t-transparent rounded-full animate-spin"></div>
          <p className="text-xs font-semibold text-slate-500">Calculating safety telemetry and dynamic KPIs...</p>
        </div>
      )}

      {/* DASHBOARD CONTENT (WHEN LOADED) */}
      {!loading && analytics && (
        <>
          {/* 4. OVERALL SAFETY KPIS (10 SUMMARY CARDS) */}
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 xl:grid-cols-10 gap-3">
            {/* KPI 0: Total AI Vision Analyses */}
            <div className="bg-white p-4 rounded-2xl border border-blue-200 bg-blue-50/20 shadow-sm flex flex-col justify-between">
              <span className="text-[11px] font-bold text-blue-600 uppercase tracking-wider">Vision Analyses</span>
              <div className="mt-2 flex items-baseline justify-between">
                <span className="text-2xl font-black text-blue-700">{analytics.kpis.total_vision_analyses ?? 0}</span>
                <Camera className="w-4 h-4 text-blue-500" />
              </div>
            </div>

            {/* KPI 1: Total Violations */}
            <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-sm flex flex-col justify-between">
              <span className="text-[11px] font-bold text-slate-500 uppercase tracking-wider">Total Violations</span>
              <div className="mt-2 flex items-baseline justify-between">
                <span className="text-2xl font-black text-slate-900">{analytics.kpis.total_violations}</span>
                <ShieldAlert className="w-4 h-4 text-slate-400" />
              </div>
            </div>

            {/* KPI 2: Unique Workers */}
            <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-sm flex flex-col justify-between">
              <span className="text-[11px] font-bold text-slate-500 uppercase tracking-wider">Unique Workers</span>
              <div className="mt-2 flex items-baseline justify-between">
                <span className="text-2xl font-black text-slate-900">{analytics.kpis.unique_workers}</span>
                <Users className="w-4 h-4 text-blue-500" />
              </div>
            </div>

            {/* KPI 3: High Risk */}
            <div className="bg-white p-4 rounded-2xl border border-red-200 bg-red-50/20 shadow-sm flex flex-col justify-between">
              <span className="text-[11px] font-bold text-red-600 uppercase tracking-wider">High Risk</span>
              <div className="mt-2 flex items-baseline justify-between">
                <span className="text-2xl font-black text-red-600">{analytics.kpis.high_risk_count}</span>
                <AlertTriangle className="w-4 h-4 text-red-500" />
              </div>
            </div>

            {/* KPI 4: Medium Risk */}
            <div className="bg-white p-4 rounded-2xl border border-amber-200 bg-amber-50/20 shadow-sm flex flex-col justify-between">
              <span className="text-[11px] font-bold text-amber-700 uppercase tracking-wider">Medium Risk</span>
              <div className="mt-2 flex items-baseline justify-between">
                <span className="text-2xl font-black text-amber-700">{analytics.kpis.medium_risk_count}</span>
                <AlertCircle className="w-4 h-4 text-amber-500" />
              </div>
            </div>

            {/* KPI 5: Low Risk */}
            <div className="bg-white p-4 rounded-2xl border border-emerald-200 bg-emerald-50/20 shadow-sm flex flex-col justify-between">
              <span className="text-[11px] font-bold text-emerald-700 uppercase tracking-wider">Low Risk</span>
              <div className="mt-2 flex items-baseline justify-between">
                <span className="text-2xl font-black text-emerald-700">{analytics.kpis.low_risk_count}</span>
                <ShieldCheck className="w-4 h-4 text-emerald-500" />
              </div>
            </div>

            {/* KPI 6: Open Alerts */}
            <div className="bg-white p-4 rounded-2xl border border-rose-200 shadow-sm flex flex-col justify-between">
              <span className="text-[11px] font-bold text-rose-600 uppercase tracking-wider">Open Alerts</span>
              <div className="mt-2 flex items-baseline justify-between">
                <span className="text-2xl font-black text-rose-600">{analytics.kpis.open_alerts}</span>
                <span className="w-2.5 h-2.5 rounded-full bg-rose-500 animate-pulse"></span>
              </div>
            </div>

            {/* KPI 7: Acknowledged */}
            <div className="bg-white p-4 rounded-2xl border border-amber-200 shadow-sm flex flex-col justify-between">
              <span className="text-[11px] font-bold text-amber-700 uppercase tracking-wider">Acknowledged</span>
              <div className="mt-2 flex items-baseline justify-between">
                <span className="text-2xl font-black text-amber-700">{analytics.kpis.acknowledged_alerts}</span>
                <Clock className="w-4 h-4 text-amber-500" />
              </div>
            </div>

            {/* KPI 8: Resolved */}
            <div className="bg-white p-4 rounded-2xl border border-emerald-200 shadow-sm flex flex-col justify-between">
              <span className="text-[11px] font-bold text-emerald-700 uppercase tracking-wider">Resolved</span>
              <div className="mt-2 flex items-baseline justify-between">
                <span className="text-2xl font-black text-emerald-700">{analytics.kpis.resolved_alerts}</span>
                <CheckCircle2 className="w-4 h-4 text-emerald-500" />
              </div>
            </div>

            {/* KPI 9: Repeat Violators */}
            <div className="bg-white p-4 rounded-2xl border border-purple-200 bg-purple-50/20 shadow-sm flex flex-col justify-between">
              <span className="text-[11px] font-bold text-purple-700 uppercase tracking-wider">Repeat Violators</span>
              <div className="mt-2 flex items-baseline justify-between">
                <span className="text-2xl font-black text-purple-700">{analytics.kpis.repeat_workers_count}</span>
                <Repeat className="w-4 h-4 text-purple-500" />
              </div>
            </div>
          </div>

          {/* 5. TOP ZONE HIGHLIGHT BANNER & CONSTRUCTION ZONE RANKING */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* TOP ZONE HIGHLIGHT CARD */}
            <div className="bg-gradient-to-br from-navy-950 via-slate-900 to-navy-900 text-white rounded-2xl p-6 shadow-xl border border-slate-800 flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between pb-3 border-b border-slate-800">
                  <span className="text-[11px] font-extrabold uppercase tracking-wider text-rose-400 flex items-center gap-1.5">
                    <AlertTriangle className="w-4 h-4" />
                    Highest Violation Zone
                  </span>
                  <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-rose-500/20 text-rose-300 border border-rose-500/30">
                    Priority Focal Point
                  </span>
                </div>
                <h2 className="text-xl font-black text-white mt-4 tracking-tight">
                  {analytics.zone_analysis.highest_violation_zone}
                </h2>
                <p className="text-xs text-slate-400 mt-2 leading-relaxed">
                  Identified by automated risk analytics as the sector with the highest concentration of safety infractions. Heightened supervisory monitoring active.
                </p>
              </div>

              <div className="mt-6 pt-4 border-t border-slate-800 flex items-center justify-between">
                <div>
                  <span className="text-[10px] text-slate-400 font-semibold uppercase">Total Zone Infractions</span>
                  <p className="text-3xl font-black text-rose-400">{analytics.zone_analysis.highest_zone_count}</p>
                </div>
                <div className="text-right">
                  <span className="text-[10px] text-slate-400 font-semibold uppercase">Top Infraction</span>
                  <p className="text-xs font-bold text-slate-200 mt-0.5">
                    {analytics.zone_analysis.by_zone[0]?.most_common_violation || 'Missing safety helmet'}
                  </p>
                </div>
              </div>
            </div>

            {/* ZONE RANKING TABLE */}
            <div className="lg:col-span-2 bg-white rounded-2xl border border-slate-200 p-6 shadow-sm flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between pb-3 border-b border-slate-100">
                  <h3 className="text-sm font-extrabold text-slate-900 flex items-center gap-2">
                    <MapPin className="w-4 h-4 text-blue-600" />
                    <span>Construction Zone Violation Ranking</span>
                  </h3>
                  <span className="text-xs text-slate-500">Sorted by cumulative violations</span>
                </div>

                <div className="mt-4 overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-slate-200 text-[11px] font-bold text-slate-400 uppercase tracking-wider">
                        <th className="pb-2">Zone</th>
                        <th className="pb-2 text-center">Total</th>
                        <th className="pb-2 text-center">High</th>
                        <th className="pb-2 text-center">Med</th>
                        <th className="pb-2 text-center">Low</th>
                        <th className="pb-2">Primary Infraction</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {analytics.zone_analysis.by_zone.map((z, idx) => (
                        <tr key={z.zone} className="hover:bg-slate-50/70 transition-colors">
                          <td className="py-2.5 font-bold text-slate-800 flex items-center gap-2">
                            <span className={`w-5 h-5 rounded-full flex items-center justify-center text-[10px] font-black ${
                              idx === 0 ? 'bg-rose-100 text-rose-700' : 'bg-slate-100 text-slate-600'
                            }`}>
                              {idx + 1}
                            </span>
                            <span>{z.zone}</span>
                          </td>
                          <td className="py-2.5 text-center font-extrabold text-slate-900">{z.total_violations}</td>
                          <td className="py-2.5 text-center font-bold text-red-600">{z.high_risk}</td>
                          <td className="py-2.5 text-center font-semibold text-amber-600">{z.medium_risk}</td>
                          <td className="py-2.5 text-center font-semibold text-emerald-600">{z.low_risk}</td>
                          <td className="py-2.5 text-slate-600 truncate max-w-[180px]">{z.most_common_violation}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          </div>

          {/* 6. VIOLATION ANALYSIS & RISK DISTRIBUTION CHARTS */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* VIOLATION FREQUENCY BAR CHART */}
            <div className="lg:col-span-2 bg-white rounded-2xl border border-slate-200 p-6 shadow-sm">
              <div className="flex items-center justify-between pb-3 border-b border-slate-100">
                <h3 className="text-sm font-extrabold text-slate-900 flex items-center gap-2">
                  <HardHat className="w-4 h-4 text-blue-600" />
                  <span>Violation Category Distribution</span>
                </h3>
                <span className="text-xs text-slate-500 font-semibold">
                  Most Frequent: <strong className="text-blue-600">{analytics.violation_analysis.most_frequent_violation}</strong>
                </span>
              </div>

              <div className="h-64 mt-4">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={analytics.violation_analysis.by_category}
                    layout="vertical"
                    margin={{ top: 5, right: 30, left: 40, bottom: 5 }}
                  >
                    <XAxis type="number" />
                    <YAxis type="category" dataKey="category" width={140} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="count" name="Violations" fill="#3b82f6" radius={[0, 6, 6, 0]}>
                      {analytics.violation_analysis.by_category.map((entry, index) => (
                        <Cell
                          key={`cell-${index}`}
                          fill={index === 0 ? '#ef4444' : index === 1 ? '#f59e0b' : '#3b82f6'}
                        />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* RISK LEVEL BREAKDOWN */}
            <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm flex flex-col justify-between">
              <div>
                <h3 className="text-sm font-extrabold text-slate-900 pb-3 border-b border-slate-100 flex items-center gap-2">
                  <Activity className="w-4 h-4 text-blue-600" />
                  <span>Risk Severity Distribution</span>
                </h3>

                <div className="mt-4 space-y-4">
                  {/* High */}
                  <div>
                    <div className="flex justify-between text-xs font-bold text-slate-700 mb-1">
                      <span className="flex items-center gap-1.5 text-red-600">
                        <span className="w-2.5 h-2.5 rounded-full bg-red-500"></span> High Risk
                      </span>
                      <span>
                        {analytics.kpis.high_risk_count} (
                        {analytics.kpis.total_violations > 0
                          ? Math.round((analytics.kpis.high_risk_count / analytics.kpis.total_violations) * 100)
                          : 0}
                        %)
                      </span>
                    </div>
                    <div className="w-full h-2.5 bg-slate-100 rounded-full overflow-hidden">
                      <div
                        className="h-full bg-red-500 rounded-full"
                        style={{
                          width: `${analytics.kpis.total_violations > 0 ? (analytics.kpis.high_risk_count / analytics.kpis.total_violations) * 100 : 0}%`
                        }}
                      />
                    </div>
                  </div>

                  {/* Medium */}
                  <div>
                    <div className="flex justify-between text-xs font-bold text-slate-700 mb-1">
                      <span className="flex items-center gap-1.5 text-amber-600">
                        <span className="w-2.5 h-2.5 rounded-full bg-amber-500"></span> Medium Risk
                      </span>
                      <span>
                        {analytics.kpis.medium_risk_count} (
                        {analytics.kpis.total_violations > 0
                          ? Math.round((analytics.kpis.medium_risk_count / analytics.kpis.total_violations) * 100)
                          : 0}
                        %)
                      </span>
                    </div>
                    <div className="w-full h-2.5 bg-slate-100 rounded-full overflow-hidden">
                      <div
                        className="h-full bg-amber-500 rounded-full"
                        style={{
                          width: `${analytics.kpis.total_violations > 0 ? (analytics.kpis.medium_risk_count / analytics.kpis.total_violations) * 100 : 0}%`
                        }}
                      />
                    </div>
                  </div>

                  {/* Low */}
                  <div>
                    <div className="flex justify-between text-xs font-bold text-slate-700 mb-1">
                      <span className="flex items-center gap-1.5 text-emerald-600">
                        <span className="w-2.5 h-2.5 rounded-full bg-emerald-500"></span> Low Risk
                      </span>
                      <span>
                        {analytics.kpis.low_risk_count} (
                        {analytics.kpis.total_violations > 0
                          ? Math.round((analytics.kpis.low_risk_count / analytics.kpis.total_violations) * 100)
                          : 0}
                        %)
                      </span>
                    </div>
                    <div className="w-full h-2.5 bg-slate-100 rounded-full overflow-hidden">
                      <div
                        className="h-full bg-emerald-500 rounded-full"
                        style={{
                          width: `${analytics.kpis.total_violations > 0 ? (analytics.kpis.low_risk_count / analytics.kpis.total_violations) * 100 : 0}%`
                        }}
                      />
                    </div>
                  </div>
                </div>
              </div>

              <div className="p-3 bg-slate-50 rounded-xl border border-slate-100 mt-6 text-[11px] text-slate-600 leading-relaxed">
                <strong>Decision Engine Note:</strong> High risk triggers instant officer dispatch. Medium risk follows zone/repeat escalation rules. Low risk is recorded for longitudinal trend monitoring.
              </div>
            </div>
          </div>

          {/* 7. FREQUENTLY AFFECTED WORKERS & REPEAT OFFENDERS */}
          <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100">
              <div>
                <h3 className="text-sm font-extrabold text-slate-900 flex items-center gap-2">
                  <Users className="w-4 h-4 text-blue-600" />
                  <span>Frequently Affected Workers &amp; Repeat Offender Analysis</span>
                </h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  Identifies personnel who may require personalized PPE refitting or safety protocol refresher training.
                </p>
              </div>
              <span className="px-3 py-1 bg-purple-50 text-purple-700 border border-purple-200 rounded-full text-xs font-bold">
                {analytics.violation_analysis.repeat_violators.length} Repeat Offenders
              </span>
            </div>

            <div className="mt-4 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-200 text-[11px] font-bold text-slate-400 uppercase tracking-wider">
                    <th className="pb-2">Worker ID</th>
                    <th className="pb-2 text-center">Total Infractions</th>
                    <th className="pb-2 text-center">High Risk</th>
                    <th className="pb-2 text-center">Medium Risk</th>
                    <th className="pb-2">Primary Zone</th>
                    <th className="pb-2">Observed Categories</th>
                    <th className="pb-2 text-right">Offender Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {analytics.violation_analysis.most_affected_workers.map((worker) => (
                    <tr key={worker.worker_id} className="hover:bg-slate-50/70 transition-colors">
                      <td className="py-2.5 font-extrabold text-slate-900">{worker.worker_id}</td>
                      <td className="py-2.5 text-center font-bold text-slate-900">{worker.violation_count}</td>
                      <td className="py-2.5 text-center font-bold text-red-600">{worker.high_risk}</td>
                      <td className="py-2.5 text-center font-semibold text-amber-600">{worker.medium_risk}</td>
                      <td className="py-2.5 text-slate-700">{worker.primary_zone}</td>
                      <td className="py-2.5 text-slate-500 truncate max-w-[220px]">
                        {worker.categories.join(', ')}
                      </td>
                      <td className="py-2.5 text-right">
                        {worker.is_repeat_offender ? (
                          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[10px] font-extrabold bg-purple-100 text-purple-700 border border-purple-200">
                            <Repeat className="w-3 h-3" /> Repeat ({worker.violation_count}x)
                          </span>
                        ) : (
                          <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-semibold bg-slate-100 text-slate-600">
                            Single Event
                          </span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* 8. ALERT MANAGEMENT & NO-ALERT TABS (Section 4, 5, 7) */}
          <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-6">
            {/* TAB SELECTOR HEADER */}
            <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-4 border-b border-slate-200 gap-3">
              <div className="flex items-center gap-2">
                <button
                  onClick={() => setActiveTab('alerts')}
                  className={`px-4 py-2 rounded-xl text-xs font-bold transition-all ${
                    activeTab === 'alerts'
                      ? 'bg-blue-600 text-white shadow-md shadow-blue-600/20'
                      : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                  }`}
                >
                  Active &amp; Historical Alerts ({alerts.length})
                </button>

                <button
                  onClick={() => setActiveTab('no_alerts')}
                  className={`px-4 py-2 rounded-xl text-xs font-bold transition-all ${
                    activeTab === 'no_alerts'
                      ? 'bg-blue-600 text-white shadow-md shadow-blue-600/20'
                      : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                  }`}
                >
                  Evaluated No-Alert Category ({analytics.no_alert_events?.length || 0})
                </button>
              </div>

              {/* Four-State Classification Legend */}
              <div className="flex items-center gap-3 text-[11px] font-semibold text-slate-500 flex-wrap">
                <span className="flex items-center gap-1">
                  <span className="w-2 h-2 rounded-full bg-slate-300"></span> 1. Clean Scan
                </span>
                <span className="flex items-center gap-1">
                  <span className="w-2 h-2 rounded-full bg-blue-400"></span> 2. No Alert Req.
                </span>
                <span className="flex items-center gap-1">
                  <span className="w-2 h-2 rounded-full bg-red-500"></span> 3. Alert Generated
                </span>
                <span className="flex items-center gap-1">
                  <span className="w-2 h-2 rounded-full bg-emerald-500"></span> 4. Alert Resolved
                </span>
              </div>
            </div>

            {/* TAB 1: ALERTS TABLE (WITH DUPLICATE PREVENTION BADGE & STATUS ACTIONS) */}
            {activeTab === 'alerts' && (
              <div className="space-y-4">
                {alerts.length === 0 ? (
                  <div className="p-8 text-center bg-slate-50 rounded-xl border border-dashed border-slate-200 text-slate-500 text-xs">
                    No alerts match the selected filter criteria.
                  </div>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="border-b border-slate-200 text-[11px] font-bold text-slate-400 uppercase tracking-wider">
                          <th className="pb-2">ID</th>
                          <th className="pb-2">Worker</th>
                          <th className="pb-2">Zone</th>
                          <th className="pb-2">Violation</th>
                          <th className="pb-2 text-center">Risk</th>
                          <th className="pb-2 text-center">Status</th>
                          <th className="pb-2 text-center">Deduplication</th>
                          <th className="pb-2">Officer / Recommendation</th>
                          <th className="pb-2 text-right">Actions</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {alerts.map((alt) => (
                          <tr key={alt.id} className="hover:bg-slate-50/70 transition-colors">
                            <td className="py-3 font-bold text-slate-400">
                              <div>#{alt.id}</div>
                              {alt.vision_analysis_id && (
                                <Link
                                  to="/app/ai-vision"
                                  className="inline-block mt-0.5 px-1.5 py-0.5 rounded bg-blue-50 text-blue-600 font-mono text-[9px] border border-blue-200 hover:underline"
                                  title={`Linked to AI Vision Analysis #${alt.vision_analysis_id}`}
                                >
                                  AI #{alt.vision_analysis_id}
                                </Link>
                              )}
                            </td>
                            <td className="py-3 font-extrabold text-slate-900">{alt.worker_id || 'N/A'}</td>
                            <td className="py-3 font-semibold text-slate-800">{alt.zone || 'Site'}</td>
                            <td className="py-3 text-slate-700">{alt.violation_category || alt.message}</td>
                            <td className="py-3 text-center">
                              <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                                alt.risk_level === 'High'
                                  ? 'bg-red-100 text-red-700 border border-red-200'
                                  : alt.risk_level === 'Medium'
                                  ? 'bg-amber-100 text-amber-800 border border-amber-200'
                                  : 'bg-emerald-100 text-emerald-800 border border-emerald-200'
                              }`}>
                                {alt.risk_level || 'Medium'}
                              </span>
                            </td>
                            <td className="py-3 text-center">
                              <span className={`px-2.5 py-0.5 rounded-full text-[10px] font-extrabold inline-flex items-center gap-1 ${
                                alt.status === 'Open'
                                  ? 'bg-rose-100 text-rose-700'
                                  : alt.status === 'Acknowledged'
                                  ? 'bg-amber-100 text-amber-700'
                                  : 'bg-emerald-100 text-emerald-700'
                              }`}>
                                <span className={`w-1.5 h-1.5 rounded-full ${
                                  alt.status === 'Open' ? 'bg-rose-500' : alt.status === 'Acknowledged' ? 'bg-amber-500' : 'bg-emerald-500'
                                }`}></span>
                                {alt.status || 'Open'}
                              </span>
                            </td>
                            <td className="py-3 text-center">
                              {(alt.repeat_count || 1) > 1 ? (
                                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-blue-50 text-blue-700 border border-blue-200 text-[10px] font-bold">
                                  <Repeat className="w-3 h-3" /> {alt.repeat_count}x Detections
                                </span>
                              ) : (
                                <span className="text-[10px] text-slate-400 font-semibold">1x (New)</span>
                              )}
                            </td>
                            <td className="py-3 max-w-[220px]">
                              <p className="text-[11px] font-semibold text-slate-800 truncate">
                                {alt.assigned_officer}
                              </p>
                              <p className="text-[10px] text-slate-500 truncate" title={alt.recommended_action}>
                                {alt.recommended_action || alt.message}
                              </p>
                              {alt.status === 'Resolved' && alt.resolution_notes && (
                                <p className="text-[10px] text-emerald-600 font-semibold mt-0.5 truncate" title={alt.resolution_notes}>
                                  ✓ {alt.resolution_notes}
                                </p>
                              )}
                            </td>
                            <td className="py-3 text-right">
                              <div className="flex items-center justify-end gap-1.5">
                                {alt.status === 'Open' && (
                                  <button
                                    onClick={() => handleAcknowledgeAlert(alt.id)}
                                    className="px-2.5 py-1 bg-amber-500 hover:bg-amber-600 text-white rounded-lg text-[11px] font-bold transition-colors shadow-sm"
                                  >
                                    Acknowledge
                                  </button>
                                )}
                                {alt.status !== 'Resolved' && (
                                  <button
                                    onClick={() => handleOpenResolveModal(alt)}
                                    className="px-2.5 py-1 bg-emerald-600 hover:bg-emerald-700 text-white rounded-lg text-[11px] font-bold transition-colors shadow-sm"
                                  >
                                    Resolve
                                  </button>
                                )}
                                {alt.status === 'Resolved' && (
                                  <span className="text-[11px] font-bold text-emerald-600 flex items-center justify-end gap-1">
                                    <CheckCircle2 className="w-3.5 h-3.5" /> Resolved
                                  </span>
                                )}
                              </div>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            )}

            {/* TAB 2: NO-ALERT CATEGORY (Section 7) */}
            {activeTab === 'no_alerts' && (
              <div className="space-y-4">
                <div className="p-3 bg-blue-50 border border-blue-200 rounded-xl text-xs text-blue-900 leading-relaxed">
                  <strong>Decision Engine Audit:</strong> This log captures detected events where the AI Safety Decision Engine evaluated the violation, confirmed risk thresholds, and determined that an immediate supervisor alert was not mandated (e.g. clean worker record, low hazard severity).
                </div>

                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-slate-200 text-[11px] font-bold text-slate-400 uppercase tracking-wider">
                        <th className="pb-2">Event ID</th>
                        <th className="pb-2">Worker</th>
                        <th className="pb-2">Zone</th>
                        <th className="pb-2">Violation Category</th>
                        <th className="pb-2 text-center">Risk Tier</th>
                        <th className="pb-2">Timestamp</th>
                        <th className="pb-2">Exact Decision Reason</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {analytics.no_alert_events?.map((ev) => (
                        <tr key={ev.event_id} className="hover:bg-slate-50/70 transition-colors">
                          <td className="py-2.5 font-mono text-[11px] text-slate-500 font-bold">{ev.event_id}</td>
                          <td className="py-2.5 font-bold text-slate-900">{ev.worker_id}</td>
                          <td className="py-2.5 text-slate-700">{ev.zone}</td>
                          <td className="py-2.5 font-semibold text-slate-800">{ev.violation_category}</td>
                          <td className="py-2.5 text-center">
                            <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-slate-100 text-slate-700 border border-slate-200">
                              {ev.risk_level}
                            </span>
                          </td>
                          <td className="py-2.5 text-slate-500 text-[11px]">
                            {new Date(ev.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                          </td>
                          <td className="py-2.5 text-slate-600 max-w-md">
                            <span className="inline-block px-2 py-1 bg-slate-100 text-slate-800 rounded font-medium text-[11px]">
                              {ev.decision_reason}
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>
        </>
      )}

      {/* MODAL 1: SIMULATE / INGEST SAFETY VIOLATION */}
      <Modal
        isOpen={isSimulateModalOpen}
        onClose={() => setIsSimulateModalOpen(false)}
        title="Simulate / Ingest Safety Violation (Milestone 2)"
      >
        <form onSubmit={handleSimulateSubmit} className="space-y-4">
          <p className="text-xs text-slate-500 leading-relaxed">
            Submit a real or simulated violation to verify the Safety Agent, Decision Engine evaluation, and server-side duplicate alert prevention.
          </p>

          <div>
            <label className="block text-xs font-bold text-slate-700 mb-1">Worker ID</label>
            <input
              type="text"
              value={simWorker}
              onChange={(e) => setSimWorker(e.target.value)}
              required
              className="w-full text-xs font-semibold px-3 py-2 border border-slate-300 rounded-xl focus:ring-2 focus:ring-blue-500 focus:outline-none"
              placeholder="e.g. W-104"
            />
          </div>

          <div>
            <label className="block text-xs font-bold text-slate-700 mb-1">Construction Zone</label>
            <select
              value={simZone}
              onChange={(e) => setSimZone(e.target.value)}
              className="w-full text-xs font-semibold px-3 py-2 border border-slate-300 rounded-xl focus:ring-2 focus:ring-blue-500 focus:outline-none"
            >
              <option value="Zone B - Scaffold Level 4">Zone B - Scaffold Level 4 (High Hazard)</option>
              <option value="Zone C - Trench Excavation">Zone C - Trench Excavation (High Hazard)</option>
              <option value="Zone E - Rooftop Operations">Zone E - Rooftop Operations (High Hazard)</option>
              <option value="Zone A - Heavy Traffic Lane">Zone A - Heavy Traffic Lane (Medium Hazard)</option>
              <option value="Zone D - Material Staging Yard">Zone D - Material Staging Yard (Standard)</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-bold text-slate-700 mb-1">Violation Category</label>
            <select
              value={simCategory}
              onChange={(e) => setSimCategory(e.target.value)}
              className="w-full text-xs font-semibold px-3 py-2 border border-slate-300 rounded-xl focus:ring-2 focus:ring-blue-500 focus:outline-none"
            >
              <option value="Missing safety helmet">Missing safety helmet</option>
              <option value="Missing safety vest">Missing safety vest</option>
              <option value="Missing required PPE">Missing required PPE</option>
              <option value="Unsafe worker behavior">Unsafe worker behavior</option>
              <option value="Working without fall protection">Working without fall protection</option>
              <option value="Unauthorized zone access">Unauthorized zone access</option>
              <option value="Improper tool handling">Improper tool handling</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-bold text-slate-700 mb-1">Risk Level Tier</label>
            <select
              value={simRisk}
              onChange={(e) => setSimRisk(e.target.value)}
              className="w-full text-xs font-semibold px-3 py-2 border border-slate-300 rounded-xl focus:ring-2 focus:ring-blue-500 focus:outline-none"
            >
              <option value="High">High Risk</option>
              <option value="Medium">Medium Risk</option>
              <option value="Low">Low Risk</option>
            </select>
          </div>

          {simulateResult && (
            <div className="p-3 bg-slate-50 border border-slate-200 rounded-xl text-xs space-y-1">
              <p className="font-bold text-slate-800">
                Evaluation Result: {simulateResult.event.alert_required ? 'Alert Required' : 'No Alert Required'}
              </p>
              <p className="text-slate-600">{simulateResult.evaluation.decision_reason}</p>
              {simulateResult.alert && (
                <p className="text-blue-700 font-semibold">
                  Alert #{simulateResult.alert.id} ({simulateResult.is_new_alert ? 'New Alert Created' : `Existing Alert Updated (repeat ${simulateResult.alert.repeat_count}x)`})
                </p>
              )}
            </div>
          )}

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setIsSimulateModalOpen(false)}
              className="px-4 py-2 border border-slate-300 rounded-xl text-xs font-bold text-slate-700 hover:bg-slate-50 transition-colors"
            >
              Close
            </button>
            <button
              type="submit"
              disabled={simulating}
              className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-xl text-xs font-bold transition-colors flex items-center gap-1.5 shadow-md shadow-blue-600/20"
            >
              {simulating ? 'Evaluating...' : 'Ingest Event'}
            </button>
          </div>
        </form>
      </Modal>

      {/* MODAL 2: RESOLVE ALERT WITH NOTES */}
      <Modal
        isOpen={Boolean(resolveModalAlert)}
        onClose={() => setResolveModalAlert(null)}
        title={`Resolve Alert #${resolveModalAlert?.id} (${resolveModalAlert?.worker_id})`}
      >
        <div className="space-y-4">
          <p className="text-xs text-slate-500 leading-relaxed">
            Record the resolution audit notes. Resolved alerts are permanently retained in history for safety audits and compliance records.
          </p>

          <div>
            <label className="block text-xs font-bold text-slate-700 mb-1">Safety Officer Resolution Details</label>
            <textarea
              rows={3}
              value={resolutionNotes}
              onChange={(e) => setResolutionNotes(e.target.value)}
              className="w-full text-xs font-semibold px-3 py-2 border border-slate-300 rounded-xl focus:ring-2 focus:ring-blue-500 focus:outline-none"
              placeholder="Describe corrective actions taken (e.g. PPE issued, coaching conducted)..."
              required
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setResolveModalAlert(null)}
              className="px-4 py-2 border border-slate-300 rounded-xl text-xs font-bold text-slate-700 hover:bg-slate-50 transition-colors"
            >
              Cancel
            </button>
            <button
              type="button"
              disabled={resolving || !resolutionNotes.trim()}
              onClick={handleConfirmResolve}
              className="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white rounded-xl text-xs font-bold transition-colors flex items-center gap-1.5 shadow-md shadow-emerald-600/20"
            >
              {resolving ? 'Resolving...' : 'Confirm Resolution'}
            </button>
          </div>
        </div>
      </Modal>
    </div>
  );
};

export default SafetyMonitoringPage;
