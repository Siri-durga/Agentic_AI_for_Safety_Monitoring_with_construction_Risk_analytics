import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import {
  FolderKanban,
  AlertTriangle,
  ShieldAlert,
  FileCheck2,
  TrendingDown,
  ArrowRight,
  ShieldCheck,
  RefreshCw,
  Bell,
  CheckCircle2,
  Layers
} from 'lucide-react';
import {
  AreaChart, Area, BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer
} from 'recharts';
import { dashboardApi, benchmarksApi } from '../api/client';
import { useAuth } from '../context/AuthContext';
import RiskGauge from '../components/RiskGauge';
import OshaBenchmarkCard from '../components/OshaBenchmarkCard';

const OverviewPage = () => {
  const { user } = useAuth();
  const [data, setData] = useState(null);
  const [oshaData, setOshaData] = useState([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  const fetchData = async () => {
    try {
      const [dashRes, oshaRes] = await Promise.all([
        dashboardApi.getSummary(),
        benchmarksApi.getOsha(),
      ]);
      setData(dashRes.data);
      setOshaData(oshaRes.data);
    } catch (err) {
      console.error('Failed to load dashboard data:', err);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  const handleRefresh = () => {
    setRefreshing(true);
    fetchData();
  };

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[60vh] space-y-3">
        <div className="w-10 h-10 border-4 border-blue-600 border-t-transparent rounded-full animate-spin"></div>
        <p className="text-xs font-semibold text-slate-500">Loading risk analytics telemetry...</p>
      </div>
    );
  }

  // Format severity distribution for Recharts
  const severityChartData = [
    { severity: 'Sev 1', count: data?.severity_distribution?.['1'] || 0, fill: '#10b981' },
    { severity: 'Sev 2', count: data?.severity_distribution?.['2'] || 0, fill: '#3b82f6' },
    { severity: 'Sev 3', count: data?.severity_distribution?.['3'] || 0, fill: '#f59e0b' },
    { severity: 'Sev 4', count: data?.severity_distribution?.['4'] || 0, fill: '#f97316' },
    { severity: 'Sev 5', count: data?.severity_distribution?.['5'] || 0, fill: '#ef4444' },
  ];

  return (
    <div className="space-y-8 animate-fadeIn">
      {/* Top Welcome Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-black text-slate-900 tracking-tight">
            Good to see you, {user?.name || 'Safety Officer'}
          </h1>
          <p className="text-xs text-slate-500 mt-1">
            Site Risk Intelligence command center • Real-time telemetry &amp; proactive hazard prevention
          </p>
        </div>
        <button
          onClick={handleRefresh}
          disabled={refreshing}
          className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-white hover:bg-slate-50 border border-slate-200 text-xs font-bold text-slate-700 shadow-sm transition-colors self-start sm:self-auto"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${refreshing ? 'animate-spin text-blue-600' : ''}`} />
          <span>Refresh Analytics</span>
        </button>
      </div>

      {/* SECTION: 4 KPI CARDS */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
        {/* KPI 1: Active Projects */}
        <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm flex items-center justify-between">
          <div className="space-y-1">
            <span className="text-xs font-bold uppercase tracking-wider text-slate-400">Active Projects</span>
            <span className="block text-3xl font-extrabold text-slate-900">{data?.active_projects || 0}</span>
            <span className="text-[11px] font-semibold text-blue-600 flex items-center gap-1">
              <span>All operational</span>
            </span>
          </div>
          <div className="w-12 h-12 rounded-xl bg-blue-50 text-blue-600 flex items-center justify-center">
            <FolderKanban className="w-6 h-6" />
          </div>
        </div>

        {/* KPI 2: Open Hazards */}
        <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm flex items-center justify-between">
          <div className="space-y-1">
            <span className="text-xs font-bold uppercase tracking-wider text-slate-400">Open Hazards</span>
            <span className="block text-3xl font-extrabold text-slate-900">{data?.open_hazards || 0}</span>
            <span className="text-[11px] font-semibold text-amber-600 flex items-center gap-1">
              <span>Requires mitigation</span>
            </span>
          </div>
          <div className="w-12 h-12 rounded-xl bg-amber-50 text-amber-600 flex items-center justify-center">
            <AlertTriangle className="w-6 h-6" />
          </div>
        </div>

        {/* KPI 3: Open Incidents */}
        <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm flex items-center justify-between">
          <div className="space-y-1">
            <span className="text-xs font-bold uppercase tracking-wider text-slate-400">Open Incidents</span>
            <span className="block text-3xl font-extrabold text-slate-900">{data?.open_incidents || 0}</span>
            <span className="text-[11px] font-semibold text-red-600 flex items-center gap-1">
              <span>Active investigations</span>
            </span>
          </div>
          <div className="w-12 h-12 rounded-xl bg-red-50 text-red-600 flex items-center justify-center">
            <ShieldAlert className="w-6 h-6" />
          </div>
        </div>

        {/* KPI 4: Compliance Rate */}
        <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm flex items-center justify-between">
          <div className="space-y-1">
            <div className="flex items-center gap-1.5">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-400">Compliance Rate</span>
            </div>
            <span className="block text-3xl font-extrabold text-slate-900">
              {data?.compliance_rate}%
            </span>
            <span className="text-[10px] text-slate-400 italic">
              Constant illustrative metric
            </span>
          </div>
          <div className="w-12 h-12 rounded-xl bg-emerald-50 text-emerald-600 flex items-center justify-center">
            <FileCheck2 className="w-6 h-6" />
          </div>
        </div>
      </div>

      {/* SECTION: RISK INTELLIGENCE GAUGE & SAFETY PERFORMANCE TREND */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left: Portfolio Risk Gauge */}
        <div className="lg:col-span-4 bg-white p-6 rounded-2xl border border-slate-200 shadow-sm flex flex-col justify-between">
          <div className="flex items-center justify-between pb-3 border-b border-slate-100">
            <div>
              <h3 className="text-base font-bold text-slate-900">Risk Intelligence</h3>
              <p className="text-xs text-slate-500">Portfolio Average Risk Index</p>
            </div>
            <span className="text-[10px] uppercase font-bold text-slate-400">0 - 100 Range</span>
          </div>

          <div className="my-6">
            <RiskGauge score={data?.portfolio_score || 0} band={data?.band || 'Low'} />
          </div>

          <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-100 text-xs text-slate-600 space-y-1">
            <div className="flex justify-between font-medium">
              <span>Formula Model:</span>
              <span className="font-mono text-slate-800">Ratio × 60 + Vol × 4</span>
            </div>
            <div className="flex justify-between font-medium">
              <span>Current Status:</span>
              <span className="font-bold text-slate-800">{data?.band} Band</span>
            </div>
          </div>
        </div>

        {/* Right: Safety Performance Trend Area Chart */}
        <div className="lg:col-span-8 bg-white p-6 rounded-2xl border border-slate-200 shadow-sm flex flex-col justify-between">
          <div className="flex items-center justify-between pb-3 border-b border-slate-100">
            <div>
              <h3 className="text-base font-bold text-slate-900">Safety Performance</h3>
              <p className="text-xs text-slate-500">7-Day Site Risk Index Velocity</p>
            </div>
            <div className="flex items-center gap-1.5 text-xs text-slate-500 font-medium">
              <span className="w-2.5 h-2.5 rounded-full bg-blue-600"></span>
              <span>Risk Score</span>
            </div>
          </div>

          <div className="my-4 h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data?.risk_trend || []} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                <defs>
                  <linearGradient id="riskGradient" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.4}/>
                    <stop offset="95%" stopColor="#3b82f6" stopOpacity={0.0}/>
                  </linearGradient>
                </defs>
                <XAxis dataKey="date" tick={{ fontSize: 11, fill: '#64748b' }} axisLine={false} tickLine={false} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: '#64748b' }} axisLine={false} tickLine={false} />
                <Tooltip
                  content={({ active, payload, label }) => {
                    if (active && payload && payload.length) {
                      return (
                        <div className="bg-slate-900 text-white p-2.5 rounded-xl shadow-xl text-xs space-y-1">
                          <p className="font-bold text-blue-300">{label}</p>
                          <p>Risk Score: <span className="font-extrabold text-white">{payload[0].value}/100</span></p>
                        </div>
                      );
                    }
                    return null;
                  }}
                />
                <Area type="monotone" dataKey="score" stroke="#2563eb" strokeWidth={3} fillOpacity={1} fill="url(#riskGradient)" />
              </AreaChart>
            </ResponsiveContainer>
          </div>

          <div className="flex items-center justify-between text-xs text-slate-500 pt-2 border-t border-slate-100">
            <span>Historical tracking across all 3 active projects</span>
            <Link to="/app/site-risks" className="font-bold text-blue-600 hover:underline flex items-center gap-1">
              <span>View all site risks</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>
        </div>
      </div>

      {/* SECTION: PRIORITY HAZARDS & RECENT ALERTS */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left: Top 5 Priority Hazards */}
        <div className="lg:col-span-7 bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-4">
          <div className="flex items-center justify-between pb-3 border-b border-slate-100">
            <div>
              <h3 className="text-base font-bold text-slate-900">Priority Hazards</h3>
              <p className="text-xs text-slate-500">Top 5 non-resolved hazards ranked by severity × likelihood</p>
            </div>
            <Link to="/app/site-risks" className="text-xs font-bold text-blue-600 hover:underline">
              View all
            </Link>
          </div>

          <div className="space-y-2.5">
            {(!data?.priority_hazards || data.priority_hazards.length === 0) ? (
              <div className="py-8 text-center text-xs text-slate-400">
                No active hazards found. Site operates within safe thresholds.
              </div>
            ) : (
              data.priority_hazards.map((hazard) => (
                <div
                  key={hazard.id}
                  className="p-3.5 rounded-xl bg-slate-50 border border-slate-100 hover:border-slate-200 transition-colors flex items-center justify-between gap-4"
                >
                  <div className="min-w-0">
                    <p className="text-sm font-bold text-slate-800 truncate">{hazard.title}</p>
                    <div className="flex items-center gap-2 mt-1 text-[11px] text-slate-500">
                      <span className="font-semibold text-blue-600">{hazard.category}</span>
                      <span>•</span>
                      <span>Sev: {hazard.severity}/5</span>
                      <span>•</span>
                      <span>Lik: {hazard.likelihood}/5</span>
                    </div>
                  </div>
                  <div className="flex items-center gap-3 shrink-0">
                    <span className="px-2.5 py-1 rounded-lg text-xs font-extrabold bg-blue-100 text-blue-700">
                      Score {hazard.hazard_score}
                    </span>
                    <span className={`px-2 py-0.5 rounded text-[11px] font-bold ${
                      hazard.status === 'Open'
                        ? 'bg-amber-100 text-amber-800'
                        : 'bg-blue-100 text-blue-800'
                    }`}>
                      {hazard.status}
                    </span>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>

        {/* Right: Recent Alerts */}
        <div className="lg:col-span-5 bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-4">
          <div className="flex items-center justify-between pb-3 border-b border-slate-100">
            <div>
              <h3 className="text-base font-bold text-slate-900">Recent Alerts</h3>
              <p className="text-xs text-slate-500">Proactive autonomous safety alerts</p>
            </div>
            <Link to="/app/alerts" className="text-xs font-bold text-blue-600 hover:underline">
              Notification center
            </Link>
          </div>

          <div className="space-y-2.5">
            {(!data?.recent_alerts || data.recent_alerts.length === 0) ? (
              <div className="py-8 text-center text-xs text-slate-400">
                No alerts logged.
              </div>
            ) : (
              data.recent_alerts.map((alert) => (
                <div
                  key={alert.id}
                  className={`p-3 rounded-xl border text-xs space-y-1 ${
                    alert.level === 'critical'
                      ? 'bg-red-50/70 border-red-200 text-red-900'
                      : alert.level === 'warning'
                      ? 'bg-amber-50/70 border-amber-200 text-amber-900'
                      : 'bg-blue-50/70 border-blue-200 text-blue-900'
                  }`}
                >
                  <div className="flex items-center justify-between font-bold">
                    <span className="uppercase text-[10px] tracking-wider">{alert.level}</span>
                    <span className="text-[10px] text-slate-400 font-normal">
                      {new Date(alert.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                    </span>
                  </div>
                  <p className="font-medium text-xs leading-snug">{alert.message}</p>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      {/* SECTION: SEVERITY DISTRIBUTION & HAZARDS BY CATEGORY */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Severity Distribution */}
        <div className="lg:col-span-5 bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-4">
          <div>
            <h3 className="text-base font-bold text-slate-900">Severity Distribution</h3>
            <p className="text-xs text-slate-500">Breakdown of open hazards across 1 (minor) to 5 (critical)</p>
          </div>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={severityChartData} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                <XAxis dataKey="severity" tick={{ fontSize: 11, fill: '#64748b' }} axisLine={false} tickLine={false} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#64748b' }} axisLine={false} tickLine={false} />
                <Tooltip
                  content={({ active, payload, label }) => {
                    if (active && payload && payload.length) {
                      return (
                        <div className="bg-slate-900 text-white p-2 rounded-lg text-xs">
                          <p className="font-bold">{label}: {payload[0].value} hazards</p>
                        </div>
                      );
                    }
                    return null;
                  }}
                />
                <Bar dataKey="count" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Hazards by Category */}
        <div className="lg:col-span-7 bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-4">
          <div>
            <h3 className="text-base font-bold text-slate-900">Hazards by Risk Category</h3>
            <p className="text-xs text-slate-500">Distribution across operational safety categories</p>
          </div>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data?.hazards_by_category || []} margin={{ top: 10, right: 10, left: -20, bottom: 25 }}>
                <XAxis
                  dataKey="category"
                  tick={{ fontSize: 10, fill: '#64748b' }}
                  interval={0}
                  angle={-25}
                  textAnchor="end"
                />
                <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#64748b' }} axisLine={false} tickLine={false} />
                <Tooltip
                  content={({ active, payload, label }) => {
                    if (active && payload && payload.length) {
                      return (
                        <div className="bg-slate-900 text-white p-2 rounded-lg text-xs">
                          <p className="font-bold">{label}: {payload[0].value} open hazards</p>
                        </div>
                      );
                    }
                    return null;
                  }}
                />
                <Bar dataKey="count" fill="#3b82f6" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* SECTION: OSHA INDUSTRY BENCHMARK CARD */}
      <OshaBenchmarkCard
        oshaBenchmarks={oshaData}
        hazardsByCategory={data?.hazards_by_category || []}
      />
    </div>
  );
};

export default OverviewPage;
