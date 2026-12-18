import React, { useState, useEffect } from 'react';
import { useParams, Link } from 'react-router-dom';
import {
  ArrowLeft, Download, CheckCircle2, AlertTriangle, ShieldCheck,
  Coins, Clock, Camera, Bot, FileText, History
} from 'lucide-react';
import { safetyEventsApi, reportsApi } from '../api/client';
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

const EventDetailPage = () => {
  const { eventId } = useParams();
  const [data, setData] = useState(null);
  const [readiness, setReadiness] = useState(null);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState('');
  const [downloading, setDownloading] = useState(false);
  const [resolving, setResolving] = useState(false);
  const [resolutionNotes, setResolutionNotes] = useState('');

  const fetchDetails = async () => {
    setErrorMsg('');
    try {
      const [detRes, readyRes] = await Promise.all([
        safetyEventsApi.getDetails(eventId),
        reportsApi.checkReadiness(eventId).catch(() => ({ data: null })),
      ]);
      setData(detRes.data);
      setReadiness(readyRes?.data || null);
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to load event traceability details.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchDetails();
  }, [eventId]);

  const handleDownloadPdf = async () => {
    setDownloading(true);
    try {
      await reportsApi.downloadEventPdf(eventId, true);
    } catch (err) {
      alert(err.response?.data?.detail || 'Failed to generate PDF report.');
    } finally {
      setDownloading(false);
    }
  };

  const handleResolveEvent = async (e) => {
    e.preventDefault();
    if (!resolutionNotes.trim()) return;
    setResolving(true);
    try {
      await safetyEventsApi.resolve(eventId, { resolution_notes: resolutionNotes });
      setResolutionNotes('');
      await fetchDetails();
    } catch (err) {
      alert(err.response?.data?.detail || 'Failed to resolve event.');
    } finally {
      setResolving(false);
    }
  };

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[60vh] space-y-3">
        <div className="w-10 h-10 border-4 border-blue-600 border-t-transparent rounded-full animate-spin"></div>
        <p className="text-xs font-semibold text-slate-500">Loading event evidence chain...</p>
      </div>
    );
  }

  if (errorMsg || !data) {
    return (
      <div className="p-8 bg-white rounded-2xl border border-red-200 text-center space-y-3 max-w-xl mx-auto mt-12">
        <AlertTriangle className="w-10 h-10 text-red-500 mx-auto" />
        <h2 className="text-lg font-bold text-slate-900">Unable to load event</h2>
        <p className="text-xs text-red-600">{errorMsg}</p>
        <Link to="/app" className="inline-block px-4 py-2 bg-blue-600 text-white rounded-xl text-xs font-bold">
          Back to Overview
        </Link>
      </div>
    );
  }

  const { event, project, vision_analysis, agent_runs, agent_findings, compliance_assessments, insurance_assessments, recommendations, history } = data;

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-14 animate-fadeIn">
      {/* Header */}
      <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 text-xs text-slate-500 font-semibold">
            <Link to="/app" className="hover:text-blue-600 flex items-center gap-1">
              <ArrowLeft className="w-3.5 h-3.5" /> Command Center
            </Link>
            <span>/</span>
            <span className="font-mono text-slate-700">{event.id}</span>
          </div>
          <h1 className="text-2xl font-black text-slate-900 mt-1">{event.violation_category}</h1>
          <p className="text-xs text-slate-500 mt-1">
            Project: <strong>{project.name}</strong> • Zone: <strong>{event.zone}</strong> • Worker Ref: <strong>{event.worker_id}</strong> • Repeat Count: <strong>{event.repeat_count || 1}</strong>
          </p>
          <div className="flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-slate-500 mt-2">
            <span><strong>Image ID:</strong> {vision_analysis?.image_uid || `#${vision_analysis?.id || 'N/A'}`}</span>
            <span><strong>Session ID:</strong> <code className="font-mono">{vision_analysis?.analysis_session_id || event.analysis_session_id || 'N/A'}</code></span>
            <span><strong>Uploaded:</strong> {formatLocalDateTime(vision_analysis?.uploaded_at || vision_analysis?.created_at || event.timestamp)}</span>
            {vision_analysis?.analysis_completed_at && (
              <span><strong>Analysis Completed:</strong> {formatLocalDateTime(vision_analysis.analysis_completed_at)}</span>
            )}
          </div>
          {readiness && (!readiness.is_ready || (readiness.failed_agents || []).length > 0) && (
            <div className="mt-2 px-3 py-1.5 rounded-lg bg-amber-50 border border-amber-200 text-[11px] text-amber-900 inline-flex items-center gap-1.5">
              <AlertTriangle className="w-3.5 h-3.5 text-amber-600 shrink-0" />
              <span>
                {!readiness.is_ready
                  ? `Agents still running: ${readiness.running_agents.join(', ')}`
                  : `Partial failure notice (failed agents: ${readiness.failed_agents.join(', ')})`}
              </span>
            </div>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <span className={`px-3 py-1 rounded-full text-xs font-bold border ${
            event.event_status === 'resolved' ? 'bg-emerald-50 text-emerald-700 border-emerald-200' : 'bg-amber-50 text-amber-800 border-amber-200'
          }`}>
            Status: {event.event_status}
          </span>
          <button
            onClick={handleDownloadPdf}
            disabled={downloading}
            className="px-4 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-bold flex items-center gap-2 shadow-md"
          >
            <Download className="w-4 h-4" />
            <span>{downloading ? 'Generating PDF...' : 'Download Insurance Risk PDF'}</span>
          </button>
        </div>
      </div>

      {/* 1. Original Image -> Annotated Image */}
      <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-4">
        <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2">
          <Camera className="w-4 h-4 text-blue-600" />
          <span>1. Visual Evidence Chain (Original → Annotated)</span>
        </h2>
        {vision_analysis ? (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="space-y-1.5">
              <span className="text-[11px] font-bold uppercase text-slate-500">Original Site Photo</span>
              <div className="rounded-xl overflow-hidden border border-slate-200 bg-slate-950">
                <img src={getFullImgUrl(vision_analysis.original_path)} alt="Original" className="w-full max-h-80 object-contain" />
              </div>
            </div>
            <div className="space-y-1.5">
              <span className="text-[11px] font-bold uppercase text-slate-500">Annotated Detections</span>
              <div className="rounded-xl overflow-hidden border border-slate-200 bg-slate-950">
                <img
                  src={getFullImgUrl(vision_analysis.annotated_path || vision_analysis.original_path)}
                  alt="Annotated"
                  className="w-full max-h-80 object-contain"
                />
              </div>
            </div>
          </div>
        ) : (
          <p className="text-xs text-slate-500">Evidence Ref: {event.evidence_ref || 'No image file attached to this event.'}</p>
        )}
      </div>

      {/* 2. Agent Analysis -> Risk -> Compliance -> Insurance */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Agent & Risk Findings */}
        <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-3">
          <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2">
            <Bot className="w-4 h-4 text-blue-600" />
            <span>2. Multi-Agent &amp; Risk Findings (Project Score: {project.risk_score}/100 - {project.risk_band})</span>
          </h2>
          {agent_findings.length === 0 ? (
            <p className="text-xs text-slate-500">{event.decision_reason}</p>
          ) : (
            <div className="space-y-2 max-h-72 overflow-y-auto">
              {agent_findings.map((f) => (
                <div key={f.id} className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-xs">
                  <span className="font-bold text-blue-700 uppercase text-[10px]">{f.agent_name}</span>
                  <p className="font-bold text-slate-900">{f.title}</p>
                  <p className="text-slate-600 mt-0.5">{f.summary}</p>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Compliance & Insurance Findings */}
        <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-4">
          <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2">
            <ShieldCheck className="w-4 h-4 text-emerald-600" />
            <span>3. Compliance &amp; Insurance Exposure</span>
          </h2>
          <div className="space-y-2">
            {compliance_assessments.slice(0, 4).map((c) => (
              <div key={c.id} className="p-2.5 rounded-xl bg-slate-50 border border-slate-200 text-xs flex justify-between gap-2">
                <div>
                  <p className="font-bold text-slate-800">{c.requirement}</p>
                  <p className="text-[11px] text-slate-500">{c.standard_code}</p>
                </div>
                <span className="font-bold text-slate-800 shrink-0">{c.status}</span>
              </div>
            ))}
          </div>
          <div className="pt-2 border-t border-slate-100 space-y-2">
            <h3 className="text-xs font-bold text-indigo-700 flex items-center gap-1.5">
              <Coins className="w-3.5 h-3.5" /> Insurance Exposure Indicators
            </h3>
            {insurance_assessments.slice(0, 4).map((ia) => (
              <div key={ia.id} className="p-2.5 rounded-xl bg-indigo-50/40 border border-indigo-100 text-xs">
                <div className="flex justify-between font-bold text-slate-800">
                  <span>{ia.exposure_category}</span>
                  <span>{ia.exposure_level}</span>
                </div>
                <p className="text-[11px] text-slate-600 mt-0.5">{ia.reasoning}</p>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* 3. Recommendations & Event Resolution */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-3">
          <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2">
            <FileText className="w-4 h-4 text-violet-600" />
            <span>4. Recommended Corrective Actions</span>
          </h2>
          {recommendations.length === 0 ? (
            <p className="text-xs text-slate-500">No corrective actions logged yet.</p>
          ) : (
            <div className="space-y-2">
              {recommendations.map((r) => (
                <div key={r.id} className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-xs">
                  <span className="px-2 py-0.5 rounded bg-violet-100 text-violet-800 text-[10px] font-bold">{r.priority}</span>
                  <p className="font-bold text-slate-900 mt-1">{r.action_title}</p>
                  <p className="text-slate-600 mt-0.5">{r.rationale}</p>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-4">
          <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2">
            <History className="w-4 h-4 text-slate-600" />
            <span>5. Event Lifecycle &amp; Resolution History</span>
          </h2>

          {event.event_status !== 'resolved' && (
            <form onSubmit={handleResolveEvent} className="p-4 rounded-xl bg-emerald-50/50 border border-emerald-200 space-y-2.5">
              <label className="block text-xs font-bold text-emerald-900">Resolve Event</label>
              <textarea
                rows={2}
                required
                value={resolutionNotes}
                onChange={(e) => setResolutionNotes(e.target.value)}
                placeholder="Document verified corrective action taken on site..."
                className="w-full rounded-xl border border-emerald-300 p-2.5 text-xs focus:outline-none focus:ring-2 focus:ring-emerald-500"
              />
              <button
                type="submit"
                disabled={resolving}
                className="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-bold"
              >
                {resolving ? 'Resolving...' : 'Mark Event Resolved'}
              </button>
            </form>
          )}

          <div className="space-y-2 text-xs">
            {history.map((h) => (
              <div key={h.id} className="p-2.5 rounded-lg bg-slate-50 border border-slate-100">
                <div className="flex justify-between font-bold text-slate-800">
                  <span className="uppercase text-[10px] text-blue-700">{h.action}</span>
                  <span className="text-[10px] text-slate-400">{formatLocalDateTime(h.created_at)}</span>
                </div>
                <p className="text-slate-600 mt-0.5">{h.actor_name}: {h.notes}</p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};

export default EventDetailPage;
