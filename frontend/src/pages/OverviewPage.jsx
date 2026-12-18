import React, { useState, useEffect } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  FolderKanban, AlertTriangle, ShieldAlert, FileCheck2, ArrowRight,
  RefreshCw, Bot, Camera, Coins, Download, ExternalLink, Filter,
  CheckCircle2, Clock, Users, Activity, FileText, ShieldCheck
} from 'lucide-react';
import {
  AreaChart, Area, BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer
} from 'recharts';
import { dashboardApi, benchmarksApi, projectsApi, reportsApi } from '../api/client';
import { useAuth } from '../context/AuthContext';
import RiskGauge from '../components/RiskGauge';
import OshaBenchmarkCard from '../components/OshaBenchmarkCard';
import { formatLocalDateTime } from '../utils/dateFormat';

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';

const getFullImgUrl = (relPath) => {
  if (!relPath) return '';
  if (relPath.startsWith('http://') || relPath.startsWith('https://')) return relPath;
  const clean = relPath.replace(/\\/g, '/');
  const idx = clean.indexOf('/uploads/');
  if (idx !== -1) return `${API_BASE}${clean.substring(idx)}`;
  return `${API_BASE}${clean.startsWith('/') ? '' : '/'}${clean}`;
};

const OverviewPage = () => {
  const { user } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const [data, setData] = useState(null);
  const [commandCenter, setCommandCenter] = useState(null);
  const [oshaData, setOshaData] = useState([]);
  const [projects, setProjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  // Synchronized Evidence Scope & Unified Event Feed Filters
  const [filterProject, setFilterProject] = useState(searchParams.get('project_id') || '');
  const [selectedAnalysisId, setSelectedAnalysisId] = useState(searchParams.get('vision_analysis_id') || '');
  const [viewScopeMode, setViewScopeMode] = useState(searchParams.get('scope') || '');
  const [filterSeverity, setFilterSeverity] = useState('');
  const [filterStatus, setFilterStatus] = useState('');
  const [filterSource, setFilterSource] = useState('');

  const fetchData = async () => {
    try {
      const ccParams = {};
      if (filterProject) ccParams.project_id = filterProject;
      if (selectedAnalysisId) {
        ccParams.vision_analysis_id = selectedAnalysisId;
      } else if (viewScopeMode === 'overview') {
        ccParams.scope = 'overview';
      }
      if (filterSeverity) ccParams.event_severity = filterSeverity;
      if (filterStatus) ccParams.event_status = filterStatus;
      if (filterSource) ccParams.event_source = filterSource;

      const [dashRes, ccRes, oshaRes, projRes] = await Promise.all([
        dashboardApi.getSummary(),
        dashboardApi.getCommandCenter(ccParams),
        benchmarksApi.getOsha(),
        projectsApi.list(),
      ]);
      setData(dashRes.data);
      setCommandCenter(ccRes.data);
      setOshaData(oshaRes.data);
      setProjects(projRes.data || []);

      // Lock onto selected image without silently switching away
      if (!selectedAnalysisId && viewScopeMode !== 'overview' && ccRes.data?.selected_image_analysis?.analysis_id) {
        setSelectedAnalysisId(String(ccRes.data.selected_image_analysis.analysis_id));
      }
    } catch (err) {
      console.error('Failed to load dashboard data:', err);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  useEffect(() => {
    const next = {};
    if (filterProject) next.project_id = filterProject;
    if (selectedAnalysisId) next.vision_analysis_id = selectedAnalysisId;
    else if (viewScopeMode === 'overview') next.scope = 'overview';
    setSearchParams(next, { replace: true });
    fetchData();
  }, [filterProject, selectedAnalysisId, viewScopeMode, filterSeverity, filterStatus, filterSource]);

  const handleRefresh = () => {
    setRefreshing(true);
    fetchData();
  };

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[60vh] space-y-3">
        <div className="w-10 h-10 border-4 border-blue-600 border-t-transparent rounded-full animate-spin"></div>
        <p className="text-xs font-semibold text-slate-500">Loading central command intelligence...</p>
      </div>
    );
  }

  const severityChartData = [
    { severity: 'Sev 1', count: data?.severity_distribution?.['1'] || 0, fill: '#10b981' },
    { severity: 'Sev 2', count: data?.severity_distribution?.['2'] || 0, fill: '#3b82f6' },
    { severity: 'Sev 3', count: data?.severity_distribution?.['3'] || 0, fill: '#f59e0b' },
    { severity: 'Sev 4', count: data?.severity_distribution?.['4'] || 0, fill: '#f97316' },
    { severity: 'Sev 5', count: data?.severity_distribution?.['5'] || 0, fill: '#ef4444' },
  ];

  const siteIntel = commandCenter?.site_intelligence || {};
  const projectHist = commandCenter?.project_historical || {};
  const latestImg = commandCenter?.selected_image_analysis || commandCenter?.latest_image_analysis;
  const availableImages = commandCenter?.available_images || [];
  const narrative = commandCenter?.site_narrative;
  const agentCards = commandCenter?.agent_cards || [];
  const unifiedEvents = commandCenter?.unified_events || [];
  const isImageScope = commandCenter?.view_scope === 'image_session' && !!latestImg;

  return (
    <div className="space-y-8 animate-fadeIn">
      {/* Top Welcome Bar & Evidence Session Switcher */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-black text-slate-900 tracking-tight">
            Central Risk Command Center — {user?.name || 'Safety Officer'}
          </h1>
          <p className="text-xs text-slate-500 mt-1">
            {isImageScope
              ? `Locked to ${latestImg.image_uid} (Session ${latestImg.analysis_session_id}) • Results isolated to this image`
              : 'Project Historical Overview across authorized sites'}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5 self-start lg:self-auto">
          <select
            aria-label="Filter Command Center by Image Session"
            value={viewScopeMode === 'overview' ? '__overview__' : (selectedAnalysisId || '__overview__')}
            onChange={(e) => {
              const val = e.target.value;
              if (val === '__overview__') {
                setSelectedAnalysisId('');
                setViewScopeMode('overview');
              } else {
                setViewScopeMode('image');
                setSelectedAnalysisId(val);
              }
            }}
            className="bg-white border border-slate-200 rounded-xl px-3 py-2 text-xs font-bold text-slate-800 shadow-sm focus:outline-none focus:border-blue-500"
          >
            <option value="__overview__">Project Historical Overview (All Images)</option>
            {availableImages.map((img) => (
              <option key={img.analysis_id} value={String(img.analysis_id)}>
                {img.image_uid} • {img.zone} ({formatLocalDateTime(img.uploaded_at)})
              </option>
            ))}
          </select>
          <Link
            to="/app/vision"
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-bold shadow-md shadow-blue-600/20"
          >
            <Camera className="w-3.5 h-3.5" />
            <span>Upload Site Image</span>
          </Link>
          <button
            onClick={handleRefresh}
            disabled={refreshing}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-white hover:bg-slate-50 border border-slate-200 text-xs font-bold text-slate-700 shadow-sm transition-colors"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${refreshing ? 'animate-spin text-blue-600' : ''}`} />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {/* SECTION: OVERALL SITE INTELLIGENCE KPIs */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm flex items-center justify-between">
          <div className="space-y-1">
            <span className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
              {isImageScope ? 'Image Risk Score' : 'Portfolio Risk Score'}
            </span>
            <span className="block text-3xl font-extrabold text-slate-900">
              {siteIntel.overall_risk_score ?? 0}<span className="text-sm font-bold text-slate-400">/100</span>
            </span>
            <span className="text-[11px] font-semibold text-blue-600">
              {siteIntel.risk_band || 'Low'} Band {isImageScope && projectHist.portfolio_risk_score !== undefined ? `(Portfolio: ${projectHist.portfolio_risk_score})` : ''}
            </span>
          </div>
          <div className="w-11 h-11 rounded-xl bg-blue-50 text-blue-600 flex items-center justify-center">
            <FolderKanban className="w-5 h-5" />
          </div>
        </div>

        <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm flex items-center justify-between">
          <div className="space-y-1">
            <span className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
              {isImageScope ? 'Image Hazards' : 'Historical Open Hazards'}
            </span>
            <span className="block text-3xl font-extrabold text-slate-900">{siteIntel.total_hazards ?? 0}</span>
            <span className="text-[11px] font-semibold text-amber-600">
              {siteIntel.open_events ?? 0} open / {siteIntel.resolved_events ?? 0} resolved events
            </span>
          </div>
          <div className="w-11 h-11 rounded-xl bg-amber-50 text-amber-600 flex items-center justify-center">
            <AlertTriangle className="w-5 h-5" />
          </div>
        </div>

        <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm flex items-center justify-between">
          <div className="space-y-1">
            <span className="text-[11px] font-bold uppercase tracking-wider text-slate-400">Agents Completed</span>
            <span className="block text-3xl font-extrabold text-slate-900">{siteIntel.active_agents_completed ?? 0}/7</span>
            <span className="text-[11px] font-semibold text-slate-600">
              {isImageScope ? 'This image session' : 'Latest project runs'}
            </span>
          </div>
          <div className="w-11 h-11 rounded-xl bg-red-50 text-red-600 flex items-center justify-center">
            <ShieldAlert className="w-5 h-5" />
          </div>
        </div>

        <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm flex items-center justify-between">
          <div className="space-y-1">
            <span className="text-[11px] font-bold uppercase tracking-wider text-slate-400">Assessable Compliance</span>
            <span className="block text-3xl font-extrabold text-slate-900">
              {siteIntel.compliance_score !== null && siteIntel.compliance_score !== undefined ? `${siteIntel.compliance_score}%` : 'N/A'}
            </span>
            <span className="text-[11px] text-slate-500">
              {siteIntel.compliance_assessable_count || 0} verified check(s)
            </span>
          </div>
          <div className="w-11 h-11 rounded-xl bg-emerald-50 text-emerald-600 flex items-center justify-center">
            <FileCheck2 className="w-5 h-5" />
          </div>
        </div>

        <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm flex items-center justify-between">
          <div className="space-y-1">
            <span className="text-[11px] font-bold uppercase tracking-wider text-slate-400">Insurance Exposure</span>
            <span className="block text-2xl font-extrabold text-slate-900">{siteIntel.insurance_exposure || 'Unavailable'}</span>
            <Link
              to={`/app/agents/insurance_risk${selectedAnalysisId ? `?vision_analysis_id=${selectedAnalysisId}` : '?scope=overview'}`}
              className="text-[11px] font-semibold text-indigo-600 hover:underline"
            >
              View exposure &amp; PDF →
            </Link>
          </div>
          <div className="w-11 h-11 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center">
            <Coins className="w-5 h-5" />
          </div>
        </div>
      </div>

      {/* SECTION: UNIFIED IMAGE ANALYSIS ("WHAT IS HAPPENING AT THIS SITE?") */}
      {latestImg && narrative && (
        <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-5">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-3 border-b border-slate-100">
            <div>
              <h2 className="text-base font-black text-slate-900 flex items-center gap-2">
                <Camera className="w-5 h-5 text-blue-600" />
                <span>What is happening at this site? ({latestImg.image_uid} • Session {latestImg.analysis_session_id})</span>
              </h2>
              <p className="text-xs text-slate-500 mt-0.5">
                {latestImg.project_name} • {latestImg.zone} • Synthesized from {narrative.completed_agents_count}/7 completed agents
              </p>
              <div className="flex flex-wrap gap-3 text-[11px] text-slate-500 mt-1">
                <span><strong>Uploaded:</strong> {formatLocalDateTime(latestImg.uploaded_at)}</span>
                <span><strong>Analysis Started:</strong> {formatLocalDateTime(latestImg.analysis_started_at)}</span>
                <span><strong>Completed:</strong> {formatLocalDateTime(latestImg.analysis_completed_at, 'In Progress')}</span>
              </div>
            </div>
            <span className={`px-3 py-1 rounded-full text-xs font-bold border self-start sm:self-auto ${
              latestImg.orchestration_status === 'completed'
                ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                : 'bg-amber-50 text-amber-800 border-amber-200'
            }`}>
              Orchestration: {latestImg.orchestration_status}
            </span>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
            <div className="lg:col-span-5 space-y-2">
              <div className="rounded-xl overflow-hidden border border-slate-200 bg-slate-950">
                <img
                  src={getFullImgUrl(latestImg.annotated_url || latestImg.original_url)}
                  alt="Latest annotated construction site evidence"
                  className="w-full max-h-72 object-contain"
                />
              </div>
              <div className="flex items-center justify-between text-[11px] text-slate-500">
                <span>Hash: <code className="font-mono">{latestImg.image_hash ? latestImg.image_hash.slice(0, 14) + '...' : 'N/A'}</code></span>
                <Link to="/app/vision" className="text-blue-600 font-bold hover:underline">Analyze new photo →</Link>
              </div>
            </div>

            <div className="lg:col-span-7 space-y-3 text-xs">
              <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200">
                <span className="font-bold text-slate-900 block mb-0.5">1. Detected Scene &amp; PPE</span>
                <p className="text-slate-700">{narrative.what_was_detected}</p>
              </div>
              <div className="p-3.5 rounded-xl bg-emerald-50/50 border border-emerald-200">
                <span className="font-bold text-emerald-900 block mb-0.5">2. Safety Compliance Status</span>
                <p className="text-emerald-800">{narrative.compliance_status}</p>
              </div>
              <div className="p-3.5 rounded-xl bg-amber-50/50 border border-amber-200">
                <span className="font-bold text-amber-900 block mb-0.5">3. Hazard Seriousness &amp; Risk Score</span>
                <p className="text-amber-800">{narrative.hazard_seriousness}</p>
              </div>
              <div className="p-3.5 rounded-xl bg-indigo-50/50 border border-indigo-200">
                <span className="font-bold text-indigo-900 block mb-0.5">4. Insurance Exposure Indicators</span>
                <p className="text-indigo-800">{narrative.potential_insurance_risks}</p>
              </div>
              {narrative.immediate_actions?.length > 0 && (
                <div className="p-3.5 rounded-xl bg-blue-50/60 border border-blue-200">
                  <span className="font-bold text-blue-900 block mb-1">5. Recommended Immediate Actions</span>
                  <ul className="list-disc pl-4 text-blue-800 space-y-0.5">
                    {narrative.immediate_actions.map((act, i) => <li key={i}>{act}</li>)}
                  </ul>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* SECTION: AGENT INTELLIGENCE OVERVIEW (ALL 7 SPECIALIZED AGENTS) */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-base font-black text-slate-900 flex items-center gap-2">
              <Bot className="w-5 h-5 text-blue-600" />
              <span>Multi-Agent Intelligence Overview</span>
            </h2>
            <p className="text-xs text-slate-500">Click any agent card to open its live dedicated dashboard</p>
          </div>
          <Link to="/app/agents" className="text-xs font-bold text-blue-600 hover:underline flex items-center gap-1">
            <span>Open Orchestrator Hub</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {agentCards.map((card) => (
            <Link
              key={card.agent_name}
              to={`${card.route}${selectedAnalysisId ? `?vision_analysis_id=${selectedAnalysisId}` : '?scope=overview'}`}
              className="bg-white p-5 rounded-2xl border border-slate-200 hover:border-blue-400 hover:shadow-md transition-all flex flex-col justify-between space-y-3 group"
            >
              <div className="space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-bold text-sm text-slate-900 group-hover:text-blue-600 transition-colors">
                    {card.display_name}
                  </span>
                  <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold border uppercase ${
                    card.status === 'completed' ? 'bg-emerald-50 text-emerald-700 border-emerald-200' :
                    card.status === 'failed' ? 'bg-red-50 text-red-700 border-red-200' :
                    card.status === 'running' ? 'bg-blue-50 text-blue-700 border-blue-200' :
                    'bg-slate-100 text-slate-600 border-slate-200'
                  }`}>
                    {card.status}
                  </span>
                </div>
                <p className="text-xs text-slate-600 line-clamp-2">{card.latest_summary}</p>
              </div>

              <div className="pt-2 border-t border-slate-100 flex items-center justify-between text-[11px] text-slate-400">
                <span>{card.findings_count} finding(s) • {card.duration_ms} ms</span>
                <span className="text-blue-600 font-bold group-hover:translate-x-0.5 transition-transform">Open →</span>
              </div>
            </Link>
          ))}
        </div>
      </div>

      {/* SECTION: UNIFIED EVENT FEED */}
      <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-4">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3 pb-3 border-b border-slate-100">
          <div>
            <h2 className="text-base font-black text-slate-900">Unified Event Feed</h2>
            <p className="text-xs text-slate-500">Deduplicated safety events linked to uploaded images, agents, and PDF insurance reports</p>
          </div>
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <select
              value={filterProject}
              onChange={(e) => setFilterProject(e.target.value)}
              className="bg-slate-50 border border-slate-200 rounded-xl px-2.5 py-1.5 text-xs font-semibold"
            >
              <option value="">All Projects</option>
              {projects.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </select>
            <select
              value={filterSeverity}
              onChange={(e) => setFilterSeverity(e.target.value)}
              className="bg-slate-50 border border-slate-200 rounded-xl px-2.5 py-1.5 text-xs font-semibold"
            >
              <option value="">All Severities</option>
              <option value="High">High</option>
              <option value="Medium">Medium</option>
              <option value="Low">Low</option>
            </select>
            <select
              value={filterStatus}
              onChange={(e) => setFilterStatus(e.target.value)}
              className="bg-slate-50 border border-slate-200 rounded-xl px-2.5 py-1.5 text-xs font-semibold"
            >
              <option value="">All Statuses</option>
              <option value="alert_generated">Alert Generated</option>
              <option value="no_alert">No Alert</option>
              <option value="resolved">Resolved</option>
            </select>
            <select
              value={filterSource}
              onChange={(e) => setFilterSource(e.target.value)}
              className="bg-slate-50 border border-slate-200 rounded-xl px-2.5 py-1.5 text-xs font-semibold"
            >
              <option value="">All Sources</option>
              <option value="camera_vision">camera_vision</option>
              <option value="safety_agent">safety_agent</option>
            </select>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 text-slate-500 uppercase font-bold border-b border-slate-200">
              <tr>
                <th className="py-3 px-4">Event ID</th>
                <th className="py-3 px-4">Event Type</th>
                <th className="py-3 px-4">Project / Zone</th>
                <th className="py-3 px-4">Risk Level</th>
                <th className="py-3 px-4">Source</th>
                <th className="py-3 px-4">Status</th>
                <th className="py-3 px-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {unifiedEvents.length === 0 ? (
                <tr>
                  <td colSpan={7} className="py-8 text-center text-slate-400">No events match the current filter criteria.</td>
                </tr>
              ) : (
                unifiedEvents.slice(0, 15).map((ev) => (
                  <tr key={ev.id} className="hover:bg-slate-50/70">
                    <td className="py-3 px-4 font-mono font-bold text-slate-800">{ev.id}</td>
                    <td className="py-3 px-4 font-bold text-slate-900">
                      {ev.event_type}
                      {ev.repeat_count > 1 && (
                        <span className="ml-1.5 px-1.5 py-0.5 rounded bg-blue-100 text-blue-800 text-[10px]">
                          {ev.repeat_count}x
                        </span>
                      )}
                    </td>
                    <td className="py-3 px-4 text-slate-600">
                      <span className="font-semibold text-slate-800 block">{ev.project_name}</span>
                      <span className="text-[11px] block">{ev.zone}</span>
                      <span className="text-[10px] text-slate-400">{formatLocalDateTime(ev.timestamp)}</span>
                    </td>
                    <td className="py-3 px-4">
                      <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold border ${
                        ev.risk_level === 'High' ? 'bg-red-50 text-red-700 border-red-200' :
                        ev.risk_level === 'Medium' ? 'bg-amber-50 text-amber-700 border-amber-200' :
                        'bg-emerald-50 text-emerald-700 border-emerald-200'
                      }`}>{ev.risk_level}</span>
                    </td>
                    <td className="py-3 px-4 font-mono text-[11px] text-slate-500">{ev.source_agent}</td>
                    <td className="py-3 px-4">
                      <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 font-bold text-[11px]">{ev.event_status}</span>
                    </td>
                    <td className="py-3 px-4 text-right space-x-2">
                      <Link
                        to={`/app/events/${ev.id}`}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-blue-50 hover:bg-blue-100 text-blue-700 font-bold"
                      >
                        <span>Details</span>
                        <ExternalLink className="w-3 h-3" />
                      </Link>
                      <button
                        onClick={() => reportsApi.downloadEventPdf(ev.id, true)}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-indigo-50 hover:bg-indigo-100 text-indigo-700 font-bold"
                        title="Download Insurance Risk PDF"
                      >
                        <Download className="w-3 h-3" />
                        <span>PDF</span>
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* SECTION: RISK INTELLIGENCE GAUGE & SAFETY PERFORMANCE TREND */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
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

        <div className="lg:col-span-8 bg-white p-6 rounded-2xl border border-slate-200 shadow-sm flex flex-col justify-between">
          <div className="flex items-center justify-between pb-3 border-b border-slate-100">
            <div>
              <h3 className="text-base font-bold text-slate-900">Safety Performance</h3>
              <p className="text-xs text-slate-500">7-Day Site Risk Index Velocity (Computed from DB history)</p>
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
            <span>Calculated from active project hazards and agent execution runs</span>
            <Link to="/app/site-risks" className="font-bold text-blue-600 hover:underline flex items-center gap-1">
              <span>View all site risks</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>
        </div>
      </div>

      {/* SECTION: PRIORITY HAZARDS & RECENT ALERTS */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-7 bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-4">
          <div className="flex items-center justify-between pb-3 border-b border-slate-100">
            <div>
              <h3 className="text-base font-bold text-slate-900">Priority Hazards</h3>
              <p className="text-xs text-slate-500">Top 5 non-resolved hazards ranked by severity × likelihood</p>
            </div>
            <Link to="/app/site-risks" className="text-xs font-bold text-blue-600 hover:underline">View all</Link>
          </div>
          <div className="space-y-2.5">
            {(!data?.priority_hazards || data.priority_hazards.length === 0) ? (
              <div className="py-8 text-center text-xs text-slate-400">No active hazards found.</div>
            ) : (
              data.priority_hazards.map((hazard) => (
                <div key={hazard.id} className="p-3.5 rounded-xl bg-slate-50 border border-slate-100 flex items-center justify-between gap-4">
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
                    <span className="px-2.5 py-1 rounded-lg text-xs font-extrabold bg-blue-100 text-blue-700">Score {hazard.hazard_score}</span>
                    <span className={`px-2 py-0.5 rounded text-[11px] font-bold ${
                      hazard.status === 'Open' ? 'bg-amber-100 text-amber-800' : 'bg-blue-100 text-blue-800'
                    }`}>{hazard.status}</span>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>

        <div className="lg:col-span-5 bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-4">
          <div className="flex items-center justify-between pb-3 border-b border-slate-100">
            <div>
              <h3 className="text-base font-bold text-slate-900">Recent Alerts</h3>
              <p className="text-xs text-slate-500">Proactive autonomous safety alerts</p>
            </div>
            <Link to="/app/alerts" className="text-xs font-bold text-blue-600 hover:underline">Notification center</Link>
          </div>
          <div className="space-y-2.5">
            {(!data?.recent_alerts || data.recent_alerts.length === 0) ? (
              <div className="py-8 text-center text-xs text-slate-400">No alerts logged.</div>
            ) : (
              data.recent_alerts.map((alert) => (
                <div
                  key={alert.id}
                  className={`p-3 rounded-xl border text-xs space-y-1 ${
                    alert.level === 'critical' ? 'bg-red-50/70 border-red-200 text-red-900' :
                    alert.level === 'warning' ? 'bg-amber-50/70 border-amber-200 text-amber-900' :
                    'bg-blue-50/70 border-blue-200 text-blue-900'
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
                <Tooltip />
                <Bar dataKey="count" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="lg:col-span-7 bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-4">
          <div>
            <h3 className="text-base font-bold text-slate-900">Hazards by Risk Category</h3>
            <p className="text-xs text-slate-500">Distribution across operational safety categories</p>
          </div>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data?.hazards_by_category || []} margin={{ top: 10, right: 10, left: -20, bottom: 25 }}>
                <XAxis dataKey="category" tick={{ fontSize: 10, fill: '#64748b' }} interval={0} angle={-25} textAnchor="end" />
                <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#64748b' }} axisLine={false} tickLine={false} />
                <Tooltip />
                <Bar dataKey="count" fill="#3b82f6" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* SECTION: OSHA INDUSTRY BENCHMARK CARD */}
      <OshaBenchmarkCard oshaBenchmarks={oshaData} hazardsByCategory={data?.hazards_by_category || []} />
    </div>
  );
};

export default OverviewPage;
