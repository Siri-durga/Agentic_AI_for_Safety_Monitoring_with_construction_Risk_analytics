import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  Plus,
  Upload,
  ClipboardList,
  Filter,
  CheckCircle2,
  Clock,
  Sparkles,
  Info,
  ShieldCheck,
  Camera,
  Trash2,
  RefreshCw,
  Eye,
  FileCheck2
} from 'lucide-react';
import {
  hazardsApi,
  projectsApi,
  observationsApi,
  imagesApi,
  benchmarksApi
} from '../api/client';
import Modal from '../components/Modal';
import OshaBenchmarkCard from '../components/OshaBenchmarkCard';

const CATEGORIES = [
  'Working at Height',
  'Equipment',
  'Electrical',
  'Excavation',
  'Housekeeping',
  'Environmental',
  'PPE',
  'Other',
];

const SiteRisksPage = () => {
  const [hazards, setHazards] = useState([]);
  const [projects, setProjects] = useState([]);
  const [oshaBenchmarks, setOshaBenchmarks] = useState([]);
  const [loading, setLoading] = useState(true);

  // Filters
  const [selectedProjectFilter, setSelectedProjectFilter] = useState('');
  const [selectedStatusFilter, setSelectedStatusFilter] = useState('');
  const [selectedCategoryFilter, setSelectedCategoryFilter] = useState('');

  // Add Hazard Modal
  const [isHazardModalOpen, setIsHazardModalOpen] = useState(false);
  const [hazardProjectId, setHazardProjectId] = useState('');
  const [hazardTitle, setHazardTitle] = useState('');
  const [hazardCategory, setHazardCategory] = useState(CATEGORIES[0]);
  const [hazardSeverity, setHazardSeverity] = useState(3);
  const [hazardLikelihood, setHazardLikelihood] = useState(3);
  const [hazardDescription, setHazardDescription] = useState('');
  const [savingHazard, setSavingHazard] = useState(false);
  const [hazardError, setHazardError] = useState('');

  // Observation Modal
  const [isObsModalOpen, setIsObsModalOpen] = useState(false);
  const [obsProjectId, setObsProjectId] = useState('');
  const [obsWeather, setObsWeather] = useState('Clear');
  const [obsWindSpeed, setObsWindSpeed] = useState(15.0);
  const [obsTemperature, setObsTemperature] = useState(25.0);
  const [obsWorkers, setObsWorkers] = useState(45);
  const [obsEquipOverdue, setObsEquipOverdue] = useState(0);
  const [obsScaffoldStatus, setObsScaffoldStatus] = useState('ok');
  const [obsNotes, setObsNotes] = useState('');
  const [savingObs, setSavingObs] = useState(false);
  const [obsMessage, setObsMessage] = useState('');

  // Image Upload Modal & State
  const [isImageModalOpen, setIsImageModalOpen] = useState(false);
  const [imageProjectId, setImageProjectId] = useState('');
  const [selectedFile, setSelectedFile] = useState(null);
  const [uploadingImage, setUploadingImage] = useState(false);
  const [uploadResult, setUploadResult] = useState(null);
  const [imageError, setImageError] = useState('');

  const fetchData = async () => {
    try {
      const [pRes, bRes] = await Promise.all([
        projectsApi.list(),
        benchmarksApi.getOsha(),
      ]);
      setProjects(pRes.data);
      setOshaBenchmarks(bRes.data);

      if (pRes.data.length > 0) {
        if (!hazardProjectId) setHazardProjectId(pRes.data[0].id.toString());
        if (!obsProjectId) setObsProjectId(pRes.data[0].id.toString());
        if (!imageProjectId) setImageProjectId(pRes.data[0].id.toString());
      }

      await fetchHazards();
    } catch (err) {
      console.error('Failed to load initial risk data:', err);
    } finally {
      setLoading(false);
    }
  };

  const fetchHazards = async () => {
    try {
      const params = {};
      if (selectedProjectFilter) params.project_id = selectedProjectFilter;
      if (selectedStatusFilter) params.status = selectedStatusFilter;
      if (selectedCategoryFilter) params.category = selectedCategoryFilter;
      const res = await hazardsApi.list(params);
      setHazards(res.data);
    } catch (err) {
      console.error('Failed to fetch hazards:', err);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  useEffect(() => {
    fetchHazards();
  }, [selectedProjectFilter, selectedStatusFilter, selectedCategoryFilter]);

  // Status PATCH immediately
  const handleStatusChange = async (hazardId, newStatus) => {
    try {
      await hazardsApi.update(hazardId, { status: newStatus });
      setHazards((prev) =>
        prev.map((h) => (h.id === hazardId ? { ...h, status: newStatus } : h))
      );
    } catch (err) {
      alert('Failed to update hazard status.');
    }
  };

  const handleCreateHazard = async (e) => {
    e.preventDefault();
    setHazardError('');
    if (!hazardTitle.trim()) {
      setHazardError('Please enter a hazard title.');
      return;
    }
    setSavingHazard(true);
    try {
      await hazardsApi.create({
        project_id: parseInt(hazardProjectId),
        title: hazardTitle,
        category: hazardCategory,
        severity: parseInt(hazardSeverity),
        likelihood: parseInt(hazardLikelihood),
        description: hazardDescription,
      });
      setIsHazardModalOpen(false);
      setHazardTitle('');
      setHazardDescription('');
      fetchHazards();
    } catch (err) {
      setHazardError(err.response?.data?.detail || 'Failed to create hazard.');
    } finally {
      setSavingHazard(false);
    }
  };

  const handleCreateObservation = async (e) => {
    e.preventDefault();
    setSavingObs(true);
    setObsMessage('');
    try {
      await observationsApi.create({
        project_id: parseInt(obsProjectId),
        weather: obsWeather,
        wind_speed_kmh: parseFloat(obsWindSpeed),
        temperature_c: parseFloat(obsTemperature),
        workers_on_site: parseInt(obsWorkers),
        equipment_inspection_overdue_count: parseInt(obsEquipOverdue),
        scaffold_inspection_status: obsScaffoldStatus,
        notes: obsNotes,
      });
      setObsMessage('Observation recorded! Rule engine checked for hazards.');
      setTimeout(() => {
        setIsObsModalOpen(false);
        setObsMessage('');
        fetchHazards();
      }, 1200);
    } catch (err) {
      alert(err.response?.data?.detail || 'Failed to log observation.');
    } finally {
      setSavingObs(false);
    }
  };

  const handleImageUpload = async (e) => {
    e.preventDefault();
    if (!selectedFile) {
      setImageError('Please select a JPG or PNG file.');
      return;
    }
    setImageError('');
    setUploadingImage(true);
    setUploadResult(null);

    const formData = new FormData();
    formData.append('file', selectedFile);

    try {
      const res = await imagesApi.upload(parseInt(imageProjectId), formData);
      setUploadResult(res.data);
      fetchHazards();
    } catch (err) {
      setImageError(err.response?.data?.detail || 'Failed to upload and analyze image.');
    } finally {
      setUploadingImage(false);
    }
  };

  const handleDeleteHazard = async (id) => {
    if (window.confirm('Delete this hazard record?')) {
      try {
        await hazardsApi.delete(id);
        setHazards((prev) => prev.filter((h) => h.id !== id));
      } catch (err) {
        alert('Failed to delete hazard.');
      }
    }
  };

  const getProjectName = (pid) => {
    const p = projects.find((proj) => proj.id === pid);
    return p ? p.name : `Project #${pid}`;
  };

  // Group hazards by category for the OSHA benchmark card
  const categoryCounts = CATEGORIES.map((cat) => ({
    category: cat,
    count: hazards.filter((h) => h.category === cat && h.status !== 'Resolved').length,
  }));

  const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';

  return (
    <div className="space-y-8 animate-fadeIn">
      {/* Top Header & Actions */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-black text-slate-900 tracking-tight">
            Site Risks &amp; Hazard Detection
          </h1>
          <p className="text-xs text-slate-500 mt-1">
            Proactive hazard detection from telemetry, IoT sensors, manual inspections, and YOLO vision
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            onClick={() => setIsObsModalOpen(true)}
            className="inline-flex items-center gap-2 px-3.5 py-2.5 rounded-xl bg-white hover:bg-slate-50 border border-slate-200 text-slate-700 text-xs font-bold shadow-sm transition-colors"
          >
            <ClipboardList className="w-4 h-4 text-blue-600" />
            <span>Log Site Observation</span>
          </button>

          <Link
            to="/app/vision"
            className="inline-flex items-center gap-2 px-3.5 py-2.5 rounded-xl bg-white hover:bg-slate-50 border border-slate-200 text-slate-700 text-xs font-bold shadow-sm transition-colors"
          >
            <Camera className="w-4 h-4 text-blue-600" />
            <span>Analyze Site Image (AI Vision)</span>
          </Link>

          <button
            onClick={() => setIsHazardModalOpen(true)}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-xs font-bold shadow-md shadow-blue-600/20 transition-all hover:scale-[1.02]"
          >
            <Plus className="w-4 h-4" />
            <span>Add Hazard</span>
          </button>
        </div>
      </div>

      {/* Filter Bar */}
      <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-sm flex flex-wrap items-center gap-4">
        <div className="flex items-center gap-2 text-xs font-bold text-slate-500">
          <Filter className="w-4 h-4" />
          <span>Filters:</span>
        </div>

        <select
          value={selectedProjectFilter}
          onChange={(e) => setSelectedProjectFilter(e.target.value)}
          className="bg-slate-50 border border-slate-200 rounded-xl px-3 py-1.5 text-xs text-slate-800 focus:outline-none focus:border-blue-500"
        >
          <option value="">All Projects</option>
          {projects.map((p) => (
            <option key={p.id} value={p.id}>{p.name}</option>
          ))}
        </select>

        <select
          value={selectedStatusFilter}
          onChange={(e) => setSelectedStatusFilter(e.target.value)}
          className="bg-slate-50 border border-slate-200 rounded-xl px-3 py-1.5 text-xs text-slate-800 focus:outline-none focus:border-blue-500"
        >
          <option value="">All Statuses</option>
          <option value="Open">Open</option>
          <option value="In Progress">In Progress</option>
          <option value="Resolved">Resolved</option>
        </select>

        <select
          value={selectedCategoryFilter}
          onChange={(e) => setSelectedCategoryFilter(e.target.value)}
          className="bg-slate-50 border border-slate-200 rounded-xl px-3 py-1.5 text-xs text-slate-800 focus:outline-none focus:border-blue-500"
        >
          <option value="">All Categories</option>
          {CATEGORIES.map((cat) => (
            <option key={cat} value={cat}>{cat}</option>
          ))}
        </select>

        {(selectedProjectFilter || selectedStatusFilter || selectedCategoryFilter) && (
          <button
            onClick={() => {
              setSelectedProjectFilter('');
              setSelectedStatusFilter('');
              setSelectedCategoryFilter('');
            }}
            className="text-xs font-bold text-blue-600 hover:underline ml-auto"
          >
            Clear Filters
          </button>
        )}
      </div>

      {/* Hazards Table */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
        {loading ? (
          <div className="py-16 text-center">
            <div className="w-8 h-8 border-4 border-blue-600 border-t-transparent rounded-full animate-spin mx-auto mb-2"></div>
            <p className="text-xs text-slate-500 font-semibold">Loading hazards registry...</p>
          </div>
        ) : hazards.length === 0 ? (
          <div className="py-16 text-center space-y-3">
            <div className="w-12 h-12 rounded-2xl bg-slate-100 text-slate-400 flex items-center justify-center mx-auto">
              <CheckCircle2 className="w-6 h-6 text-emerald-500" />
            </div>
            <h3 className="text-sm font-bold text-slate-700">No hazards detected</h3>
            <p className="text-xs text-slate-500 max-w-sm mx-auto">
              No hazard candidates match your filter criteria. Log observations or upload images to scan for risks.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50/70 text-slate-500 uppercase tracking-wider font-bold border-b border-slate-200">
                <tr>
                  <th className="py-3.5 px-6">Hazard Title</th>
                  <th className="py-3.5 px-6">Category</th>
                  <th className="py-3.5 px-6">Project</th>
                  <th className="py-3.5 px-6">Severity</th>
                  <th className="py-3.5 px-6">Likelihood</th>
                  <th className="py-3.5 px-6">Hazard Score</th>
                  <th className="py-3.5 px-6">Source</th>
                  <th className="py-3.5 px-6">Status</th>
                  <th className="py-3.5 px-6 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 font-medium">
                {hazards.map((h) => (
                  <tr key={h.id} className="hover:bg-slate-50/60 transition-colors">
                    <td className="py-4 px-6 max-w-xs">
                      <p className="font-bold text-slate-900 text-sm">{h.title}</p>
                      {h.recommendation && (
                        <p className="text-[11px] text-slate-500 mt-1 line-clamp-2 italic">
                          💡 {h.recommendation}
                        </p>
                      )}
                    </td>
                    <td className="py-4 px-6">
                      <span className="px-2.5 py-1 rounded-lg text-[11px] font-bold bg-slate-100 text-slate-700 border border-slate-200">
                        {h.category}
                      </span>
                    </td>
                    <td className="py-4 px-6 text-slate-700 font-semibold">
                      {getProjectName(h.project_id)}
                    </td>
                    <td className="py-4 px-6">
                      <span className="font-bold text-slate-800">{h.severity}</span>
                      <span className="text-slate-400">/5</span>
                    </td>
                    <td className="py-4 px-6">
                      <span className="font-bold text-slate-800">{h.likelihood}</span>
                      <span className="text-slate-400">/5</span>
                    </td>
                    <td className="py-4 px-6">
                      <span className="px-2.5 py-1 rounded-lg text-xs font-black bg-blue-100 text-blue-800">
                        {h.hazard_score}
                      </span>
                    </td>
                    <td className="py-4 px-6">
                      <span className="px-2 py-0.5 rounded text-[10px] font-bold uppercase tracking-wider bg-slate-100 text-slate-600">
                        {h.source}
                      </span>
                    </td>
                    <td className="py-4 px-6">
                      {/* Immediate PATCH status dropdown */}
                      <select
                        value={h.status}
                        onChange={(e) => handleStatusChange(h.id, e.target.value)}
                        className={`text-xs font-bold rounded-lg px-2.5 py-1 border transition-colors focus:outline-none ${
                          h.status === 'Resolved'
                            ? 'bg-emerald-50 text-emerald-800 border-emerald-300'
                            : h.status === 'In Progress'
                            ? 'bg-blue-50 text-blue-800 border-blue-300'
                            : 'bg-amber-50 text-amber-800 border-amber-300'
                        }`}
                      >
                        <option value="Open">Open</option>
                        <option value="In Progress">In Progress</option>
                        <option value="Resolved">Resolved</option>
                      </select>
                    </td>
                    <td className="py-4 px-6 text-right">
                      <button
                        onClick={() => handleDeleteHazard(h.id)}
                        className="p-1.5 rounded-lg text-slate-400 hover:text-red-600 hover:bg-slate-100 transition-colors"
                        title="Delete hazard"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* SECTION: OSHA INDUSTRY BENCHMARK CARD */}
      <OshaBenchmarkCard
        oshaBenchmarks={oshaBenchmarks}
        hazardsByCategory={categoryCounts}
      />

      {/* MODAL 1: ADD HAZARD */}
      <Modal
        isOpen={isHazardModalOpen}
        onClose={() => setIsHazardModalOpen(false)}
        title="Add Site Hazard Candidate"
      >
        <form onSubmit={handleCreateHazard} className="space-y-4">
          {hazardError && (
            <div className="p-3 rounded-xl bg-red-50 border border-red-200 text-xs text-red-700">
              {hazardError}
            </div>
          )}

          <div>
            <label className="block text-xs font-bold text-slate-700 uppercase tracking-wider mb-1.5">
              Project *
            </label>
            <select
              value={hazardProjectId}
              onChange={(e) => setHazardProjectId(e.target.value)}
              className="w-full bg-slate-50 border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs text-slate-900 focus:outline-none focus:border-blue-500"
            >
              {projects.map((p) => (
                <option key={p.id} value={p.id}>{p.name}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-bold text-slate-700 uppercase tracking-wider mb-1.5">
              Hazard Title *
            </label>
            <input
              type="text"
              required
              value={hazardTitle}
              onChange={(e) => setHazardTitle(e.target.value)}
              placeholder="e.g. Unprotected scaffold edge"
              className="w-full bg-slate-50 border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs text-slate-900 placeholder-slate-400 focus:outline-none focus:border-blue-500"
            />
          </div>

          <div>
            <label className="block text-xs font-bold text-slate-700 uppercase tracking-wider mb-1.5">
              Risk Category *
            </label>
            <select
              value={hazardCategory}
              onChange={(e) => setHazardCategory(e.target.value)}
              className="w-full bg-slate-50 border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs text-slate-900 focus:outline-none focus:border-blue-500"
            >
              {CATEGORIES.map((cat) => (
                <option key={cat} value={cat}>{cat}</option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-bold text-slate-700 uppercase tracking-wider mb-1.5">
                Severity (1 - 5)
              </label>
              <input
                type="number"
                min="1"
                max="5"
                value={hazardSeverity}
                onChange={(e) => setHazardSeverity(e.target.value)}
                className="w-full bg-slate-50 border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs text-slate-900 focus:outline-none focus:border-blue-500"
              />
            </div>
            <div>
              <label className="block text-xs font-bold text-slate-700 uppercase tracking-wider mb-1.5">
                Likelihood (1 - 5)
              </label>
              <input
                type="number"
                min="1"
                max="5"
                value={hazardLikelihood}
                onChange={(e) => setHazardLikelihood(e.target.value)}
                className="w-full bg-slate-50 border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs text-slate-900 focus:outline-none focus:border-blue-500"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-bold text-slate-700 uppercase tracking-wider mb-1.5">
              Description &amp; Observed Location
            </label>
            <textarea
              rows="3"
              value={hazardDescription}
              onChange={(e) => setHazardDescription(e.target.value)}
              placeholder="Provide context regarding the physical site condition..."
              className="w-full bg-slate-50 border border-slate-200 rounded-xl p-3 text-xs text-slate-900 placeholder-slate-400 focus:outline-none focus:border-blue-500"
            ></textarea>
          </div>

          <div className="flex justify-end gap-3 pt-4 border-t border-slate-100">
            <button
              type="button"
              onClick={() => setIsHazardModalOpen(false)}
              className="px-4 py-2 rounded-xl border border-slate-200 text-xs font-bold text-slate-600 hover:bg-slate-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={savingHazard}
              className="px-5 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-xs font-bold shadow-md shadow-blue-600/20 disabled:opacity-50"
            >
              {savingHazard ? 'Saving...' : 'Create Hazard'}
            </button>
          </div>
        </form>
      </Modal>

      {/* MODAL 2: LOG SITE OBSERVATION */}
      <Modal
        isOpen={isObsModalOpen}
        onClose={() => setIsObsModalOpen(false)}
        title="Log Site Observation (Triggers Rule Engine)"
      >
        <form onSubmit={handleCreateObservation} className="space-y-4">
          {obsMessage && (
            <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-800 font-bold flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4" />
              <span>{obsMessage}</span>
            </div>
          )}

          <div>
            <label className="block text-xs font-bold text-slate-700 uppercase tracking-wider mb-1.5">
              Project *
            </label>
            <select
              value={obsProjectId}
              onChange={(e) => setObsProjectId(e.target.value)}
              className="w-full bg-slate-50 border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs text-slate-900 focus:outline-none focus:border-blue-500"
            >
              {projects.map((p) => (
                <option key={p.id} value={p.id}>{p.name}</option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-bold text-slate-700 uppercase tracking-wider mb-1.5">
                Weather Condition
              </label>
              <select
                value={obsWeather}
                onChange={(e) => setObsWeather(e.target.value)}
                className="w-full bg-slate-50 border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs text-slate-900 focus:outline-none focus:border-blue-500"
              >
                <option value="Clear">Clear</option>
                <option value="Rain">Rain (triggers excavation risk)</option>
                <option value="Wind">Wind</option>
                <option value="Heat">Heat</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-bold text-slate-700 uppercase tracking-wider mb-1.5">
                Wind Speed (km/h)
              </label>
              <input
                type="number"
                step="0.1"
                value={obsWindSpeed}
                onChange={(e) => setObsWindSpeed(e.target.value)}
                className="w-full bg-slate-50 border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs text-slate-900 focus:outline-none focus:border-blue-500"
              />
              <span className="text-[10px] text-slate-400">≥40 triggers High Wind hazard</span>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-bold text-slate-700 uppercase tracking-wider mb-1.5">
                Temperature (°C)
              </label>
              <input
                type="number"
                step="0.5"
                value={obsTemperature}
                onChange={(e) => setObsTemperature(e.target.value)}
                className="w-full bg-slate-50 border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs text-slate-900 focus:outline-none focus:border-blue-500"
              />
              <span className="text-[10px] text-slate-400">≥38 triggers Heat Stress</span>
            </div>
            <div>
              <label className="block text-xs font-bold text-slate-700 uppercase tracking-wider mb-1.5">
                Workers on Site
              </label>
              <input
                type="number"
                value={obsWorkers}
                onChange={(e) => setObsWorkers(e.target.value)}
                className="w-full bg-slate-50 border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs text-slate-900 focus:outline-none focus:border-blue-500"
              />
              <span className="text-[10px] text-slate-400">&gt;80 triggers Congestion</span>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-bold text-slate-700 uppercase tracking-wider mb-1.5">
                Equipment Overdue Count
              </label>
              <input
                type="number"
                min="0"
                value={obsEquipOverdue}
                onChange={(e) => setObsEquipOverdue(e.target.value)}
                className="w-full bg-slate-50 border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs text-slate-900 focus:outline-none focus:border-blue-500"
              />
              <span className="text-[10px] text-slate-400">&gt;0 triggers Equipment inspection</span>
            </div>
            <div>
              <label className="block text-xs font-bold text-slate-700 uppercase tracking-wider mb-1.5">
                Scaffold Inspection
              </label>
              <select
                value={obsScaffoldStatus}
                onChange={(e) => setObsScaffoldStatus(e.target.value)}
                className="w-full bg-slate-50 border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs text-slate-900 focus:outline-none focus:border-blue-500"
              >
                <option value="ok">ok (certified)</option>
                <option value="overdue">overdue (sev 4)</option>
                <option value="failed">failed (sev 5)</option>
              </select>
            </div>
          </div>

          <div>
            <label className="block text-xs font-bold text-slate-700 uppercase tracking-wider mb-1.5">
              Daily Shift Notes
            </label>
            <input
              type="text"
              value={obsNotes}
              onChange={(e) => setObsNotes(e.target.value)}
              placeholder="e.g. Concrete pour on core slab scheduled for 14:00"
              className="w-full bg-slate-50 border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs text-slate-900 placeholder-slate-400 focus:outline-none focus:border-blue-500"
            />
          </div>

          <div className="flex justify-end gap-3 pt-4 border-t border-slate-100">
            <button
              type="button"
              onClick={() => setIsObsModalOpen(false)}
              className="px-4 py-2 rounded-xl border border-slate-200 text-xs font-bold text-slate-600 hover:bg-slate-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={savingObs}
              className="px-5 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-xs font-bold shadow-md shadow-blue-600/20 disabled:opacity-50"
            >
              {savingObs ? 'Processing Rules...' : 'Submit Observation'}
            </button>
          </div>
        </form>
      </Modal>

      {/* MODAL 3: IMAGE UPLOAD & VISION DETECTION */}
      <Modal
        isOpen={isImageModalOpen}
        onClose={() => setIsImageModalOpen(false)}
        title="Upload Site Image & Computer Vision Analysis"
        maxWidth="max-w-3xl"
      >
        <div className="space-y-6">
          {imageError && (
            <div className="p-3 rounded-xl bg-red-50 border border-red-200 text-xs text-red-700">
              {imageError}
            </div>
          )}

          {!uploadResult ? (
            <form onSubmit={handleImageUpload} className="space-y-4">
              <div>
                <label className="block text-xs font-bold text-slate-700 uppercase tracking-wider mb-1.5">
                  Select Project *
                </label>
                <select
                  value={imageProjectId}
                  onChange={(e) => setImageProjectId(e.target.value)}
                  className="w-full bg-slate-50 border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs text-slate-900 focus:outline-none focus:border-blue-500"
                >
                  {projects.map((p) => (
                    <option key={p.id} value={p.id}>{p.name}</option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-bold text-slate-700 uppercase tracking-wider mb-1.5">
                  Site Image (JPG / PNG, max 10MB) *
                </label>
                <div className="p-6 border-2 border-dashed border-slate-300 rounded-2xl bg-slate-50 text-center hover:border-blue-400 transition-colors">
                  <Upload className="w-8 h-8 text-slate-400 mx-auto mb-2" />
                  <input
                    type="file"
                    accept=".jpg,.jpeg,.png"
                    onChange={(e) => setSelectedFile(e.target.files[0])}
                    className="text-xs text-slate-600 file:mr-4 file:py-2 file:px-4 file:rounded-xl file:border-0 file:text-xs file:font-bold file:bg-blue-600 file:text-white hover:file:bg-blue-500 cursor-pointer"
                  />
                  <p className="text-[11px] text-slate-400 mt-2">
                    Scanned with Construction-PPE model (or stock YOLOv8n fallback)
                  </p>
                </div>
              </div>

              <div className="flex justify-end gap-3 pt-4 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setIsImageModalOpen(false)}
                  className="px-4 py-2 rounded-xl border border-slate-200 text-xs font-bold text-slate-600 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={uploadingImage || !selectedFile}
                  className="px-5 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-xs font-bold shadow-md shadow-blue-600/20 disabled:opacity-50 flex items-center gap-2"
                >
                  {uploadingImage ? (
                    <>
                      <span className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin"></span>
                      <span>Analyzing Scene...</span>
                    </>
                  ) : (
                    <>
                      <Camera className="w-4 h-4" />
                      <span>Run Vision Detection</span>
                    </>
                  )}
                </button>
              </div>
            </form>
          ) : (
            /* Analysis Output Visualization */
            <div className="space-y-6">
              <div className="p-3 rounded-xl bg-blue-50 border border-blue-200 text-xs text-blue-800 font-semibold flex items-center justify-between">
                <span>Vision Pipeline Result: {uploadResult.note}</span>
                <span className="text-[11px] text-slate-500">
                  {uploadResult.image?.detections?.length || 0} objects detected
                </span>
              </div>

              {/* Annotated Image */}
              {uploadResult.image?.annotated_file_path && (
                <div className="rounded-xl overflow-hidden border border-slate-200 bg-black flex justify-center max-h-96">
                  <img
                    src={`${API_BASE}${uploadResult.image.annotated_file_path}`}
                    alt="Annotated detection"
                    className="object-contain w-full h-full"
                  />
                </div>
              )}

              {/* Hazards Created */}
              <div className="space-y-2">
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-700">
                  Hazards Created ({uploadResult.hazards_created?.length || 0})
                </h4>
                {uploadResult.hazards_created?.length === 0 ? (
                  <p className="text-xs text-slate-500 italic">No new hazards flagged (or already registered as open).</p>
                ) : (
                  uploadResult.hazards_created.map((h) => (
                    <div key={h.id} className="p-3 rounded-xl bg-amber-50 border border-amber-200 text-xs flex justify-between items-center">
                      <div>
                        <span className="font-bold text-amber-900">{h.title}</span>
                        <span className="text-[11px] text-amber-700 block">{h.category} • Score: {h.hazard_score}</span>
                      </div>
                      <span className="px-2 py-0.5 rounded bg-amber-200 text-amber-900 text-[10px] font-bold">vision</span>
                    </div>
                  ))
                )}
              </div>

              {/* Incidents Created */}
              <div className="space-y-2">
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-700">
                  Incidents Logged ({uploadResult.incidents_created?.length || 0})
                </h4>
                {uploadResult.incidents_created?.length === 0 ? (
                  <p className="text-xs text-slate-500 italic">No critical incident violations flagged.</p>
                ) : (
                  uploadResult.incidents_created.map((inc) => (
                    <div key={inc.id} className="p-3 rounded-xl bg-red-50 border border-red-200 text-xs flex justify-between items-center">
                      <div>
                        <span className="font-bold text-red-900">{inc.title}</span>
                        <span className="text-[11px] text-red-700 block">{inc.incident_type} • {inc.severity} Severity</span>
                      </div>
                      <span className="px-2 py-0.5 rounded bg-red-200 text-red-900 text-[10px] font-bold">Investigation Open</span>
                    </div>
                  ))
                )}
              </div>

              <div className="flex justify-end pt-4 border-t border-slate-100">
                <button
                  onClick={() => setIsImageModalOpen(false)}
                  className="px-5 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-xs font-bold"
                >
                  Done
                </button>
              </div>
            </div>
          )}
        </div>
      </Modal>
    </div>
  );
};

export default SiteRisksPage;
