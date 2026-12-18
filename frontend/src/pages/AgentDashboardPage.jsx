import React, { useState, useEffect, useRef } from 'react';
import { useParams, Link, useSearchParams } from 'react-router-dom';
import {
  Bot, Play, RefreshCw, AlertTriangle, CheckCircle2, Clock, Camera,
  ShieldCheck, FileText, Coins, Users, ShieldAlert, ArrowLeft, Download,
  Activity, XCircle, ExternalLink, Info
} from 'lucide-react';
import {
  agentsMultiApi, projectsApi, correctiveActionsApi, reportsApi
} from '../api/client';
import { formatLocalDateTime } from '../utils/dateFormat';

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';

const AGENT_META_STYLE = {
  site_monitoring: { icon: Camera, color: 'text-blue-600 bg-blue-50 border-blue-200' },
  risk_assessment: { icon: Activity, color: 'text-orange-600 bg-orange-50 border-orange-200' },
  safety_compliance: { icon: ShieldCheck, color: 'text-emerald-600 bg-emerald-50 border-emerald-200' },
  insurance_risk: { icon: Coins, color: 'text-indigo-600 bg-indigo-50 border-indigo-200' },
  worker_safety: { icon: Users, color: 'text-cyan-600 bg-cyan-50 border-cyan-200' },
  incident_intelligence: { icon: ShieldAlert, color: 'text-rose-600 bg-rose-50 border-rose-200' },
  recommendation: { icon: FileText, color: 'text-violet-600 bg-violet-50 border-violet-200' },
};

const getStatusBadge = (status) => {
  const s = (status || 'idle').toLowerCase();
  if (s === 'completed') return 'bg-emerald-50 text-emerald-700 border-emerald-200';
  if (s === 'running' || s === 'queued') return 'bg-blue-50 text-blue-700 border-blue-200 animate-pulse';
  if (s === 'partial_failure') return 'bg-amber-50 text-amber-700 border-amber-200';
  if (s === 'failed') return 'bg-red-50 text-red-700 border-red-200';
  return 'bg-slate-100 text-slate-600 border-slate-200';
};

const getFullImgUrl = (relPath) => {
  if (!relPath) return '';
  if (relPath.startsWith('http://') || relPath.startsWith('https://')) return relPath;
  const clean = relPath.replace(/\\/g, '/');
  const idx = clean.indexOf('/uploads/');
  if (idx !== -1) return `${API_BASE}${clean.substring(idx)}`;
  return `${API_BASE}${clean.startsWith('/') ? '' : '/'}${clean}`;
};

const AGENT_ALIAS_MAP = {
  'site-monitoring': 'site_monitoring',
  'risk-assessment': 'risk_assessment',
  compliance: 'safety_compliance',
  insurance: 'insurance_risk',
  'worker-safety': 'worker_safety',
  'incident-intelligence': 'incident_intelligence',
  recommendations: 'recommendation',
};

