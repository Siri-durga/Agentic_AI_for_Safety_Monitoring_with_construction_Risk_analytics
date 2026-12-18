import React, { useState, useEffect, useRef } from 'react';
import { Link } from 'react-router-dom';
import {
  Camera,
  Upload,
  AlertTriangle,
  ShieldAlert,
  CheckCircle2,
  Clock,
  Users,
  Percent,
  Cpu,
  Layers,
  ArrowRight,
  ExternalLink,
  RefreshCw,
  Info,
  CheckSquare,
  Sparkles,
  ChevronRight,
  Eye,
  Bookmark,
  Sliders,
  ShieldCheck,
  UserCheck,
  UserX,
  HelpCircle,
  Zap,
  ImageOff,
  FileDown
} from 'lucide-react';
import { visionApi, projectsApi, reportsApi } from '../api/client';
import { formatLocalDateTime } from '../utils/dateFormat';

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';

const AiVisionPage = () => {
  // Model state
  const [modelInfo, setModelInfo] = useState(null);
  const [loadingModelInfo, setLoadingModelInfo] = useState(true);

  // Projects list
  const [projects, setProjects] = useState([]);

  // Form & Inference options
  const [selectedFile, setSelectedFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState(null);
  const [selectedProjectId, setSelectedProjectId] = useState('');
  const [zone, setZone] = useState('Zone B - Scaffold Level 4');
  const [createHazards, setCreateHazards] = useState(false);
  const [downloadingPdfId, setDownloadingPdfId] = useState(null);
  const [confidence, setConfidence] = useState(0.20);
  const [highAccuracy, setHighAccuracy] = useState(false);
  const [visionMode, setVisionMode] = useState('two_stage');
  const [isDragging, setIsDragging] = useState(false);

  // Analysis state
  const [analyzing, setAnalyzing] = useState(false);
  const [analysisResult, setAnalysisResult] = useState(null);
  const [errorMsg, setErrorMsg] = useState('');

  // Hard Example state
  const [savingHardExample, setSavingHardExample] = useState(false);
  const [hardExampleSaved, setHardExampleSaved] = useState(false);

  // History state
  const [history, setHistory] = useState([]);
  const [loadingHistory, setLoadingHistory] = useState(false);
  const [imageErrors, setImageErrors] = useState({});
  const [sideBySideErrors, setSideBySideErrors] = useState({ orig: false, ann: false });

  const fileInputRef = useRef(null);

  useEffect(() => {
    fetchModelInfo();
    fetchProjects();
    fetchHistory();
  }, []);

  const fetchModelInfo = async () => {
    try {
      setLoadingModelInfo(true);
      const res = await visionApi.getModelInfo();
      setModelInfo(res.data);
      if (res.data?.mode) {
        setVisionMode(res.data.mode);
      }
    } catch (err) {
      console.error('Failed to fetch model info:', err);
    } finally {
      setLoadingModelInfo(false);
    }
  };

  const fetchProjects = async () => {
    try {
      const res = await projectsApi.list();
      setProjects(res.data || []);
    } catch (err) {
      console.error('Failed to fetch projects:', err);
    }
  };

  const fetchHistory = async () => {
    try {
      setLoadingHistory(true);
      const res = await visionApi.getHistory();
      setHistory(res.data || []);
    } catch (err) {
      console.error('Failed to fetch analysis history:', err);
    } finally {
      setLoadingHistory(false);
    }
  };

  const handleFileSelect = (file) => {
    if (!file) return;
    const allowed = ['image/jpeg', 'image/png', 'image/webp'];
    if (!allowed.includes(file.type)) {
      setErrorMsg('Please select a valid image file (JPG, PNG, or WEBP).');
      return;
    }
    if (file.size > 15 * 1024 * 1024) {
      setErrorMsg('Image size exceeds 15 MB limit.');
      return;
    }
    setErrorMsg('');
    setSelectedFile(file);
    const url = URL.createObjectURL(file);
    setPreviewUrl(url);
    setAnalysisResult(null);
    setHardExampleSaved(false);
    setSideBySideErrors({ orig: false, ann: false });
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setIsDragging(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleFileSelect(e.dataTransfer.files[0]);
    }
  };

  const handleDragOver = (e) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = (e) => {
    e.preventDefault();
    setIsDragging(false);
  };

  const handleAnalyze = async () => {
    if (!selectedFile) {
      setErrorMsg('Please upload an image first.');
      return;
    }

    try {
      setAnalyzing(true);
      setErrorMsg('');

      const formData = new FormData();
      formData.append('file', selectedFile);
      if (selectedProjectId) {
        formData.append('project_id', selectedProjectId);
      }
      if (zone && zone.trim()) {
        formData.append('zone', zone.trim());
      }
      formData.append('create_hazards', createHazards ? 'true' : 'false');
      formData.append('conf', confidence.toString());
      formData.append('high_accuracy', highAccuracy ? 'true' : 'false');
      formData.append('mode', visionMode);

      const res = await visionApi.predict(formData);
      setSideBySideErrors({ orig: false, ann: false });
      setAnalysisResult(res.data);
      fetchHistory();
    } catch (err) {
      console.error('Inference error:', err);
      const detail = err.response?.data?.detail || err.message || 'Error occurred during image analysis.';
      setErrorMsg(detail);
    } finally {
      setAnalyzing(false);
    }
  };

  const handleSaveHardExample = async () => {
    if (!analysisResult?.analysis_id) return;
    try {
      setSavingHardExample(true);
      const fd = new FormData();
      fd.append('analysis_id', analysisResult.analysis_id.toString());
      fd.append('note', `Bookmarked by user from AI Vision page in mode=${visionMode}`);
      await visionApi.saveHardExample(fd);
      setHardExampleSaved(true);
      setTimeout(() => setHardExampleSaved(false), 4000);
    } catch (e) {
      console.error('Failed to save hard example:', e);
    } finally {
      setSavingHardExample(false);
    }
  };

  const handleReopenHistory = async (item) => {
    setSideBySideErrors({ orig: false, ann: false });
    try {
      const res = await visionApi.getAnalysis(item.id);
      const data = res.data;
      setAnalysisResult({
        analysis_id: data.id,
        image_uid: data.image_uid,
        analysis_session_id: data.analysis_session_id,
        image_hash: data.image_hash,
        uploaded_at: data.uploaded_at || data.created_at,
        analysis_started_at: data.analysis_started_at || data.created_at,
        analysis_completed_at: data.analysis_completed_at,
        orchestration_status: data.orchestration_status,
        original_url: data.original_path,
        annotated_url: data.annotated_path,
        model: {
          name: data.model_type === 'ppe_custom' ? 'YOLOv8-PPE-TwoStage' : 'YOLOv8n-COCO',
          type: data.model_type,
          classes: [],
          trained_map50: null
        },
        mode: data.summary?.mode || 'two_stage',
        inference_ms: data.inference_ms,
        image_size: { w: 0, h: 0 },
        detections: data.detections || [],
        persons: data.summary?.persons || [],
        summary: data.summary || {},
        safety_events: data.safety_events || [],
        alerts: data.alerts || [],
        general_objects: [],
        hazards_created: [],
        recommendations: [],
        message: null
      });
    } catch (err) {
      console.warn('Could not fetch full analysis detail, using history item:', err);
      setAnalysisResult({
        analysis_id: item.id,
        original_url: item.original_path,
        annotated_url: item.annotated_path,
        model: {
          name: item.model_type === 'ppe_custom' ? 'YOLOv8-PPE-TwoStage' : 'YOLOv8n-COCO',
          type: item.model_type,
          classes: [],
          trained_map50: null
        },
        mode: item.summary?.mode || 'two_stage',
        inference_ms: item.inference_ms,
        image_size: { w: 0, h: 0 },
        detections: item.detections || [],
        persons: item.summary?.persons || [],
        summary: item.summary || {},
        safety_events: item.safety_events || [],
        alerts: item.alerts || [],
        general_objects: [],
        hazards_created: [],
        recommendations: [],
        message: null
      });
    }
    window.scrollTo({ top: 300, behavior: 'smooth' });
  };

  const getFullImgUrl = (relPath) => {
    if (!relPath) return '';
    if (relPath.startsWith('http://') || relPath.startsWith('https://')) return relPath;
    let clean = relPath.replace(/\\/g, '/');
    const uploadsIdx = clean.indexOf('/uploads/');
    if (uploadsIdx !== -1) {
      clean = clean.substring(uploadsIdx);
    } else if (clean.startsWith('uploads/')) {
      clean = '/' + clean;
    } else if (!clean.startsWith('/')) {
      clean = `/uploads/${clean.split('/').pop()}`;
    }
    return `${API_BASE}${clean}`;
  };

  const renderBadge = (status, label) => {
    if (status === 'worn') {
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold bg-emerald-100 text-emerald-800 border border-emerald-200">
          <CheckCircle2 className="w-3 h-3 text-emerald-600" />
          {label}: Worn
        </span>
      );
    }
    if (status === 'missing') {
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold bg-red-100 text-red-800 border border-red-200">
          <AlertTriangle className="w-3 h-3 text-red-600" />
          {label}: Missing
        </span>
      );
    }
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-medium bg-slate-100 text-slate-600 border border-slate-200">
        <HelpCircle className="w-3 h-3 text-slate-400" />
        {label}: Unknown
      </span>
    );
  };

  return (
    <div className="space-y-8 max-w-7xl mx-auto pb-16">
      {/* Page Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-black text-slate-900 tracking-tight flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-blue-600 flex items-center justify-center text-white shadow-md shadow-blue-500/20">
              <Camera className="w-5 h-5" />
            </div>
            AI Vision Intelligence
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            Two-stage worker localization, PPE compliance validation, and automated hazard logging.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Link
            to="/app/site-risks"
            className="inline-flex items-center gap-2 px-3.5 py-2 text-sm font-semibold text-slate-700 bg-white border border-slate-300 rounded-xl hover:bg-slate-50 shadow-sm transition-all"
          >
            <ShieldAlert className="w-4 h-4 text-blue-600" />
            View Site Risks
          </Link>
          <button
            onClick={() => { fetchModelInfo(); fetchHistory(); }}
            className="p-2 text-slate-500 hover:text-slate-800 bg-white border border-slate-300 rounded-xl hover:bg-slate-50 shadow-sm transition-colors"
            title="Refresh status"
          >
            <RefreshCw className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Top Banner: Model Status */}
      {modelInfo && (
        <div
          className={`p-4 rounded-2xl border transition-all shadow-sm ${
            modelInfo.status === 'loaded' && modelInfo.model_type === 'ppe_custom'
              ? 'bg-emerald-50/80 border-emerald-200 text-emerald-950'
              : 'bg-amber-50/80 border-amber-200 text-amber-950'
          }`}
        >
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
            <div className="flex items-start md:items-center gap-3">
              <div
                className={`w-8 h-8 rounded-xl flex items-center justify-center shrink-0 ${
                  modelInfo.status === 'loaded' && modelInfo.model_type === 'ppe_custom'
                    ? 'bg-emerald-600 text-white shadow-md shadow-emerald-600/20'
                    : 'bg-amber-500 text-white shadow-md shadow-amber-500/20'
                }`}
              >
                <Cpu className="w-4 h-4" />
              </div>
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-bold text-sm">
                    {modelInfo.status === 'loaded' && modelInfo.model_type === 'ppe_custom'
                      ? 'Two-Stage PPE Vision Engine Active'
                      : 'Using Stock COCO Fallback Model'}
                  </span>
                  <span className="text-xs px-2 py-0.5 rounded-full font-bold bg-white/80 border border-current shadow-xs">
                    {visionMode === 'two_stage' ? 'Two-Stage Enabled' : 'Single-Stage Mode'}
                  </span>
                </div>
                <p className="text-xs opacity-80 mt-0.5">
                  {modelInfo.message || 'Fine-tuned construction safety model with Stage 1 person crops.'}
                </p>
              </div>
            </div>

            <div className="flex items-center gap-4 text-xs font-mono font-semibold self-end md:self-auto">
              {modelInfo.trained_map50 !== null && modelInfo.trained_map50 !== undefined && (
                <div className="bg-white/90 px-3 py-1.5 rounded-xl border border-emerald-300 shadow-xs">
                  <span className="text-slate-500">mAP50: </span>
                  <span className="text-emerald-700 font-black">
                    {(modelInfo.trained_map50 * 100).toFixed(1)}%
                  </span>
                </div>
              )}
              <div className="bg-white/90 px-3 py-1.5 rounded-xl border border-slate-200 shadow-xs text-slate-700">
                <span>Classes: </span>
                <span className="font-black">{modelInfo.classes?.length || 0}</span>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Upload & Analysis Controls Card */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 space-y-6">
        <div>
          <h2 className="text-base font-bold text-slate-900">Upload Site Photo</h2>
          <p className="text-xs text-slate-500">
            Upload a high-resolution construction photo. Two-stage inference will crop detected workers and run high-resolution PPE compliance checks.
          </p>
        </div>

        {/* Drag and Drop Zone */}
        <div
          onDrop={handleDrop}
          onDragOver={handleDragOver}
          onDragLeave={handleDragLeave}
          onClick={() => fileInputRef.current?.click()}
          className={`border-2 border-dashed rounded-2xl p-8 text-center cursor-pointer transition-all flex flex-col items-center justify-center gap-3 ${
            isDragging
              ? 'border-blue-500 bg-blue-50/50 scale-[1.005]'
              : selectedFile
              ? 'border-emerald-400 bg-emerald-50/30'
              : 'border-slate-300 hover:border-blue-400 hover:bg-slate-50/60'
          }`}
        >
          <input
            type="file"
            ref={fileInputRef}
            onChange={(e) => handleFileSelect(e.target.files?.[0])}
            accept="image/jpeg,image/png,image/webp"
            className="hidden"
          />

          {previewUrl ? (
            <div className="relative group max-h-64 overflow-hidden rounded-xl shadow-md border border-slate-200">
              <img
                src={previewUrl}
                alt="Selected site preview"
                className="max-h-64 object-contain"
              />
              <div className="absolute inset-0 bg-slate-950/40 opacity-0 group-hover:opacity-100 transition-opacity flex items-center justify-center text-white font-bold text-xs gap-2">
                <Upload className="w-4 h-4" /> Click to replace photo
              </div>
            </div>
          ) : (
            <>
              <div className="w-12 h-12 rounded-2xl bg-blue-50 text-blue-600 flex items-center justify-center shadow-xs">
                <Upload className="w-6 h-6" />
              </div>
              <div>
                <p className="text-sm font-bold text-slate-800">
                  Click to browse or drag and drop a site photo
                </p>
                <p className="text-xs text-slate-400 mt-1">
                  Supports JPG, PNG, WEBP up to 15 MB
                </p>
              </div>
            </>
          )}

          {selectedFile && (
            <div className="text-xs font-semibold text-emerald-700 bg-emerald-100/80 px-3 py-1 rounded-full flex items-center gap-1.5">
              <CheckCircle2 className="w-3.5 h-3.5" />
              {selectedFile.name} ({(selectedFile.size / (1024 * 1024)).toFixed(2)} MB)
            </div>
          )}
        </div>

        {/* Inference Settings: Slider, Mode, and Checkboxes */}
        <div className="bg-slate-50 border border-slate-200 rounded-xl p-4 space-y-4">
          <div className="flex items-center gap-2 text-xs font-bold text-slate-700 uppercase tracking-wider">
            <Sliders className="w-3.5 h-3.5 text-blue-600" />
            Detection Tuning & Pipeline Settings
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            {/* Confidence Slider */}
            <div className="space-y-1.5">
              <div className="flex items-center justify-between text-xs">
                <label className="font-semibold text-slate-700">Confidence Threshold</label>
                <span className="font-mono font-bold text-blue-600 bg-white px-2 py-0.5 rounded border border-slate-200">
                  {confidence.toFixed(2)}
                </span>
              </div>
              <input
                type="range"
                min="0.05"
                max="0.80"
                step="0.05"
                value={confidence}
                onChange={(e) => setConfidence(parseFloat(e.target.value))}
                className="w-full accent-blue-600 cursor-pointer"
              />
              <p className="text-[11px] text-slate-500">
                Lower threshold (0.10–0.20) increases gear recall on far-away workers.
              </p>
            </div>

            {/* Inference Mode Toggle */}
            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-slate-700 block">Inference Pipeline</label>
              <select
                value={visionMode}
                onChange={(e) => setVisionMode(e.target.value)}
                className="w-full px-3 py-2 text-xs font-semibold rounded-lg border border-slate-300 bg-white text-slate-800 focus:ring-2 focus:ring-blue-500 focus:outline-none"
              >
                <option value="two_stage">Two-Stage (Crop & Zoom on Workers)</option>
                <option value="single">Single-Stage (Full Image Scan)</option>
              </select>
              <p className="text-[11px] text-slate-500">
                Two-stage crops workers & upscales gear before PPE detection.
              </p>
            </div>

            {/* High Accuracy Mode */}
            <div className="flex flex-col justify-center space-y-2">
              <label className="flex items-center gap-2 cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={highAccuracy}
                  onChange={(e) => setHighAccuracy(e.target.checked)}
                  className="w-4 h-4 text-blue-600 rounded border-slate-300 focus:ring-blue-500"
                />
                <span className="text-xs font-bold text-slate-700 flex items-center gap-1.5">
                  <Zap className="w-3.5 h-3.5 text-amber-500" />
                  High-Accuracy Mode (960px + TTA)
                </span>
              </label>
              <p className="text-[11px] text-slate-500 pl-6">
                Uses 960px resolution with test-time augmentation.
              </p>
            </div>
          </div>
        </div>

        {/* Action Controls: Project Association, Zone & Analyze Button */}
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4 pt-2">
          {/* Project Dropdown */}
          <div className="space-y-1.5">
            <label className="text-xs font-bold text-slate-700 uppercase tracking-wider block">
              Associate with Project
            </label>
            <select
              value={selectedProjectId}
              onChange={(e) => setSelectedProjectId(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 bg-slate-50 text-slate-800 text-sm font-medium focus:ring-2 focus:ring-blue-500 focus:bg-white focus:outline-none transition-all"
            >
              <option value="">None (Preview mode only)</option>
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({p.location})
                </option>
              ))}
            </select>
          </div>

          {/* Zone Selector */}
          <div className="space-y-1.5">
            <label className="text-xs font-bold text-slate-700 uppercase tracking-wider block">
              Site Zone
            </label>
            <input
              type="text"
              value={zone}
              onChange={(e) => setZone(e.target.value)}
              list="buildsure-zone-options"
              placeholder="e.g. Zone B - Scaffold Level 4"
              className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 bg-slate-50 text-slate-800 text-sm font-medium focus:ring-2 focus:ring-blue-500 focus:bg-white focus:outline-none transition-all"
            />
            <datalist id="buildsure-zone-options">
              <option value="Zone B - Scaffold Level 4" />
              <option value="Zone C - Trench Excavation" />
              <option value="Zone A - Heavy Traffic Lane" />
              <option value="Zone D - Material Staging Yard" />
              <option value="Zone E - Rooftop Operations" />
            </datalist>
          </div>

          {/* Create Hazards Checkbox */}
          <div className="flex items-center md:pt-6">
            <label className="relative flex items-center gap-2.5 cursor-pointer select-none">
              <input
                type="checkbox"
                checked={createHazards}
                disabled={!selectedProjectId}
                onChange={(e) => setCreateHazards(e.target.checked)}
                className="w-4 h-4 text-blue-600 rounded border-slate-300 focus:ring-blue-500 disabled:opacity-50"
              />
              <span className={`text-xs font-semibold ${selectedProjectId ? 'text-slate-700' : 'text-slate-400'}`}>
                Automatically create hazards from violations
              </span>
            </label>
          </div>

          {/* Analyze Button */}
          <div className="flex items-end justify-end">
            <button
              onClick={handleAnalyze}
              disabled={!selectedFile || analyzing}
              className={`w-full md:w-auto px-6 py-2.5 rounded-xl font-bold text-sm text-white flex items-center justify-center gap-2 shadow-md transition-all ${
                !selectedFile || analyzing
                  ? 'bg-slate-300 cursor-not-allowed shadow-none'
                  : 'bg-blue-600 hover:bg-blue-700 shadow-blue-500/20 active:scale-[0.98]'
              }`}
            >
              {analyzing ? (
                <>
                  <RefreshCw className="w-4 h-4 animate-spin" />
                  Running Two-Stage Inference...
                </>
              ) : (
                <>
                  <Sparkles className="w-4 h-4" />
                  Analyze Site Image
                </>
              )}
            </button>
          </div>
        </div>

        {errorMsg && (
          <div className="p-3.5 rounded-xl bg-red-50 border border-red-200 text-red-700 text-xs flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0 text-red-500" />
            <span>{errorMsg}</span>
          </div>
        )}
      </div>

      {/* Analysis Results View */}
      {analysisResult && (
        <div className="space-y-6 animate-fadeIn">
          {/* Top Info Banner & Bookmark as Hard Example */}
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-white p-4 rounded-2xl border border-slate-200 shadow-sm">
            <div className="flex items-center gap-3">
              <div className="w-8 h-8 rounded-lg bg-blue-100 text-blue-700 flex items-center justify-center font-bold text-xs shrink-0">
                {analysisResult.mode === 'two_stage' ? '2S' : '1S'}
              </div>
              <div>
                <span className="font-bold text-sm text-slate-800">
                  {analysisResult.mode === 'two_stage' ? 'Two-Stage Worker & Crop Inference' : 'Single-Stage Full Image Inference'}
                </span>
                <span className="text-xs text-slate-500 block">
                  Model: {analysisResult.model?.name} | {analysisResult.image_size?.w}x{analysisResult.image_size?.h}px
                </span>
              </div>
            </div>

            <div className="flex items-center gap-3">
              {hardExampleSaved ? (
                <span className="text-xs font-bold text-emerald-700 bg-emerald-50 px-3 py-1.5 rounded-xl border border-emerald-200 flex items-center gap-1.5">
                  <CheckCircle2 className="w-4 h-4" /> Bookmarked to ml/hard_examples/
                </span>
              ) : (
                <button
                  onClick={handleSaveHardExample}
                  disabled={savingHardExample || !analysisResult.analysis_id}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-slate-300 hover:bg-slate-50 text-xs font-semibold text-slate-700 shadow-xs transition-colors"
                  title="Bookmark this challenging image to ml/hard_examples/ for retraining"
                >
                  <Bookmark className="w-3.5 h-3.5 text-blue-600" />
                  {savingHardExample ? 'Saving...' : 'Save as Hard Example'}
                </button>
              )}
            </div>
          </div>

          {analysisResult.message && (
            <div className="p-4 rounded-xl bg-amber-50 border border-amber-200 text-amber-900 text-sm flex items-center gap-2.5">
              <Info className="w-5 h-5 text-amber-600 shrink-0" />
              <span>{analysisResult.message}</span>
            </div>
          )}

          {/* Stat Cards Row */}
          <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
            <div className="p-4 rounded-2xl bg-white border border-slate-200 shadow-sm">
              <div className="flex items-center gap-2 text-slate-500 text-xs font-bold uppercase mb-1">
                <Users className="w-4 h-4 text-blue-600" />
                Workers
              </div>
              <div className="text-2xl font-black text-slate-900">
                {analysisResult.summary?.workers_detected ?? 0}
              </div>
              <p className="text-[10px] text-slate-400 mt-0.5">
                {analysisResult.persons?.length || 0} localized worker boxes
              </p>
            </div>

            <div className="p-4 rounded-2xl bg-white border border-slate-200 shadow-sm">
              <div className="flex items-center gap-2 text-slate-500 text-xs font-bold uppercase mb-1">
                <Percent className="w-4 h-4 text-emerald-600" />
                Compliance
              </div>
              <div className="text-2xl font-black text-slate-900">
                {analysisResult.summary?.ppe_compliance_pct !== null &&
                analysisResult.summary?.ppe_compliance_pct !== undefined
                  ? `${analysisResult.summary.ppe_compliance_pct}%`
                  : 'N/A'}
              </div>
              <p className="text-[10px] text-slate-400 mt-0.5">
                {analysisResult.summary?.ppe_worn_count || 0} worn / {analysisResult.summary?.ppe_missing_count || 0} missing
              </p>
            </div>

            <div className="p-4 rounded-2xl bg-white border border-slate-200 shadow-sm">
              <div className="flex items-center gap-2 text-slate-500 text-xs font-bold uppercase mb-1">
                <ShieldAlert className="w-4 h-4 text-red-600" />
                Violations
              </div>
              <div className="text-2xl font-black text-slate-900">
                {analysisResult.summary?.violations?.length || 0}
              </div>
              <p className="text-[10px] text-slate-400 mt-0.5">
                {analysisResult.summary?.ppe_missing_count || 0} missing items
              </p>
            </div>

            <div className="p-4 rounded-2xl bg-white border border-slate-200 shadow-sm">
              <div className="flex items-center gap-2 text-slate-500 text-xs font-bold uppercase mb-1">
                <AlertTriangle
                  className={`w-4 h-4 ${
                    analysisResult.summary?.image_risk_level === 'High'
                      ? 'text-red-600'
                      : analysisResult.summary?.image_risk_level === 'Moderate'
                      ? 'text-amber-500'
                      : 'text-emerald-500'
                  }`}
                />
                Risk Level
              </div>
              <div>
                <span
                  className={`inline-block px-2.5 py-0.5 rounded-full text-xs font-black ${
                    analysisResult.summary?.image_risk_level === 'High'
                      ? 'bg-red-100 text-red-700'
                      : analysisResult.summary?.image_risk_level === 'Moderate'
                      ? 'bg-amber-100 text-amber-700'
                      : 'bg-emerald-100 text-emerald-700'
                  }`}
                >
                  {analysisResult.summary?.image_risk_level || 'Low'}
                </span>
              </div>
            </div>

            <div className="p-4 rounded-2xl bg-white border border-slate-200 shadow-sm">
              <div className="flex items-center gap-2 text-slate-500 text-xs font-bold uppercase mb-1">
                <Clock className="w-4 h-4 text-purple-600" />
                Inference
              </div>
              <div className="text-2xl font-black text-slate-900">
                {analysisResult.inference_ms} ms
              </div>
              <p className="text-[10px] text-slate-400 mt-0.5 truncate">
                {analysisResult.mode === 'two_stage' ? 'Two-Stage Pipeline' : 'Single-Stage Scan'}
              </p>
            </div>
          </div>

          {/* Per-Person Worker Breakdown Section */}
          {analysisResult.persons && analysisResult.persons.length > 0 && (
            <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 space-y-4">
              <div className="flex items-center justify-between border-b border-slate-100 pb-3">
                <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                  <ShieldCheck className="w-5 h-5 text-blue-600" />
                  Per-Person Safety Compliance Breakdown ({analysisResult.persons.length} Worker{analysisResult.persons.length > 1 ? 's' : ''})
                </h3>
                <span className="text-xs text-slate-500">
                  Evaluated using localized head & torso spatial boundaries
                </span>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                {analysisResult.persons.map((p) => (
                  <div
                    key={p.id}
                    className={`p-4 rounded-xl border transition-all ${
                      p.compliant
                        ? 'bg-emerald-50/50 border-emerald-200'
                        : 'bg-red-50/50 border-red-200'
                    }`}
                  >
                    <div className="flex items-center justify-between mb-3">
                      <div className="flex items-center gap-2">
                        <div
                          className={`w-7 h-7 rounded-lg flex items-center justify-center font-black text-xs ${
                            p.compliant
                              ? 'bg-emerald-600 text-white'
                              : 'bg-red-600 text-white'
                          }`}
                        >
                          #{p.id}
                        </div>
                        <span className="font-bold text-sm text-slate-800">
                          Worker #{p.id}
                        </span>
                      </div>
                      <span
                        className={`px-2 py-0.5 rounded-full text-[10px] font-black uppercase tracking-wider ${
                          p.compliant
                            ? 'bg-emerald-100 text-emerald-800 border border-emerald-300'
                            : 'bg-red-100 text-red-800 border border-red-300'
                        }`}
                      >
                        {p.compliant ? 'Compliant' : 'Non-Compliant'}
                      </span>
                    </div>

                    <div className="flex flex-wrap gap-1.5 pt-1">
                      {renderBadge(p.helmet, 'Helmet')}
                      {renderBadge(p.vest, 'Vest')}
                      {renderBadge(p.gloves, 'Gloves')}
                    </div>

                    {p.violations && p.violations.length > 0 && (
                      <div className="mt-3 pt-2 border-t border-red-200/60 text-xs text-red-700 font-semibold flex items-center gap-1.5">
                        <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
                        <span>Violations: {p.violations.join(', ')}</span>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Side-by-Side Images */}
          <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-slate-100 pb-3">
              <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                <Eye className="w-4 h-4 text-blue-600" />
                Visual Inspection Analysis (Side-by-Side)
              </h3>
              {/* Legend */}
              <div className="flex flex-wrap items-center gap-4 text-xs font-semibold">
                <span className="flex items-center gap-1.5">
                  <span className="w-3 h-3 rounded bg-emerald-500 inline-block"></span>
                  Compliant Worker / PPE Worn
                </span>
                <span className="flex items-center gap-1.5">
                  <span className="w-3 h-3 rounded bg-red-500 inline-block"></span>
                  Worker Violation / Missing PPE
                </span>
                <span className="flex items-center gap-1.5">
                  <span className="w-3 h-3 rounded bg-amber-500 inline-block"></span>
                  Heavy Machinery / Cones
                </span>
              </div>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {/* Original Image */}
              <div className="space-y-2">
                <span className="text-xs font-bold text-slate-500 uppercase tracking-wider block">
                  Original Site Photo
                </span>
                <div className="bg-slate-950 rounded-xl overflow-hidden border border-slate-800 flex items-center justify-center min-h-[360px]">
                  {sideBySideErrors.orig || !analysisResult.original_url ? (
                    <div className="flex flex-col items-center justify-center text-slate-400 gap-2 p-6 text-center select-none">
                      <ImageOff className="w-8 h-8 text-slate-500" />
                      <span className="text-xs font-medium text-slate-400">Image unavailable</span>
                    </div>
                  ) : (
                    <img
                      src={getFullImgUrl(analysisResult.original_url)}
                      alt="Original Upload"
                      onError={() => setSideBySideErrors((prev) => ({ ...prev, orig: true }))}
                      className="max-h-[460px] object-contain w-full"
                    />
                  )}
                </div>
              </div>

              {/* Annotated Image */}
              <div className="space-y-2">
                <span className="text-xs font-bold text-slate-500 uppercase tracking-wider block">
                  AI Model Detections (Numbered Worker Badges & Gear)
                </span>
                <div className="bg-slate-950 rounded-xl overflow-hidden border border-slate-800 flex items-center justify-center min-h-[360px]">
                  {sideBySideErrors.ann || !analysisResult.annotated_url ? (
                    <div className="flex flex-col items-center justify-center text-slate-400 gap-2 p-6 text-center select-none">
                      <ImageOff className="w-8 h-8 text-slate-500" />
                      <span className="text-xs font-medium text-slate-400">
                        {analysisResult.annotated_url ? 'Image unavailable' : 'No annotations generated'}
                      </span>
                    </div>
                  ) : (
                    <img
                      src={getFullImgUrl(analysisResult.annotated_url)}
                      alt="Annotated Detections"
                      onError={() => setSideBySideErrors((prev) => ({ ...prev, ann: true }))}
                      className="max-h-[460px] object-contain w-full"
                    />
                  )}
                </div>
              </div>
            </div>
          </div>

          {/* Detections List & Recommendations Row */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Detections Table */}
            <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 space-y-4">
              <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                <Layers className="w-4 h-4 text-blue-600" />
                Detected Items ({analysisResult.detections?.length || 0})
              </h3>

              {analysisResult.detections?.length > 0 ? (
                <div className="max-h-80 overflow-y-auto divide-y divide-slate-100 pr-1">
                  {analysisResult.detections.map((det, i) => (
                    <div key={i} className="py-2.5 flex items-center justify-between text-xs">
                      <div className="flex items-center gap-2.5">
                        <span
                          className={`w-2 h-2 rounded-full ${
                            det.kind === 'ppe_worn'
                              ? 'bg-emerald-500'
                              : det.kind === 'ppe_missing'
                              ? 'bg-red-500'
                              : det.kind === 'person'
                              ? 'bg-blue-500'
                              : 'bg-amber-500'
                          }`}
                        />
                        <span className="font-bold text-slate-800">{det.class_name}</span>
                        <span
                          className={`px-1.5 py-0.5 rounded text-[10px] font-semibold ${
                            det.kind === 'ppe_worn'
                              ? 'bg-emerald-100 text-emerald-700'
                              : det.kind === 'ppe_missing'
                              ? 'bg-red-100 text-red-700'
                              : 'bg-slate-100 text-slate-600'
                          }`}
                        >
                          {det.kind}
                        </span>
                      </div>

                      <div className="flex items-center gap-2 w-32 justify-end">
                        <div className="w-16 bg-slate-100 rounded-full h-1.5 overflow-hidden">
                          <div
                            className="bg-blue-600 h-1.5 rounded-full"
                            style={{ width: `${Math.round(det.confidence * 100)}%` }}
                          />
                        </div>
                        <span className="font-mono font-bold text-slate-600">
                          {(det.confidence * 100).toFixed(0)}%
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="py-12 text-center text-slate-400 text-xs">
                  No objects detected by this model pass.
                </div>
              )}
            </div>

            {/* Recommendations & Action Plan */}
            <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 space-y-4">
              <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                <CheckSquare className="w-4 h-4 text-blue-600" />
                Actionable Safety Recommendations
              </h3>

              {analysisResult.recommendations?.length > 0 ? (
                <ul className="space-y-3">
                  {analysisResult.recommendations.map((rec, i) => (
                    <li
                      key={i}
                      className="p-3 rounded-xl bg-slate-50 border border-slate-100 text-xs text-slate-700 flex items-start gap-2.5"
                    >
                      <ArrowRight className="w-4 h-4 text-blue-600 shrink-0 mt-0.5" />
                      <span>{rec}</span>
                    </li>
                  ))}
                </ul>
              ) : (
                <div className="p-4 rounded-xl bg-emerald-50 border border-emerald-100 text-emerald-800 text-xs flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                  <span>No critical safety violations flagged. Site demonstrates high PPE adherence.</span>
                </div>
              )}
            </div>
          </div>

          {/* Secondary COCO General Objects section */}
          {analysisResult.general_objects?.length > 0 && (
            <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 space-y-3">
              <h3 className="text-sm font-bold text-slate-800 flex items-center gap-2">
                <Info className="w-4 h-4 text-amber-500" />
                Secondary COCO Scan Detections
              </h3>
              <p className="text-xs text-slate-500">
                The PPE model found no worker safety items, so the stock model identified general objects:
              </p>
              <div className="flex flex-wrap gap-2 pt-1">
                {analysisResult.general_objects.map((obj, i) => (
                  <span
                    key={i}
                    className="px-2.5 py-1 rounded-lg bg-slate-100 border border-slate-200 text-xs font-semibold text-slate-700"
                  >
                    {obj.class_name} ({(obj.confidence * 100).toFixed(0)}%)
                  </span>
                ))}
              </div>
            </div>
          )}

          {/* Hazards Created Banner / Details */}
          {analysisResult.hazards_created?.length > 0 && (
            <div className="bg-gradient-to-r from-blue-900 to-indigo-900 rounded-2xl p-6 text-white space-y-4 shadow-lg">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-blue-800/80 pb-3">
                <div>
                  <h3 className="text-base font-extrabold flex items-center gap-2">
                    <ShieldAlert className="w-5 h-5 text-amber-400" />
                    Hazards Automatically Logged to Project
                  </h3>
                  <p className="text-xs text-blue-200 mt-0.5">
                    Created {analysisResult.hazards_created.length} hazard record(s) with source="vision"
                  </p>
                </div>
                {analysisResult.risk_score_before !== null &&
                  analysisResult.risk_score_after !== null && (
                    <div className="flex items-center gap-2 bg-blue-950/60 px-3 py-1.5 rounded-xl border border-blue-700/60 text-xs">
                      <span className="text-blue-300">Project Risk Score:</span>
                      <span className="font-black text-slate-200">{analysisResult.risk_score_before}</span>
                      <ArrowRight className="w-3.5 h-3.5 text-blue-400" />
                      <span className="font-black text-amber-400">{analysisResult.risk_score_after}</span>
                    </div>
                  )}
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {analysisResult.hazards_created.map((h) => (
                  <div
                    key={h.id}
                    className="p-3.5 rounded-xl bg-blue-950/40 border border-blue-700/50 flex items-start justify-between text-xs"
                  >
                    <div>
                      <span className="font-bold text-white block">{h.title}</span>
                      <span className="text-[11px] text-blue-300">
                        Category: {h.category} | Severity {h.severity} × Likelihood {h.likelihood} (Score: {h.hazard_score})
                      </span>
                    </div>
                    <Link
                      to="/app/site-risks"
                      className="text-xs text-blue-300 hover:text-white flex items-center gap-1 font-semibold underline underline-offset-2 ml-2"
                    >
                      View <ExternalLink className="w-3 h-3" />
                    </Link>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Milestone 2 Safety Decision Engine & Alerts Bridge */}
          <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-slate-100 pb-3">
              <div>
                <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                  <ShieldAlert className="w-5 h-5 text-blue-600" />
                  Milestone 2 Safety Decision Engine &amp; Alert Bridge
                </h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  Structured safety events and deduplicated alerts generated directly from this AI Vision scan
                </p>
              </div>
              <Link
                to="/app/safety-monitoring"
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-blue-50 hover:bg-blue-100 text-blue-700 text-xs font-bold transition-colors border border-blue-200"
              >
                <span>View Full Safety Dashboard</span>
                <ChevronRight className="w-3.5 h-3.5" />
              </Link>
            </div>

            {/* Generated Alerts */}
            {analysisResult.alerts && analysisResult.alerts.length > 0 ? (
              <div className="space-y-3">
                <span className="text-xs font-bold text-slate-700 uppercase tracking-wider block">
                  Generated / Updated Safety Alerts ({analysisResult.alerts.length})
                </span>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {analysisResult.alerts.map((alt) => (
                    <div
                      key={alt.id}
                      className="p-3.5 rounded-xl border border-rose-200 bg-rose-50/40 text-xs flex flex-col justify-between"
                    >
                      <div>
                        <div className="flex items-center justify-between mb-1.5">
                          <span className="font-mono font-bold text-slate-600">Alert #{alt.id}</span>
                          <div className="flex items-center gap-1.5">
                            <span
                              className={`px-2 py-0.5 rounded-full text-[10px] font-extrabold ${
                                alt.risk_level === 'High'
                                  ? 'bg-red-100 text-red-700'
                                  : 'bg-amber-100 text-amber-800'
                              }`}
                            >
                              {alt.risk_level} Risk
                            </span>
                            <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-slate-100 text-slate-700">
                              {alt.status || 'Open'}
                            </span>
                          </div>
                        </div>
                        <p className="font-bold text-slate-900 mb-1">{alt.message}</p>
                        <p className="text-[11px] text-slate-600 mb-1">
                          <strong>Worker:</strong> {alt.worker_id} | <strong>Zone:</strong> {alt.zone}
                        </p>
                        <p className="text-[11px] text-slate-500 italic">
                          <strong>Action:</strong> {alt.recommended_action}
                        </p>
                      </div>
                      <div className="mt-2 pt-2 border-t border-rose-200/60 flex items-center justify-between text-[10px] text-slate-500">
                        <span>Officer: {alt.assigned_officer}</span>
                        {(alt.repeat_count || 1) > 1 && (
                          <span className="font-bold text-blue-700">
                            Logged {alt.repeat_count}x (Dedup Active)
                          </span>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            ) : null}

            {/* Structured Safety Events Table */}
            {analysisResult.safety_events && analysisResult.safety_events.length > 0 ? (
              <div className="space-y-2 pt-2">
                <span className="text-xs font-bold text-slate-700 uppercase tracking-wider block">
                  Structured Safety Events ({analysisResult.safety_events.length})
                </span>
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-slate-200 text-[11px] font-bold text-slate-400 uppercase">
                        <th className="pb-1.5">Event ID</th>
                        <th className="pb-1.5">Worker</th>
                        <th className="pb-1.5">Violation</th>
                        <th className="pb-1.5 text-center">Risk</th>
                        <th className="pb-1.5 text-center">Alert Req.</th>
                        <th className="pb-1.5">Decision Engine Rationale</th>
                        <th className="pb-1.5 text-right">Trace &amp; PDF</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {analysisResult.safety_events.map((ev) => (
                        <tr key={ev.id} className="hover:bg-slate-50/70">
                          <td className="py-2 font-mono font-semibold text-slate-600">{ev.id}</td>
                          <td className="py-2 font-bold text-slate-900">{ev.worker_id}</td>
                          <td className="py-2 text-slate-800">{ev.violation_category}</td>
                          <td className="py-2 text-center">
                            <span
                              className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                                ev.risk_level === 'High'
                                  ? 'bg-red-100 text-red-700'
                                  : ev.risk_level === 'Medium'
                                  ? 'bg-amber-100 text-amber-700'
                                  : 'bg-emerald-100 text-emerald-700'
                              }`}
                            >
                              {ev.risk_level}
                            </span>
                          </td>
                          <td className="py-2 text-center">
                            {ev.alert_required ? (
                              <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-rose-100 text-rose-700">
                                Yes
                              </span>
                            ) : (
                              <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-slate-100 text-slate-500">
                                No
                              </span>
                            )}
                          </td>
                          <td className="py-2 text-slate-600 max-w-xs truncate" title={ev.decision_reason}>
                            {ev.decision_reason}
                          </td>
                          <td className="py-2 text-right whitespace-nowrap space-x-2">
                            <Link
                              to={`/app/events/${ev.id}`}
                              className="inline-flex items-center gap-1 px-2 py-1 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-800 font-semibold text-[11px]"
                            >
                              <Eye className="w-3 h-3" /> Details
                            </Link>
                            <button
                              type="button"
                              disabled={downloadingPdfId === ev.id}
                              onClick={async () => {
                                setDownloadingPdfId(ev.id);
                                try {
                                  await reportsApi.downloadEventPdf(ev.id);
                                } finally {
                                  setDownloadingPdfId(null);
                                }
                              }}
                              className="inline-flex items-center gap-1 px-2 py-1 rounded-lg bg-blue-50 hover:bg-blue-100 text-blue-700 font-semibold text-[11px] disabled:opacity-50"
                            >
                              <FileDown className="w-3 h-3" /> {downloadingPdfId === ev.id ? '...' : 'PDF'}
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            ) : (
              (!analysisResult.alerts || analysisResult.alerts.length === 0) && (
                <div className="p-4 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                  <span>
                    No safety violations or alerts required for this scan. The site conforms with required safety thresholds.
                  </span>
                </div>
              )
            )}
          </div>

          {/* Multi-Agent Orchestration Trace */}
          {analysisResult.orchestration_summary && (
            <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 space-y-4">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-slate-100 pb-3">
                <div>
                  <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                    <Cpu className="w-5 h-5 text-indigo-600" />
                    Multi-Agent Evidence Analysis ({analysisResult.orchestration_summary.overall_status || analysisResult.orchestration_status})
                  </h3>
                  <p className="text-xs text-slate-500 mt-0.5">
                    {analysisResult.image_uid || `Image #${analysisResult.analysis_id}`} • Session{' '}
                    <span className="font-mono font-semibold text-slate-700">{analysisResult.analysis_session_id || 'N/A'}</span>{' '}
                    • SHA-256: <span className="font-mono">{analysisResult.image_hash?.slice(0, 12) || 'n/a'}...</span>
                  </p>
                  <div className="flex flex-wrap gap-3 text-[11px] text-slate-500 mt-1">
                    <span><strong>Uploaded:</strong> {formatLocalDateTime(analysisResult.uploaded_at)}</span>
                    <span><strong>Started:</strong> {formatLocalDateTime(analysisResult.analysis_started_at)}</span>
                    <span><strong>Completed:</strong> {formatLocalDateTime(analysisResult.analysis_completed_at)}</span>
                  </div>
                </div>
                <Link
                  to={`/app?vision_analysis_id=${analysisResult.analysis_id}`}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-indigo-50 hover:bg-indigo-100 text-indigo-700 text-xs font-bold border border-indigo-200"
                >
                  Open Command Center <ChevronRight className="w-3.5 h-3.5" />
                </Link>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
                {[
                  ...(analysisResult.orchestration_summary.completed_agents || []).map((k) => [k, 'completed']),
                  ...(analysisResult.orchestration_summary.failed_agents || []).map((k) => [k, 'failed']),
                ].map(([agentKey, st]) => (
                  <Link
                    key={agentKey}
                    to={`/app/agents/${agentKey}?vision_analysis_id=${analysisResult.analysis_id}`}
                    className="p-3 rounded-xl border border-slate-200 hover:border-blue-400 bg-slate-50/70 transition-colors"
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-bold text-slate-800 capitalize">{agentKey.replace(/_/g, ' ')}</span>
                      <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                        st === 'completed' ? 'bg-emerald-100 text-emerald-700' : 'bg-rose-100 text-rose-700'
                      }`}>{st}</span>
                    </div>
                  </Link>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Analysis History Gallery */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 space-y-4">
        <div className="flex items-center justify-between border-b border-slate-100 pb-3">
          <div>
            <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
              <Clock className="w-4 h-4 text-blue-600" />
              Past Vision Analyses Gallery
            </h3>
            <p className="text-xs text-slate-500 mt-0.5">
              Click any previous scan to reopen annotated results
            </p>
          </div>
          <button
            onClick={fetchHistory}
            className="text-xs font-semibold text-blue-600 hover:text-blue-700 flex items-center gap-1"
          >
            <RefreshCw className="w-3 h-3" /> Refresh
          </button>
        </div>

        {history.length > 0 ? (
          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6 gap-3">
            {history.map((item) => (
              <div
                key={item.id}
                onClick={() => handleReopenHistory(item)}
                className="group border border-slate-200 rounded-xl overflow-hidden hover:border-blue-500 hover:shadow-md cursor-pointer transition-all bg-slate-50 flex flex-col"
              >
                <div className="h-28 bg-slate-900 overflow-hidden relative flex items-center justify-center">
                  {imageErrors[item.id] || !(item.annotated_path || item.original_path) ? (
                    <div className="flex flex-col items-center justify-center text-slate-400 gap-1.5 p-2 text-center select-none">
                      <ImageOff className="w-5 h-5 text-slate-500" />
                      <span className="text-[10px] font-medium text-slate-400 leading-tight">Image unavailable</span>
                    </div>
                  ) : (
                    <img
                      src={getFullImgUrl(item.annotated_path || item.original_path)}
                      alt={`Analysis ${item.id}`}
                      onError={() => setImageErrors((prev) => ({ ...prev, [item.id]: true }))}
                      className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-200"
                    />
                  )}
                  <span
                    className={`absolute bottom-1.5 right-1.5 px-1.5 py-0.5 rounded text-[9px] font-black ${
                      item.summary?.image_risk_level === 'High'
                        ? 'bg-red-500 text-white'
                        : item.summary?.image_risk_level === 'Moderate'
                        ? 'bg-amber-500 text-white'
                        : 'bg-emerald-500 text-white'
                    }`}
                  >
                    {item.summary?.image_risk_level || 'Low'}
                  </span>
                </div>
                <div className="p-2 text-[11px] space-y-0.5 bg-white flex-1">
                  <div className="font-bold text-slate-800 truncate">
                    {item.image_uid || `Scan #${item.id}`}
                  </div>
                  <div className="text-[10px] text-slate-400 truncate" title={formatLocalDateTime(item.uploaded_at || item.created_at)}>
                    {formatLocalDateTime(item.uploaded_at || item.created_at)}
                  </div>
                  <div className="text-[10px] text-blue-600 font-semibold">
                    {item.summary?.violations?.length || 0} violations
                  </div>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <div className="py-8 text-center text-slate-400 text-xs">
            No previous vision scans recorded yet. Upload a site photo above to run analysis.
          </div>
        )}
      </div>
    </div>
  );
};

export default AiVisionPage;
