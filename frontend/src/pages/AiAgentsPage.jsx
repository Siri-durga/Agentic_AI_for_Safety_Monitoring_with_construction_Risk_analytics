import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import {
  Bot, Play, Workflow, History, RefreshCw, ArrowRight,
  CheckCircle2, AlertTriangle, XCircle
} from 'lucide-react';
import { agentApi, agentsMultiApi, projectsApi } from '../api/client';

const AiAgentsPage = () => {
  const [projects, setProjects] = useState([]);
  const [selectedProjectId, setSelectedProjectId] = useState('');
  const [overview, setOverview] = useState(null);
  const [orchestrating, setOrchestrating] = useState(false);
  const [orchResult, setOrchResult] = useState(null);
  const [runningLegacy, setRunningLegacy] = useState(false);
  const [legacyResult, setLegacyResult] = useState(null);
  const [runHistory, setRunHistory] = useState([]);
  const [loading, setLoading] = useState(true);

  const fetchAll = async (pid) => {
    try {
      const targetPid = pid || selectedProjectId;
      const params = targetPid ? { project_id: targetPid } : {};
      const [projRes, ovRes, runsRes] = await Promise.all([
        projectsApi.list(),
        agentsMultiApi.getOverview(params),
        agentApi.listRuns(params),
      ]);
      setProjects(projRes.data || []);
      setOverview(ovRes.data);
      setRunHistory(runsRes.data || []);

      if ((projRes.data || []).length > 0 && !selectedProjectId) {
        setSelectedProjectId(projRes.data[0].id.toString());
      }
    } catch (err) {
      console.error('Failed to load agent hub data:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAll();
  }, [selectedProjectId]);

  const handleRunOrchestrator = async () => {
    if (!selectedProjectId) return;
    setOrchestrating(true);
    setOrchResult(null);
    try {
      const res = await agentsMultiApi.orchestrate(parseInt(selectedProjectId));
      setOrchResult(res.data);
      await fetchAll(selectedProjectId);
    } catch (err) {
      alert(err.response?.data?.detail || 'Central Orchestrator execution failed.');
    } finally {
      setOrchestrating(false);
    }
  };

  const handleRunSiteRiskLegacy = async () => {
    if (!selectedProjectId) return;
    setRunningLegacy(true);
    setLegacyResult(null);
    try {
      const res = await agentApi.runAgent(parseInt(selectedProjectId));
      setLegacyResult(res.data);
      await fetchAll(selectedProjectId);
    } catch (err) {
      alert(err.response?.data?.detail || 'Site Risk Agent execution failed.');
    } finally {
      setRunningLegacy(false);
    }
  };

  const agents = overview?.agents || [];

  return (
    <div className="space-y-8 animate-fadeIn max-w-7xl mx-auto pb-12">
      {/* Header & Central Orchestrator Trigger */}
      <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm flex flex-col lg:flex-row lg:items-center justify-between gap-5">
        <div>
          <h1 className="text-2xl font-black text-slate-900 tracking-tight flex items-center gap-2.5">
            <Bot className="w-7 h-7 text-blue-600" />
            <span>Multi-Agent Intelligence Orchestrator</span>
          </h1>
          <p className="text-xs text-slate-500 mt-1 max-w-2xl">
            LangGraph-coordinated multi-agent platform. Every agent analyzes the same uploaded site evidence independently with partial-failure isolation and safe retry.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <select
            value={selectedProjectId}
            onChange={(e) => setSelectedProjectId(e.target.value)}
            className="bg-slate-50 border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs font-bold text-slate-800 focus:outline-none focus:border-blue-500"
          >
            {projects.map((p) => (
              <option key={p.id} value={p.id}>{p.name}</option>
            ))}
          </select>

          <button
            onClick={handleRunOrchestrator}
            disabled={orchestrating || !selectedProjectId}
            className="px-5 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-bold shadow-md shadow-blue-600/20 flex items-center gap-2 disabled:opacity-50"
          >
            {orchestrating ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Workflow className="w-4 h-4" />}
            <span>{orchestrating ? 'Orchestrating All 7 Agents...' : 'Run All Agents (Orchestrator)'}</span>
          </button>
        </div>
      </div>

      {/* Latest Orchestration Result */}
      {orchResult && (
        <div className="bg-slate-900 text-white rounded-2xl p-6 shadow-lg space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 text-emerald-400" />
              <span>Orchestration Run #{orchResult.parent_run_id} ({orchResult.overall_status})</span>
            </h2>
            <span className="text-xs font-mono text-blue-300">
              Unified Risk Score: {orchResult.unified_risk_score}/100
            </span>
          </div>
          <p className="text-xs text-slate-300">{orchResult.summary}</p>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
            {Object.entries(orchResult.agent_results || {}).map(([name, info]) => (
              <div key={name} className="p-3 rounded-xl bg-slate-800 border border-slate-700 space-y-1">
                <div className="flex items-center justify-between">
                  <span className="font-bold text-white">{name}</span>
                  <span className={`px-1.5 py-0.5 rounded text-[10px] font-bold ${
                    info.status === 'completed' ? 'bg-emerald-500/20 text-emerald-300' : 'bg-red-500/20 text-red-300'
                  }`}>{info.status}</span>
                </div>
                <p className="text-[11px] text-slate-400 line-clamp-2">{info.summary || info.error}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* ALL 7 LIVE SPECIALIZED AGENTS */}
      <div className="space-y-4">
        <h2 className="text-sm font-bold uppercase tracking-wider text-slate-500">
          Specialized Agents (Click to open individual live dashboard)
        </h2>

        {loading ? (
          <div className="py-12 text-center text-xs text-slate-500">Loading agent statuses...</div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
            {agents.map((ag) => (
              <Link
                key={ag.agent_name}
                to={ag.route}
                className="bg-white rounded-2xl border border-slate-200 hover:border-blue-400 hover:shadow-md p-6 transition-all flex flex-col justify-between space-y-4 group"
              >
                <div className="space-y-2.5">
                  <div className="flex items-center justify-between gap-2">
                    <h3 className="font-extrabold text-base text-slate-900 group-hover:text-blue-600 transition-colors">
                      {ag.display_name}
                    </h3>
                    <span className={`px-2.5 py-0.5 rounded-full text-[10px] font-bold border uppercase ${
                      ag.status === 'completed' ? 'bg-emerald-50 text-emerald-700 border-emerald-200' :
                      ag.status === 'failed' ? 'bg-red-50 text-red-700 border-red-200' :
                      ag.status === 'running' ? 'bg-blue-50 text-blue-700 border-blue-200' :
                      'bg-slate-100 text-slate-600 border-slate-200'
                    }`}>
                      {ag.status}
                    </span>
                  </div>
                  <p className="text-xs text-slate-500">{ag.description}</p>
                  <div className="p-3 rounded-xl bg-slate-50 border border-slate-100 text-xs text-slate-700">
                    {ag.summary}
                  </div>
                </div>

                <div className="pt-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-500">
                  <span>{ag.total_runs} run(s) • {ag.duration_ms} ms</span>
                  <span className="font-bold text-blue-600 flex items-center gap-1">
                    <span>Open Dashboard</span>
                    <ArrowRight className="w-3.5 h-3.5" />
                  </span>
                </div>
              </Link>
            ))}
          </div>
        )}
      </div>

      {/* SITE RISK AGENT WORKFLOW RUNNER (PRESERVED MILESTONE 1 WORKFLOW) */}
      <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-3 border-b border-slate-100">
          <div>
            <h3 className="text-base font-bold text-slate-900">Site Risk Agent (6-Node Observation &amp; Alert Pipeline)</h3>
            <p className="text-xs text-slate-500">Evaluates site observations, rules, scoring, and OSHA insights directly</p>
          </div>
          <button
            onClick={handleRunSiteRiskLegacy}
            disabled={runningLegacy || !selectedProjectId}
            className="px-4 py-2 rounded-xl bg-slate-900 hover:bg-slate-800 text-white text-xs font-bold flex items-center gap-2 self-start sm:self-auto"
          >
            <Play className="w-3.5 h-3.5 fill-current" />
            <span>{runningLegacy ? 'Executing...' : 'Run agent now'}</span>
          </button>
        </div>

        {legacyResult && (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            {(legacyResult.steps || []).map((step, idx) => (
              <div key={idx} className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-xs space-y-1">
                <div className="flex justify-between font-bold text-blue-700 font-mono">
                  <span>{idx + 1}. {step.node}</span>
                  <span className="text-emerald-700">{step.status}</span>
                </div>
                <p className="text-slate-600">{step.message}</p>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* EXECUTION AUDIT TRAIL */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 space-y-4">
        <div className="flex items-center justify-between pb-3 border-b border-slate-100">
          <div className="flex items-center gap-2">
            <History className="w-4 h-4 text-blue-600" />
            <h3 className="text-sm font-bold text-slate-900">Agent Execution Audit Trail</h3>
          </div>
          <span className="text-xs text-slate-400 font-medium">{runHistory.length} recent runs</span>
        </div>

        <div className="divide-y divide-slate-100 text-xs max-h-80 overflow-y-auto">
          {runHistory.map((run) => (
            <div key={run.id} className="py-3 flex items-center justify-between gap-4">
              <div>
                <span className="font-bold text-slate-800">
                  Run #{run.id} • {run.agent_name || 'site_risk_agent'} • {run.status}
                </span>
                <p className="text-[11px] text-slate-500 mt-0.5">{run.summary}</p>
              </div>
              <div className="text-right shrink-0">
                <span className="font-extrabold text-blue-700 block">Score: {run.risk_score}/100</span>
                <span className="text-[10px] text-slate-400">{new Date(run.started_at).toLocaleString()}</span>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};

export default AiAgentsPage;