const AgentDashboardPage = ({ fixedAgentName }) => {
  const params = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const rawAgentName = fixedAgentName || params.agentName || 'site_monitoring';
  const agentName = AGENT_ALIAS_MAP[rawAgentName] || rawAgentName;

  const [projects, setProjects] = useState([]);
  const [selectedProjectId, setSelectedProjectId] = useState(searchParams.get('project_id') || '');
  const [selectedAnalysisId, setSelectedAnalysisId] = useState(
    searchParams.get('vision_analysis_id') || searchParams.get('image_id') || ''
  );
  const [sessionFilter, setSessionFilter] = useState(searchParams.get('analysis_session_id') || '');
  const [viewScopeMode, setViewScopeMode] = useState(searchParams.get('scope') || '');
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [downloadingPdf, setDownloadingPdf] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');
  const pollRef = useRef(null);

  const loadProjects = async () => {
    try {
      const res = await projectsApi.list();
      const list = res.data || [];
      setProjects(list);
      if (list.length > 0 && !selectedProjectId && !selectedAnalysisId) {
        setSelectedProjectId(list[0].id.toString());
      }
    } catch (err) {
      console.error('Failed to load projects:', err);
    }
  };

  const fetchDashboard = async (pidOverride, vaOverride) => {
    setErrorMsg('');
    try {
      const pid = pidOverride !== undefined ? pidOverride : selectedProjectId;
      const vaId = vaOverride !== undefined ? vaOverride : selectedAnalysisId;
      const query = {};
      if (pid) query.project_id = parseInt(pid);
      if (vaId) {
        query.vision_analysis_id = parseInt(vaId);
      } else if (sessionFilter) {
        query.analysis_session_id = sessionFilter;
      } else if (viewScopeMode === 'overview') {
        query.scope = 'overview';
      }
      const res = await agentsMultiApi.getDashboard(agentName, query);
      setData(res.data);

      // Keep locked to chosen image without switching silently
      if (!vaId && !sessionFilter && viewScopeMode !== 'overview' && res.data?.selected_image?.id) {
        setSelectedAnalysisId(String(res.data.selected_image.id));
      }

      // If agent is currently running/queued, poll every 3s until done
      const st = res.data?.agent?.status;
      if ((st === 'running' || st === 'queued') && !pollRef.current) {
        pollRef.current = setInterval(() => {
          fetchDashboard(pid, vaId);
        }, 3000);
      } else if (st !== 'running' && st !== 'queued' && pollRef.current) {
        clearInterval(pollRef.current);
        pollRef.current = null;
      }
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to load agent dashboard.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadProjects();
    return () => {
      if (pollRef.current) {
        clearInterval(pollRef.current);
        pollRef.current = null;
      }
    };
  }, []);

  useEffect(() => {
    const next = {};
    if (selectedProjectId) next.project_id = selectedProjectId;
    if (selectedAnalysisId) next.vision_analysis_id = selectedAnalysisId;
    else if (sessionFilter) next.analysis_session_id = sessionFilter;
    else if (viewScopeMode === 'overview') next.scope = 'overview';
    setSearchParams(next, { replace: true });
    setLoading(true);
    fetchDashboard();
  }, [agentName, selectedProjectId, selectedAnalysisId, sessionFilter, viewScopeMode]);

  const handleRunOrRetry = async (isRetry = false) => {
    const pid = selectedProjectId || data?.current_project?.id || projects[0]?.id;
    if (!pid) {
      setErrorMsg('Please create or select a project first.');
      return;
    }
    setRunning(true);
    setErrorMsg('');
    try {
      const vaId = selectedAnalysisId || data?.selected_image?.id || data?.latest_image?.id;
      const query = vaId ? { vision_analysis_id: parseInt(vaId) } : {};
      if (isRetry) {
        await agentsMultiApi.retryAgent(agentName, parseInt(pid), query);
      } else {
        await agentsMultiApi.runAgent(agentName, parseInt(pid), query);
      }
      await fetchDashboard(pid, vaId);
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Agent execution failed.');
    } finally {
      setRunning(false);
    }
  };

  const handleActionStatusChange = async (actionId, newStatus) => {
    try {
      await correctiveActionsApi.update(actionId, { status: newStatus });
      await fetchDashboard();
    } catch (err) {
      alert(err.response?.data?.detail || 'Failed to update corrective action.');
    }
  };

  const handleDownloadProjectReport = async () => {
    const pid = selectedProjectId || data?.current_project?.id;
    if (!pid) return;
    setDownloadingPdf(true);
    try {
      await reportsApi.downloadProjectPdf(parseInt(pid), true);
    } catch (err) {
      alert(err.response?.data?.detail || 'Could not generate project PDF report.');
    } finally {
      setDownloadingPdf(false);
    }
  };

  const metaStyle = AGENT_META_STYLE[agentName] || { icon: Bot, color: 'text-blue-600 bg-blue-50 border-blue-200' };
  const AgentIcon = metaStyle.icon;

  if (loading && !data) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[60vh] space-y-3">
        <div className="w-10 h-10 border-4 border-blue-600 border-t-transparent rounded-full animate-spin"></div>
        <p className="text-xs font-semibold text-slate-500">Loading {agentName.replace('_', ' ')} dashboard...</p>
      </div>
    );
  }

  const agent = data?.agent || {};
  const payload = agent.output_payload || {};
  const domainData = data?.domain_data || {};

  return (
    <div className="space-y-6 animate-fadeIn max-w-7xl mx-auto pb-12">
      {/* Top Breadcrumb & Controls */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 bg-white p-6 rounded-2xl border border-slate-200 shadow-sm">
        <div className="flex items-start gap-4">
          <div className={`w-12 h-12 rounded-2xl border flex items-center justify-center shrink-0 ${metaStyle.color}`}>
            <AgentIcon className="w-6 h-6" />
          </div>
          <div>
            <div className="flex items-center gap-2.5 flex-wrap">
              <Link to="/app/agents" className="text-xs font-bold text-slate-400 hover:text-blue-600 flex items-center gap-1">
                <ArrowLeft className="w-3.5 h-3.5" /> All Agents
              </Link>
              <span className="text-slate-300">/</span>
              <h1 className="text-xl font-black text-slate-900">{agent.display_name || agentName}</h1>
              <span className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold border uppercase tracking-wider ${getStatusBadge(agent.status)}`}>
                {agent.status || 'idle'}
              </span>
            </div>
            <p className="text-xs text-slate-500 mt-1 max-w-2xl">{agent.description}</p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <select
            aria-label="Filter Agent by Project"
            value={selectedProjectId}
            onChange={(e) => {
              setSelectedProjectId(e.target.value);
              setSelectedAnalysisId('');
              setSessionFilter('');
              setViewScopeMode('');
            }}
            className="bg-slate-50 border border-slate-200 rounded-xl px-3 py-2 text-xs font-bold text-slate-800 focus:outline-none focus:border-blue-500"
          >
            {projects.map((p) => (
              <option key={p.id} value={p.id}>{p.name}</option>
            ))}
          </select>

          <select
            aria-label="Filter Agent by Uploaded Image or Session"
            value={viewScopeMode === 'overview' ? '__overview__' : (selectedAnalysisId || '__overview__')}
            onChange={(e) => {
              const v = e.target.value;
              setSessionFilter('');
              if (v === '__overview__') {
                setSelectedAnalysisId('');
                setViewScopeMode('overview');
              } else {
                setViewScopeMode('image');
                setSelectedAnalysisId(v);
              }
            }}
            className="bg-slate-50 border border-slate-200 rounded-xl px-3 py-2 text-xs font-bold text-slate-800 focus:outline-none focus:border-blue-500"
          >
            <option value="__overview__">Project Historical Overview</option>
            {(data?.available_images || []).map((img) => (
              <option key={img.id} value={String(img.id)}>
                {img.image_uid} • {img.analysis_session_id} ({formatLocalDateTime(img.uploaded_at)})
              </option>
            ))}
          </select>

          {agent.status === 'failed' && (
            <button
              onClick={() => handleRunOrRetry(true)}
              disabled={running}
              className="px-4 py-2 rounded-xl bg-amber-500 hover:bg-amber-600 text-white text-xs font-bold flex items-center gap-1.5 shadow-sm"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${running ? 'animate-spin' : ''}`} />
              <span>Retry Failed Agent</span>
            </button>
          )}

          <button
            onClick={() => handleRunOrRetry(false)}
            disabled={running}
            className="px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-bold flex items-center gap-1.5 shadow-md shadow-blue-600/20 disabled:opacity-50"
          >
            {running ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Play className="w-3.5 h-3.5 fill-current" />}
            <span>{running ? 'Running...' : 'Run Agent Now'}</span>
          </button>

          {agentName === 'insurance_risk' && (
            <button
              onClick={handleDownloadProjectReport}
              disabled={downloadingPdf}
              className="px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-bold flex items-center gap-1.5 shadow-md"
            >
              <Download className="w-3.5 h-3.5" />
              <span>{downloadingPdf ? 'Generating PDF...' : 'Download Project Risk PDF'}</span>
            </button>
          )}
        </div>
      </div>

      {errorMsg && (
        <div className="p-4 rounded-xl bg-red-50 border border-red-200 text-xs text-red-800 flex items-center gap-2">
          <XCircle className="w-4 h-4 text-red-600 shrink-0" />
          <span>{errorMsg}</span>
        </div>
      )}

      {agent.error_message && (
        <div className="p-4 rounded-xl bg-red-50 border border-red-200 text-xs text-red-900 flex items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-red-600 shrink-0" />
            <span><strong>Last Execution Error:</strong> {agent.error_message}</span>
          </div>
          <button
            onClick={() => handleRunOrRetry(true)}
            className="px-3 py-1.5 bg-red-600 text-white rounded-lg font-bold hover:bg-red-700 shrink-0"
          >
            Retry Now
          </button>
        </div>
      )}

      {/* Telemetry Strip */}
      <div className="grid grid-cols-2 sm:grid-cols-6 gap-3 text-xs">
        <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-sm">
          <span className="text-slate-400 font-bold uppercase text-[10px]">Current Project</span>
          <p className="font-extrabold text-slate-900 mt-1 truncate">{data?.current_project?.name || 'All Authorized'}</p>
        </div>
        <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-sm">
          <span className="text-slate-400 font-bold uppercase text-[10px]">Image / Session Scope</span>
          <p className="font-extrabold text-blue-700 mt-1 truncate">
            {data?.selected_image ? `${data.selected_image.image_uid}` : 'Historical Overview'}
          </p>
          {data?.selected_image && (
            <span className="text-[10px] font-mono text-slate-400 block truncate">{data.selected_image.analysis_session_id}</span>
          )}
        </div>
        <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-sm">
          <span className="text-slate-400 font-bold uppercase text-[10px]">Agent Started</span>
          <p className="font-extrabold text-slate-900 mt-1">
            {formatLocalDateTime(agent.agent_started_at || agent.last_execution_at, 'Not run yet')}
          </p>
        </div>
        <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-sm">
          <span className="text-slate-400 font-bold uppercase text-[10px]">Agent Completed</span>
          <p className="font-extrabold text-slate-900 mt-1">
            {formatLocalDateTime(agent.agent_completed_at, agent.status === 'running' ? 'In Progress' : '—')}
          </p>
        </div>
        <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-sm">
          <span className="text-slate-400 font-bold uppercase text-[10px]">Duration</span>
          <p className="font-extrabold text-slate-900 mt-1">{agent.duration_ms ?? 0} ms</p>
        </div>
        <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-sm">
          <span className="text-slate-400 font-bold uppercase text-[10px]">Findings / Events</span>
          <p className="font-extrabold text-slate-900 mt-1">{data?.findings?.length || 0} / {data?.associated_events?.length || 0}</p>
        </div>
      </div>

      {/* Latest Agent Summary */}
      {agent.summary && (
        <div className="p-5 rounded-2xl bg-slate-900 text-white shadow-sm flex items-start gap-3">
          <Bot className="w-5 h-5 text-blue-400 shrink-0 mt-0.5" />
          <div>
            <span className="text-[11px] font-bold uppercase tracking-wider text-blue-400 block">Latest Agent Output Summary</span>
            <p className="text-sm text-slate-100 mt-0.5 leading-relaxed">{agent.summary}</p>
          </div>
        </div>
      )}

      {/* DOMAIN-SPECIFIC PANELS */}
      {agentName === 'safety_compliance' && (
        <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-5">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-100 pb-4">
            <div>
              <h2 className="text-base font-bold text-slate-900">Safety Compliance Assessment</h2>
              <p className="text-xs text-slate-500">
                Score computed strictly over assessable requirements. US OSHA standards are benchmarks; India BOCW/IS standards shown as advisory.
              </p>
            </div>
            <div className="px-4 py-2 rounded-xl bg-emerald-50 border border-emerald-200 text-center">
              <span className="text-[10px] font-bold uppercase text-emerald-700 block">Assessable Compliance</span>
              <span className="text-2xl font-black text-emerald-800">
                {domainData.compliance_score !== null && domainData.compliance_score !== undefined
                  ? `${domainData.compliance_score}%`
                  : 'N/A'}
              </span>
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
            <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200">
              <span className="text-emerald-700 font-bold">Compliant</span>
              <p className="text-xl font-black text-emerald-900">{domainData.compliant_count || 0}</p>
            </div>
            <div className="p-3 rounded-xl bg-red-50 border border-red-200">
              <span className="text-red-700 font-bold">Non-Compliant</span>
              <p className="text-xl font-black text-red-900">{domainData.non_compliant_count || 0}</p>
            </div>
            <div className="p-3 rounded-xl bg-amber-50 border border-amber-200">
              <span className="text-amber-700 font-bold">Potential Violation</span>
              <p className="text-xl font-black text-amber-900">{domainData.potential_violation_count || 0}</p>
            </div>
            <div className="p-3 rounded-xl bg-slate-100 border border-slate-200">
              <span className="text-slate-600 font-bold">Unable to Verify</span>
              <p className="text-xl font-black text-slate-800">{domainData.unable_to_verify_count || 0}</p>
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-500 uppercase font-bold border-b border-slate-200">
                <tr>
                  <th className="py-3 px-4">Requirement</th>
                  <th className="py-3 px-4">Standard &amp; Jurisdiction</th>
                  <th className="py-3 px-4">Observed Evidence</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4">Corrective Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(domainData.assessments || []).map((c) => (
                  <tr key={c.id} className="hover:bg-slate-50/70">
                    <td className="py-3 px-4 font-bold text-slate-800">{c.requirement}</td>
                    <td className="py-3 px-4 text-slate-600 font-mono text-[11px]">{c.standard_code}</td>
                    <td className="py-3 px-4 text-slate-700">{c.observed_evidence}</td>
                    <td className="py-3 px-4">
                      <span className={`px-2 py-0.5 rounded-full text-[11px] font-bold border ${
                        c.status === 'Compliant' ? 'bg-emerald-50 text-emerald-700 border-emerald-200' :
                        c.status === 'Non-Compliant' ? 'bg-red-50 text-red-700 border-red-200' :
                        c.status === 'Potential Violation' ? 'bg-amber-50 text-amber-700 border-amber-200' :
                        'bg-slate-100 text-slate-600 border-slate-200'
                      }`}>{c.status}</span>
                    </td>
                    <td className="py-3 px-4 text-slate-600">{c.corrective_action}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {agentName === 'insurance_risk' && (
        <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-5">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-100 pb-4">
            <div>
              <h2 className="text-base font-bold text-slate-900">Insurance Exposure Indicators</h2>
              <p className="text-xs text-slate-500">
                No premiums, claim payouts, or policy coverages are fabricated. {domainData.policy_status}
              </p>
            </div>
            <span className="px-3 py-1 rounded-xl bg-amber-50 border border-amber-200 text-amber-800 text-xs font-bold">
              Policy Info: Unavailable (Not Configured)
            </span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {(domainData.assessments || []).slice(0, 4).map((ia) => (
              <div key={ia.id} className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="font-bold text-sm text-slate-900">{ia.exposure_category}</span>
                  <span className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold border ${
                    ia.exposure_level === 'Critical' ? 'bg-red-100 text-red-800 border-red-200' :
                    ia.exposure_level === 'Elevated' ? 'bg-orange-100 text-orange-800 border-orange-200' :
                    ia.exposure_level === 'Moderate' ? 'bg-amber-100 text-amber-800 border-amber-200' :
                    'bg-emerald-100 text-emerald-800 border-emerald-200'
                  }`}>{ia.exposure_level}</span>
                </div>
                <p className="text-xs text-slate-600">{ia.reasoning}</p>
                {ia.risk_indicators?.length > 0 && (
                  <ul className="list-disc pl-4 text-[11px] text-slate-700 space-y-0.5">
                    {ia.risk_indicators.slice(0, 4).map((ind, idx) => <li key={idx}>{ind}</li>)}
                  </ul>
                )}
                {ia.preventive_measures?.length > 0 && (
                  <p className="text-[11px] text-blue-700 font-medium pt-1">
                    <strong>Preventive:</strong> {ia.preventive_measures[0]}
                  </p>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {agentName === 'risk_assessment' && (payload.hazard_explanations || domainData.hazards) && (
        <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-4">
          <h2 className="text-base font-bold text-slate-900">Transparent Risk Scoring Breakdown</h2>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-500 uppercase font-bold border-b border-slate-200">
                <tr>
                  <th className="py-3 px-4">Hazard</th>
                  <th className="py-3 px-4">Sev / Lik</th>
                  <th className="py-3 px-4">Score</th>
                  <th className="py-3 px-4">Classification</th>
                  <th className="py-3 px-4">Reasoning &amp; Mitigation</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(payload.hazard_explanations || []).map((exp, i) => (
                  <tr key={i} className="hover:bg-slate-50/70">
                    <td className="py-3 px-4 font-bold text-slate-900">{exp.hazard}</td>
                    <td className="py-3 px-4">{exp.severity}/5 × {exp.likelihood}/5</td>
                    <td className="py-3 px-4 font-black text-blue-700">{exp.calculated_score}/25</td>
                    <td className="py-3 px-4">
                      <span className="px-2 py-0.5 rounded bg-slate-100 font-bold text-slate-800">{exp.risk_classification}</span>
                    </td>
                    <td className="py-3 px-4 text-slate-600">
                      <p>{exp.reasoning}</p>
                      <p className="text-blue-700 font-medium mt-0.5">Mitigation: {exp.recommended_mitigation}</p>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {agentName === 'recommendation' && (domainData.corrective_actions || []).length > 0 && (
        <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-4">
          <h2 className="text-base font-bold text-slate-900">Prioritized Corrective Action Tracker</h2>
          <div className="divide-y divide-slate-100">
            {domainData.corrective_actions.map((ca) => (
              <div key={ca.id} className="py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div className="text-xs">
                  <p className="font-bold text-slate-900">{ca.title}</p>
                  <p className="text-slate-500 mt-0.5">{ca.description}</p>
                  <span className="text-[11px] font-semibold text-blue-600">Assigned Role: {ca.assigned_to_role}</span>
                </div>
                <select
                  value={ca.status}
                  onChange={(e) => handleActionStatusChange(ca.id, e.target.value)}
                  className="bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 text-xs font-bold text-slate-800 shrink-0"
                >
                  <option value="Pending">Pending</option>
                  <option value="In Progress">In Progress</option>
                  <option value="Verified">Verified</option>
                </select>
              </div>
            ))}
          </div>
        </div>
      )}

      {agentName === 'worker_safety' && (payload.worker_profiles || []).length > 0 && (
        <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold text-slate-900">Anonymized Worker Safety History</h2>
            <span className="text-[11px] text-slate-500 flex items-center gap-1">
              <Info className="w-3.5 h-3.5" /> Anonymous IDs only; no facial identification
            </span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-500 uppercase font-bold border-b border-slate-200">
                <tr>
                  <th className="py-3 px-4">Worker Ref</th>
                  <th className="py-3 px-4">Events / Detections</th>
                  <th className="py-3 px-4">Top Issue</th>
                  <th className="py-3 px-4">Recommended Training</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {payload.worker_profiles.map((wp) => (
                  <tr key={wp.worker_id}>
                    <td className="py-3 px-4 font-bold text-slate-900">{wp.worker_id}</td>
                    <td className="py-3 px-4">{wp.event_count} events ({wp.cumulative_detections} detections)</td>
                    <td className="py-3 px-4 text-slate-700">{wp.top_violation}</td>
                    <td className="py-3 px-4 text-blue-700 font-medium">{(wp.recommended_training || []).join(', ')}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* LATEST ANALYZED IMAGE EVIDENCE + FINDINGS */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Latest Image */}
        <div className="lg:col-span-5 bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-4">
          <h3 className="text-sm font-bold text-slate-900">
            {data?.selected_image ? `Analyzed Evidence (${data.selected_image.image_uid})` : 'Image Evidence'}
          </h3>
          {data?.latest_image ? (
            <div className="space-y-3">
              <div className="rounded-xl overflow-hidden border border-slate-200 bg-slate-950">
                <img
                  src={getFullImgUrl(data.latest_image.annotated_path || data.latest_image.original_path)}
                  alt="Analyzed site evidence"
                  className="w-full max-h-64 object-contain"
                />
              </div>
              <div className="text-xs text-slate-600 space-y-1">
                <div className="flex justify-between">
                  <span className="font-bold">{data.latest_image.image_uid || `#${data.latest_image.id}`} • {data.latest_image.zone || 'Site Zone'}</span>
                  <span className="font-mono text-[11px]">{data.latest_image.analysis_session_id}</span>
                </div>
                <div className="flex justify-between text-[11px] text-slate-500">
                  <span>Uploaded: {formatLocalDateTime(data.latest_image.uploaded_at || data.latest_image.created_at)}</span>
                  <span>Completed: {formatLocalDateTime(data.latest_image.analysis_completed_at, 'Pending')}</span>
                </div>
              </div>
            </div>
          ) : (
            <p className="text-xs text-slate-400 py-8 text-center">No specific image selected (Project Historical Overview mode).</p>
          )}
        </div>

        {/* Findings List */}
        <div className="lg:col-span-7 bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-4">
          <h3 className="text-sm font-bold text-slate-900">Agent Findings &amp; Evidence Links</h3>
          {(data?.findings || []).length === 0 ? (
            <p className="text-xs text-slate-400 py-8 text-center">No findings recorded yet. Click "Run Agent Now" above.</p>
          ) : (
            <div className="space-y-2.5 max-h-80 overflow-y-auto pr-1">
              {data.findings.map((f) => (
                <div key={f.id} className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 text-xs space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold text-slate-900">{f.title}</span>
                    <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                      f.severity === 'High' ? 'bg-red-100 text-red-800' :
                      f.severity === 'Medium' ? 'bg-amber-100 text-amber-800' :
                      'bg-emerald-100 text-emerald-800'
                    }`}>{f.severity}</span>
                  </div>
                  <p className="text-slate-600">{f.summary}</p>
                  <div className="flex items-center gap-3 text-[10px] text-slate-400 pt-1">
                    {f.vision_analysis_id && <span>Image #{f.vision_analysis_id}</span>}
                    {f.confidence !== null && f.confidence !== undefined && <span>Conf: {(f.confidence * 100).toFixed(0)}%</span>}
                    {f.safety_event_id && (
                      <Link to={`/app/events/${f.safety_event_id}`} className="text-blue-600 font-bold hover:underline">
                        Event {f.safety_event_id} →
                      </Link>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* ASSOCIATED SAFETY EVENTS & EXECUTION HISTORY */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-6 bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-3">
          <h3 className="text-sm font-bold text-slate-900">Associated Safety Events</h3>
          {(data?.associated_events || []).length === 0 ? (
            <p className="text-xs text-slate-400 py-4">No events linked to this project.</p>
          ) : (
            <div className="divide-y divide-slate-100 text-xs max-h-72 overflow-y-auto">
              {data.associated_events.map((ev) => (
                <div key={ev.id} className="py-2.5 flex items-center justify-between gap-3">
                  <div className="min-w-0">
                    <Link to={`/app/events/${ev.id}`} className="font-bold text-blue-600 hover:underline flex items-center gap-1">
                      <span>{ev.id}</span>
                      <ExternalLink className="w-3 h-3" />
                    </Link>
                    <p className="text-slate-700 truncate">{ev.violation_category} • {ev.zone}</p>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 font-bold">{ev.event_status}</span>
                    {agentName === 'insurance_risk' && (
                      <button
                        onClick={() => reportsApi.downloadEventPdf(ev.id, true)}
                        className="p-1.5 rounded-lg bg-indigo-50 text-indigo-700 hover:bg-indigo-100"
                        title="Download Event Insurance PDF"
                      >
                        <Download className="w-3.5 h-3.5" />
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="lg:col-span-6 bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-3">
          <h3 className="text-sm font-bold text-slate-900">Execution History</h3>
          {(data?.execution_history || []).length === 0 ? (
            <p className="text-xs text-slate-400 py-4">No historical executions logged.</p>
          ) : (
            <div className="divide-y divide-slate-100 text-xs max-h-72 overflow-y-auto">
              {data.execution_history.map((run) => (
                <div key={run.id} className="py-2.5 flex items-center justify-between gap-3">
                  <div className="min-w-0">
                    <span className="font-bold text-slate-800">Run #{run.id} ({run.status})</span>
                    <p className="text-slate-500 truncate">{run.summary || run.error_message}</p>
                  </div>
                  <div className="text-right shrink-0 text-[11px] text-slate-400">
                    <span className="block font-mono font-bold text-slate-600">{run.duration_ms} ms</span>
                    <span>{formatLocalDateTime(run.agent_started_at || run.started_at)}</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default AgentDashboardPage;
