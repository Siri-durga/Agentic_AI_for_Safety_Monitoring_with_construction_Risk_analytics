import React, { useState, useEffect } from 'react';
import {
  Bot,
  Play,
  CheckCircle2,
  Clock,
  Sparkles,
  AlertTriangle,
  ArrowRight,
  ShieldCheck,
  Workflow,
  Layers,
  ChevronRight,
  Activity,
  History,
  FileText
} from 'lucide-react';
import { agentApi, projectsApi } from '../api/client';

const AiAgentsPage = () => {
  const [projects, setProjects] = useState([]);
  const [selectedProjectId, setSelectedProjectId] = useState('');
  const [running, setRunning] = useState(false);
  const [runResult, setRunResult] = useState(null);
  const [runHistory, setRunHistory] = useState([]);
  const [loadingHistory, setLoadingHistory] = useState(true);

  const fetchInitialData = async () => {
    try {
      const [projRes, runsRes] = await Promise.all([
        projectsApi.list(),
        agentApi.listRuns(),
      ]);
      setProjects(projRes.data);
      setRunHistory(runsRes.data);

      if (projRes.data.length > 0 && !selectedProjectId) {
        setSelectedProjectId(projRes.data[0].id.toString());
      }
    } catch (err) {
      console.error('Failed to load agent initial data:', err);
    } finally {
      setLoadingHistory(false);
    }
  };

  useEffect(() => {
    fetchInitialData();
  }, []);

  const handleRunAgent = async () => {
    if (!selectedProjectId) return;
    setRunning(true);
    setRunResult(null);
    try {
      const res = await agentApi.runAgent(parseInt(selectedProjectId));
      setRunResult(res.data);
      // Refresh run history
      const runsRes = await agentApi.listRuns();
      setRunHistory(runsRes.data);
    } catch (err) {
      alert(err.response?.data?.detail || 'Agent execution failed.');
    } finally {
      setRunning(false);
    }
  };

  const selectedProject = projects.find((p) => p.id === parseInt(selectedProjectId));
  const latestRunForProject = runHistory.find((r) => r.project_id === parseInt(selectedProjectId));

  return (
    <div className="space-y-8 animate-fadeIn">
      {/* Top Header */}
      <div>
        <h1 className="text-2xl font-black text-slate-900 tracking-tight">
          Agentic Risk Intelligence
        </h1>
        <p className="text-xs text-slate-500 mt-1">
          Autonomous multi-agent workflows managing site safety, compliance triggers and continuous telemetry
        </p>
      </div>

      {/* CORE LIVE AGENT: SITE RISK AGENT CARD */}
      <div className="bg-white rounded-2xl border-2 border-blue-500/30 p-8 shadow-xl shadow-blue-500/5 relative overflow-hidden space-y-6">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-6 pb-6 border-b border-slate-100">
          <div className="flex items-start gap-4">
            <div className="w-14 h-14 rounded-2xl bg-blue-600 text-white flex items-center justify-center shrink-0 shadow-lg shadow-blue-600/30">
              <Bot className="w-8 h-8" />
            </div>
            <div>
              <div className="flex items-center gap-3">
                <h2 className="text-xl font-extrabold text-slate-900">Site Risk Agent</h2>
                <span className="px-3 py-1 rounded-full text-xs font-bold bg-emerald-50 text-emerald-700 border border-emerald-200 flex items-center gap-1.5">
                  <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
                  <span>Operational (LangGraph)</span>
                </span>
              </div>
              <p className="text-xs text-slate-600 max-w-2xl mt-1.5 leading-relaxed">
                Autonomous StateGraph workflow. Continuously evaluates weather telemetry, overdue equipment inspections, and YOLO vision streams to calculate risk indices, generate mitigations, and issue alerts.
              </p>
            </div>
          </div>

          {/* Project Selector & Run Button */}
          <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-3 shrink-0">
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
              onClick={handleRunAgent}
              disabled={running || !selectedProjectId}
              className="px-6 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-xs font-bold shadow-lg shadow-blue-600/25 transition-all hover:scale-[1.02] flex items-center justify-center gap-2 disabled:opacity-50"
            >
              {running ? (
                <>
                  <span className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin"></span>
                  <span>Executing Nodes...</span>
                </>
              ) : (
                <>
                  <Play className="w-4 h-4 fill-current" />
                  <span>Run agent now</span>
                </>
              )}
            </button>
          </div>
        </div>

        {/* Telemetry Status Bar for Selected Project */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 text-xs">
          <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-100">
            <span className="text-slate-400 block text-[11px] font-semibold">Active Project</span>
            <span className="font-bold text-slate-800 text-sm">{selectedProject?.name || '—'}</span>
          </div>
          <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-100">
            <span className="text-slate-400 block text-[11px] font-semibold">Current Risk Score</span>
            <span className="font-bold text-slate-800 text-sm">{selectedProject?.risk_score || 0}/100</span>
          </div>
          <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-100">
            <span className="text-slate-400 block text-[11px] font-semibold">Last Execution</span>
            <span className="font-bold text-slate-800 text-sm">
              {latestRunForProject ? new Date(latestRunForProject.started_at).toLocaleTimeString() : 'Never'}
            </span>
          </div>
          <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-100">
            <span className="text-slate-400 block text-[11px] font-semibold">Hazards Flagged</span>
            <span className="font-bold text-slate-800 text-sm">
              {latestRunForProject ? `${latestRunForProject.hazards_found} hazards` : '0 hazards'}
            </span>
          </div>
        </div>

        {/* VISUALIZED EXECUTION STEPS (AFTER A RUN) */}
        {runResult && (
          <div className="mt-6 pt-6 border-t border-slate-100 space-y-4 animate-fadeIn">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                <Workflow className="w-4 h-4 text-blue-600" />
                <span>LangGraph Workflow Execution Steps</span>
              </h3>
              <span className="text-xs text-slate-500 font-mono">
                Run #{runResult.agent_run?.id} • Score: {runResult.agent_run?.risk_score}/100
              </span>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
              {runResult.steps?.map((step, idx) => (
                <div key={idx} className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-blue-700 font-mono">
                      {idx + 1}. {step.node}
                    </span>
                    <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-100 text-emerald-800">
                      {step.status}
                    </span>
                  </div>
                  <p className="text-xs text-slate-600 leading-snug">
                    {step.message}
                  </p>
                </div>
              ))}
            </div>

            <div className="p-4 rounded-xl bg-blue-50/70 border border-blue-200 text-xs text-blue-900 space-y-1">
              <span className="font-bold block">Agent Execution Summary:</span>
              <p>{runResult.agent_run?.summary}</p>
            </div>
          </div>
        )}
      </div>

      {/* ROADMAP AGENTS (COMING IN LATER MILESTONES) */}
      <div className="space-y-4">
        <h3 className="text-sm font-bold uppercase tracking-wider text-slate-500">
          Roadmap Agents (Coming in later milestones)
        </h3>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="p-6 rounded-2xl bg-white/60 border border-slate-200 opacity-70 space-y-3">
            <div className="flex items-center justify-between">
              <div className="p-2.5 rounded-xl bg-slate-100 text-slate-400">
                <ShieldCheck className="w-5 h-5" />
              </div>
              <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-slate-100 text-slate-500">
                Milestone 2
              </span>
            </div>
            <h4 className="font-bold text-sm text-slate-700">Safety Agent</h4>
            <p className="text-xs text-slate-500">
              Conducts automated pre-shift toolbox briefings, verifies digital worker certifications, and orchestrates daily safety audits.
            </p>
          </div>

          <div className="p-6 rounded-2xl bg-white/60 border border-slate-200 opacity-70 space-y-3">
            <div className="flex items-center justify-between">
              <div className="p-2.5 rounded-xl bg-slate-100 text-slate-400">
                <FileText className="w-5 h-5" />
              </div>
              <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-slate-100 text-slate-500">
                Milestone 2
              </span>
            </div>
            <h4 className="font-bold text-sm text-slate-700">Compliance Agent</h4>
            <p className="text-xs text-slate-500">
              Scans site records against statutory building authority mandates, municipal permits, and mandatory OSHA documentation standards.
            </p>
          </div>

          <div className="p-6 rounded-2xl bg-white/60 border border-slate-200 opacity-70 space-y-3">
            <div className="flex items-center justify-between">
              <div className="p-2.5 rounded-xl bg-slate-100 text-slate-400">
                <Activity className="w-5 h-5" />
              </div>
              <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-slate-100 text-slate-500">
                Milestone 3
              </span>
            </div>
            <h4 className="font-bold text-sm text-slate-700">Insurance Agent</h4>
            <p className="text-xs text-slate-500">
              Analyzes real-time loss reduction indices, builder's risk warranties, and compiles actuarial premium reduction claims.
            </p>
          </div>

          <div className="p-6 rounded-2xl bg-white/60 border border-slate-200 opacity-70 space-y-3">
            <div className="flex items-center justify-between">
              <div className="p-2.5 rounded-xl bg-slate-100 text-slate-400">
                <Layers className="w-5 h-5" />
              </div>
              <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-slate-100 text-slate-500">
                Milestone 3
              </span>
            </div>
            <h4 className="font-bold text-sm text-slate-700">Reporting Agent</h4>
            <p className="text-xs text-slate-500">
              Autonomously synthesizes weekly executive reports, incident logs, and board-level risk mitigation briefs.
            </p>
          </div>
        </div>
      </div>

      {/* PAST RUNS HISTORY */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 space-y-4">
        <div className="flex items-center justify-between pb-3 border-b border-slate-100">
          <div className="flex items-center gap-2">
            <History className="w-4 h-4 text-blue-600" />
            <h3 className="text-sm font-bold text-slate-900">Execution Audit Trail</h3>
          </div>
          <span className="text-xs text-slate-400 font-medium">
            {runHistory.length} total agent runs logged
          </span>
        </div>

        {runHistory.length === 0 ? (
          <p className="text-xs text-slate-400 text-center py-6">No historical runs recorded yet.</p>
        ) : (
          <div className="divide-y divide-slate-100 text-xs">
            {runHistory.map((run) => (
              <div key={run.id} className="py-3 flex items-center justify-between">
                <div>
                  <span className="font-bold text-slate-800">
                    Run #{run.id} • {projects.find((p) => p.id === run.project_id)?.name || `Project #${run.project_id}`}
                  </span>
                  <p className="text-[11px] text-slate-500 mt-0.5">{run.summary}</p>
                </div>
                <div className="text-right shrink-0">
                  <span className="font-extrabold text-blue-700 block">Score: {run.risk_score}/100</span>
                  <span className="text-[10px] text-slate-400">
                    {new Date(run.started_at).toLocaleString()}
                  </span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

export default AiAgentsPage;
