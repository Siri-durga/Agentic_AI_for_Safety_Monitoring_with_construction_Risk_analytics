import React from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  HardHat,
  ArrowRight,
  ShieldAlert,
  AlertTriangle,
  Flame,
  Truck,
  FileCheck2,
  Coins,
  Clock,
  ClipboardList,
  Activity,
  Layers,
  Bot,
  Bell,
  Cpu,
  Database,
  Lock,
  Workflow,
  Sparkles,
  ChevronRight,
  ShieldCheck,
  CheckCircle2,
  BarChart3,
  SearchCheck,
  Eye
} from 'lucide-react';
import { BarChart, Bar, ResponsiveContainer, XAxis } from 'recharts';
import { useAuth } from '../context/AuthContext';

// Static preview chart data
const previewChartData = [
  { name: 'Mon', score: 32 },
  { name: 'Tue', score: 45 },
  { name: 'Wed', score: 28 },
  { name: 'Thu', score: 62 },
  { name: 'Fri', score: 40 },
  { name: 'Sat', score: 35 },
  { name: 'Sun', score: 48 },
];

const LandingPage = () => {
  const { isAuthenticated } = useAuth();
  const navigate = useNavigate();
  const targetLaunchRoute = isAuthenticated ? '/app' : '/login';

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 selection:bg-blue-600 selection:text-white">

      {/* SECTION 1: STICKY NAVBAR */}
      <header className="sticky top-0 z-40 bg-navy-950/90 backdrop-blur-md border-b border-slate-800 text-white transition-all">
        <div className="max-w-7xl mx-auto px-6 h-20 flex items-center justify-between">
          <Link to="/" className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-blue-600 flex items-center justify-center text-white shadow-lg shadow-blue-600/30">
              <HardHat className="w-6 h-6" />
            </div>
            <div>
              <span className="font-extrabold text-xl tracking-tight">BuildSure AI</span>
              <span className="block text-[10px] text-blue-400 uppercase tracking-widest font-semibold -mt-1">
                Risk Intelligence
              </span>
            </div>
          </Link>

          {/* Nav links */}
          <nav className="hidden md:flex items-center gap-8 text-sm font-medium text-slate-300">
            <a href="#problem" className="hover:text-blue-400 transition-colors">The Problem</a>
            <a href="#platform" className="hover:text-blue-400 transition-colors">Platform</a>
            <a href="#agents" className="hover:text-blue-400 transition-colors">Agents</a>
            <a href="#how-it-works" className="hover:text-blue-400 transition-colors">How it works</a>
          </nav>

          {/* Action buttons */}
          <div className="flex items-center gap-3">
            <Link
              to="/login"
              className="px-4 py-2 text-sm font-semibold text-slate-200 hover:text-white transition-colors"
            >
              Sign in
            </Link>
            <Link
              to={targetLaunchRoute}
              className="px-5 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-sm font-bold shadow-lg shadow-blue-600/30 transition-all hover:scale-[1.02] flex items-center gap-2"
            >
              <span>Launch workspace</span>
              <ArrowRight className="w-4 h-4" />
            </Link>
          </div>
        </div>
      </header>

      {/* SECTION 2: HERO */}
      <section className="relative bg-gradient-to-b from-navy-950 via-navy-900 to-slate-900 text-white pt-20 pb-32 overflow-hidden">
        <div className="max-w-7xl mx-auto px-6 grid grid-cols-1 lg:grid-cols-12 gap-12 items-center">
          
          {/* Left Hero Text */}
          <div className="lg:col-span-7 space-y-6">
            <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-blue-500/10 border border-blue-500/30 text-blue-400 text-xs font-bold tracking-wider uppercase">
              <Sparkles className="w-3.5 h-3.5" />
              <span>THE NEXT ERA OF CONSTRUCTION SAFETY</span>
            </div>

            <h1 className="text-5xl sm:text-6xl font-black tracking-tight leading-[1.1]">
              Build safer. <br />
              <span className="text-blue-400">See risk sooner.</span>
            </h1>

            <p className="text-lg text-slate-300 max-w-xl leading-relaxed">
              An intelligent command center for site hazards, workforce safety, compliance, insurance and operational reporting, in one beautiful workspace.
            </p>

            {/* CTA Buttons */}
            <div className="flex flex-wrap items-center gap-4 pt-2">
              <Link
                to={targetLaunchRoute}
                className="px-7 py-3.5 rounded-xl bg-blue-600 hover:bg-blue-500 text-white font-bold text-base shadow-xl shadow-blue-600/30 transition-all hover:scale-[1.02] flex items-center gap-2"
              >
                <span>Launch your workspace</span>
                <ArrowRight className="w-5 h-5" />
              </Link>
              <a
                href="#platform"
                className="px-6 py-3.5 rounded-xl bg-slate-800/80 hover:bg-slate-800 text-slate-200 hover:text-white font-semibold text-base border border-slate-700 transition-all"
              >
                Explore platform
              </a>
            </div>

            {/* Trust Chips */}
            <div className="pt-6 flex flex-wrap items-center gap-6 text-xs text-slate-400 font-medium border-t border-slate-800/80">
              <div className="flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-blue-400" />
                <span>Risk-based scores</span>
              </div>
              <div className="flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-blue-400" />
                <span>Agent-powered insights</span>
              </div>
              <div className="flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-blue-400" />
                <span>Audit trail</span>
              </div>
            </div>
          </div>

          {/* Right Hero Preview Card */}
          <div className="lg:col-span-5 relative">
            <div className="bg-slate-900/90 rounded-2xl border border-slate-800 p-6 shadow-2xl backdrop-blur-md relative z-10 space-y-5">
              <div className="flex items-center justify-between pb-3 border-b border-slate-800">
                <div>
                  <h3 className="font-bold text-sm text-white">Risk Command Center</h3>
                  <p className="text-xs text-slate-400">Portfolio Overview</p>
                </div>
                <span className="px-2.5 py-1 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 text-xs font-semibold flex items-center gap-1.5">
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span>
                  Live workspace
                </span>
              </div>

              {/* Three Mini Stats */}
              <div className="grid grid-cols-3 gap-3">
                <div className="p-3 rounded-xl bg-slate-800/60 border border-slate-800 text-center">
                  <span className="block text-xl font-extrabold text-white">12</span>
                  <span className="text-[11px] text-slate-400">Projects</span>
                </div>
                <div className="p-3 rounded-xl bg-slate-800/60 border border-slate-800 text-center">
                  <span className="block text-xl font-extrabold text-blue-400">94%</span>
                  <span className="text-[11px] text-slate-400">Completion</span>
                </div>
                <div className="p-3 rounded-xl bg-slate-800/60 border border-slate-800 text-center">
                  <span className="block text-xl font-extrabold text-amber-400">03</span>
                  <span className="text-[11px] text-slate-400">Alerts</span>
                </div>
              </div>

              {/* Mini static bar chart */}
              <div className="space-y-2">
                <div className="flex items-center justify-between text-xs text-slate-400 font-medium">
                  <span>Weekly Risk Index</span>
                  <span className="text-[10px] text-slate-500">Example dashboard</span>
                </div>
                <div className="h-28 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={previewChartData}>
                      <XAxis dataKey="name" tick={{ fontSize: 10, fill: '#64748b' }} axisLine={false} tickLine={false} />
                      <Bar dataKey="score" fill="#3b82f6" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </div>

            {/* Floating Card 1: Safety Agent */}
            <div className="hidden sm:flex absolute -bottom-8 -left-8 bg-navy-950/95 border border-blue-500/30 rounded-xl p-3.5 shadow-xl items-center gap-3 z-20 max-w-xs backdrop-blur-md">
              <div className="p-2 rounded-lg bg-blue-600 text-white shrink-0">
                <Bot className="w-5 h-5" />
              </div>
              <div className="text-xs">
                <p className="font-bold text-white">Safety Agent</p>
                <p className="text-slate-400 text-[11px]">Connected to inspection workflows</p>
              </div>
            </div>

            {/* Floating Card 2: Proactive hazard alerts */}
            <div className="hidden sm:flex absolute -top-6 -right-6 bg-navy-950/95 border border-amber-500/30 rounded-xl p-3.5 shadow-xl items-center gap-3 z-20 max-w-xs backdrop-blur-md">
              <div className="p-2 rounded-lg bg-amber-500 text-white shrink-0">
                <AlertTriangle className="w-5 h-5" />
              </div>
              <div className="text-xs">
                <p className="font-bold text-white">Proactive hazard alerts</p>
                <p className="text-slate-400 text-[11px]">Early warning anomaly detection</p>
              </div>
            </div>
          </div>

        </div>
      </section>

      {/* SECTION 3: THE PROBLEM */}
      <section id="problem" className="py-24 bg-white border-b border-slate-200">
        <div className="max-w-7xl mx-auto px-6 space-y-12">
          <div className="text-center max-w-3xl mx-auto space-y-4">
            <span className="text-xs font-bold uppercase tracking-wider text-blue-600 bg-blue-50 px-3 py-1 rounded-full border border-blue-200">
              The Construction Safety Reality
            </span>
            <h2 className="text-3xl sm:text-4xl font-extrabold text-slate-900 tracking-tight">
              Hazards are usually discovered only after an incident occurs.
            </h2>
            <p className="text-base text-slate-600 leading-relaxed">
              Construction sites are dynamic high-risk ecosystems facing disjointed communications, paper-based compliance logs, and delayed incident reporting.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
            <div className="p-6 rounded-2xl bg-slate-50 border border-slate-200 space-y-3 hover:border-blue-300 transition-colors">
              <div className="w-12 h-12 rounded-xl bg-red-100 text-red-600 flex items-center justify-center font-bold">
                <ShieldAlert className="w-6 h-6" />
              </div>
              <h3 className="font-bold text-base text-slate-800">Worker Safety Risks</h3>
              <p className="text-xs text-slate-600 leading-relaxed">
                Falls from height, PPE non-compliance, and severe heat exposure frequently go unnoticed until medical intervention is required.
              </p>
            </div>

            <div className="p-6 rounded-2xl bg-slate-50 border border-slate-200 space-y-3 hover:border-blue-300 transition-colors">
              <div className="w-12 h-12 rounded-xl bg-amber-100 text-amber-600 flex items-center justify-center font-bold">
                <Truck className="w-6 h-6" />
              </div>
              <h3 className="font-bold text-base text-slate-800">Equipment & Traffic Hazards</h3>
              <p className="text-xs text-slate-600 leading-relaxed">
                Overdue heavy machinery inspections and shared pedestrian-vehicle transit corridors create blind spot collisions.
              </p>
            </div>

            <div className="p-6 rounded-2xl bg-slate-50 border border-slate-200 space-y-3 hover:border-blue-300 transition-colors">
              <div className="w-12 h-12 rounded-xl bg-blue-100 text-blue-600 flex items-center justify-center font-bold">
                <FileCheck2 className="w-6 h-6" />
              </div>
              <h3 className="font-bold text-base text-slate-800">Compliance & Regulatory Exposure</h3>
              <p className="text-xs text-slate-600 leading-relaxed">
                OSHA citations and missing scaffold inspection logs lead to severe statutory stop-work fines and project delays.
              </p>
            </div>

            <div className="p-6 rounded-2xl bg-slate-50 border border-slate-200 space-y-3 hover:border-blue-300 transition-colors">
              <div className="w-12 h-12 rounded-xl bg-purple-100 text-purple-600 flex items-center justify-center font-bold">
                <Clock className="w-6 h-6" />
              </div>
              <h3 className="font-bold text-base text-slate-800">Delayed Reporting & Inspections</h3>
              <p className="text-xs text-slate-600 leading-relaxed">
                Manual clipboard audits lag behind rapid daily site shifts, leaving risk blind spots completely unmitigated.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* SECTION 4: PLATFORM / WHAT WE'RE BUILDING */}
      <section id="platform" className="py-24 bg-slate-50 border-b border-slate-200">
        <div className="max-w-7xl mx-auto px-6 space-y-12">
          <div className="text-center max-w-3xl mx-auto space-y-4">
            <span className="text-xs font-bold uppercase tracking-wider text-blue-600 bg-blue-50 px-3 py-1 rounded-full border border-blue-200">
              The Platform
            </span>
            <h2 className="text-3xl sm:text-4xl font-extrabold text-slate-900 tracking-tight">
              A comprehensive intelligence suite for every construction risk.
            </h2>
            <p className="text-base text-slate-600 leading-relaxed">
              BuildSure AI unites IoT telemetry, automated computer vision, deterministic safety rules, and agentic LLMs into a centralized risk registry.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            {/* Feature 1 - Live */}
            <div className="p-6 rounded-2xl bg-white border border-slate-200 shadow-sm space-y-3 relative overflow-hidden">
              <div className="flex items-center justify-between">
                <div className="p-2.5 rounded-xl bg-blue-50 text-blue-600">
                  <Activity className="w-5 h-5" />
                </div>
                <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-emerald-50 text-emerald-700 border border-emerald-200">
                  Live
                </span>
              </div>
              <h3 className="font-bold text-base text-slate-900">Monitor Site Risks</h3>
              <p className="text-xs text-slate-600 leading-relaxed">
                Ingest daily meteorological data, subcontractor headcounts, and equipment inspection statuses in real-time.
              </p>
            </div>

            {/* Feature 2 - Live */}
            <div className="p-6 rounded-2xl bg-white border border-slate-200 shadow-sm space-y-3 relative overflow-hidden">
              <div className="flex items-center justify-between">
                <div className="p-2.5 rounded-xl bg-blue-50 text-blue-600">
                  <Eye className="w-5 h-5" />
                </div>
                <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-emerald-50 text-emerald-700 border border-emerald-200">
                  Live
                </span>
              </div>
              <h3 className="font-bold text-base text-slate-900">Detect Safety Hazards</h3>
              <p className="text-xs text-slate-600 leading-relaxed">
                Ultralytics YOLO computer vision and deterministic rule engines identify missing PPE and site conflict patterns.
              </p>
            </div>

            {/* Feature 3 - Live */}
            <div className="p-6 rounded-2xl bg-white border border-slate-200 shadow-sm space-y-3 relative overflow-hidden">
              <div className="flex items-center justify-between">
                <div className="p-2.5 rounded-xl bg-blue-50 text-blue-600">
                  <BarChart3 className="w-5 h-5" />
                </div>
                <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-emerald-50 text-emerald-700 border border-emerald-200">
                  Live
                </span>
              </div>
              <h3 className="font-bold text-base text-slate-900">Calculate Project Risk Score</h3>
              <p className="text-xs text-slate-600 leading-relaxed">
                Formulated 0–100 risk scoring with bands (Low, Moderate, Elevated, Critical) calculated across project and portfolio.
              </p>
            </div>

            {/* Feature 4 - Live */}
            <div className="p-6 rounded-2xl bg-white border border-slate-200 shadow-sm space-y-3 relative overflow-hidden">
              <div className="flex items-center justify-between">
                <div className="p-2.5 rounded-xl bg-blue-50 text-blue-600">
                  <Layers className="w-5 h-5" />
                </div>
                <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-emerald-50 text-emerald-700 border border-emerald-200">
                  Live
                </span>
              </div>
              <h3 className="font-bold text-base text-slate-900">Dashboards & OSHA Benchmark</h3>
              <p className="text-xs text-slate-600 leading-relaxed">
                Visual analytics comparing site hazard distributions against official historical US OSHA enforcement violation data.
              </p>
            </div>

            {/* Feature 5 - Coming Soon */}
            <div className="p-6 rounded-2xl bg-white/70 border border-slate-200 shadow-sm space-y-3 relative opacity-85">
              <div className="flex items-center justify-between">
                <div className="p-2.5 rounded-xl bg-slate-100 text-slate-500">
                  <ShieldCheck className="w-5 h-5" />
                </div>
                <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-slate-100 text-slate-500 border border-slate-200">
                  Coming soon
                </span>
              </div>
              <h3 className="font-bold text-base text-slate-700">Check Compliance</h3>
              <p className="text-xs text-slate-500 leading-relaxed">
                Automated regulatory audit trail matching contractor work permits to regional safety standards.
              </p>
            </div>

            {/* Feature 6 - Coming Soon */}
            <div className="p-6 rounded-2xl bg-white/70 border border-slate-200 shadow-sm space-y-3 relative opacity-85">
              <div className="flex items-center justify-between">
                <div className="p-2.5 rounded-xl bg-slate-100 text-slate-500">
                  <Coins className="w-5 h-5" />
                </div>
                <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-slate-100 text-slate-500 border border-slate-200">
                  Coming soon
                </span>
              </div>
              <h3 className="font-bold text-base text-slate-700">Analyze Insurance Risk</h3>
              <p className="text-xs text-slate-500 leading-relaxed">
                Actuarial underwriting scores and proactive incident prevention indices for insurance premium reductions.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* SECTION 5: AGENTIC AI EXPLAINED */}
      <section id="agents" className="py-24 bg-navy-950 text-white border-b border-slate-800">
        <div className="max-w-7xl mx-auto px-6 space-y-16">
          <div className="text-center max-w-3xl mx-auto space-y-4">
            <span className="text-xs font-bold uppercase tracking-wider text-blue-400 bg-blue-500/10 px-3 py-1 rounded-full border border-blue-500/30">
              Agentic Architecture
            </span>
            <h2 className="text-3xl sm:text-4xl font-extrabold tracking-tight">
              Moving from passive chatbots to proactive autonomous agents.
            </h2>
            <p className="text-base text-slate-400 leading-relaxed">
              Traditional AI waits for prompts. Agentic AI continuously loads telemetry, detects anomalies, calculates risk, formulates mitigations, and triggers emergency actions.
            </p>
          </div>

          {/* Side-by-side comparison */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
            <div className="p-8 rounded-2xl bg-slate-900 border border-slate-800 space-y-4">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-400">Traditional AI</span>
              <h3 className="text-xl font-bold text-slate-200">Passive Question-Answering</h3>
              <div className="p-4 rounded-xl bg-slate-950 border border-slate-800 text-sm font-mono text-slate-300 flex items-center justify-between">
                <span>User Prompt</span>
                <ChevronRight className="w-4 h-4 text-slate-500" />
                <span>LLM Generation</span>
                <ChevronRight className="w-4 h-4 text-slate-500" />
                <span>Text Output</span>
              </div>
              <p className="text-xs text-slate-400 leading-relaxed">
                Requires manual prompting, lacks database awareness, and does not execute corrective actions.
              </p>
            </div>

            <div className="p-8 rounded-2xl bg-blue-950/40 border border-blue-500/40 space-y-4 shadow-xl shadow-blue-900/10">
              <span className="text-xs font-bold uppercase tracking-wider text-blue-400">Agentic AI (LangGraph)</span>
              <h3 className="text-xl font-bold text-white">Continuous Autonomous Workflows</h3>
              <div className="p-4 rounded-xl bg-slate-950 border border-blue-500/30 text-xs font-mono text-blue-300 flex items-center justify-between flex-wrap gap-2">
                <span>Input Data</span>
                <ChevronRight className="w-4 h-4 text-blue-500" />
                <span>Agent Analyses</span>
                <ChevronRight className="w-4 h-4 text-blue-500" />
                <span>Agent Decides</span>
                <ChevronRight className="w-4 h-4 text-blue-500" />
                <span>Agent Acts</span>
              </div>
              <p className="text-xs text-slate-300 leading-relaxed">
                Graph-governed execution states: loads site sensors, flags hazards, scores risk, writes alerts, and updates databases.
              </p>
            </div>
          </div>

          {/* Specialized Agent Cards */}
          <div className="grid grid-cols-1 md:grid-cols-5 gap-4 pt-4">
            <div className="p-5 rounded-xl bg-slate-900 border border-blue-500/50 space-y-2">
              <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">
                Live in M1
              </span>
              <h4 className="font-bold text-sm text-white">Site Risk Agent</h4>
              <p className="text-xs text-slate-400">
                Analyzes weather, observations, and images to compute risk scores and trigger alerts.
              </p>
            </div>

            <div className="p-5 rounded-xl bg-slate-900/60 border border-slate-800 space-y-2 opacity-75">
              <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-slate-800 text-slate-400">
                Coming soon
              </span>
              <h4 className="font-bold text-sm text-slate-300">Safety Agent</h4>
              <p className="text-xs text-slate-500">
                Coordinates daily safety toolbox talks and verifies subcontractor crew PPE compliance.
              </p>
            </div>

            <div className="p-5 rounded-xl bg-slate-900/60 border border-slate-800 space-y-2 opacity-75">
              <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-slate-800 text-slate-400">
                Coming soon
              </span>
              <h4 className="font-bold text-sm text-slate-300">Compliance Agent</h4>
              <p className="text-xs text-slate-500">
                Cross-references regional building safety codes, permit expirations, and OSHA filings.
              </p>
            </div>

            <div className="p-5 rounded-xl bg-slate-900/60 border border-slate-800 space-y-2 opacity-75">
              <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-slate-800 text-slate-400">
                Coming soon
              </span>
              <h4 className="font-bold text-sm text-slate-300">Insurance Agent</h4>
              <p className="text-xs text-slate-500">
                Estimates insurance loss ratios and compiles real-time risk mitigation evidence packets.
              </p>
            </div>

            <div className="p-5 rounded-xl bg-slate-900/60 border border-slate-800 space-y-2 opacity-75">
              <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-slate-800 text-slate-400">
                Coming soon
              </span>
              <h4 className="font-bold text-sm text-slate-300">Reporting Agent</h4>
              <p className="text-xs text-slate-500">
                Synthesizes executive safety summaries and audits for developer stakeholders.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* SECTION 6: HOW IT WORKS */}
      <section id="how-it-works" className="py-24 bg-white border-b border-slate-200">
        <div className="max-w-7xl mx-auto px-6 space-y-16">
          <div className="text-center max-w-3xl mx-auto space-y-4">
            <span className="text-xs font-bold uppercase tracking-wider text-blue-600 bg-blue-50 px-3 py-1 rounded-full border border-blue-200">
              Execution Architecture
            </span>
            <h2 className="text-3xl sm:text-4xl font-extrabold text-slate-900 tracking-tight">
              4-Step Autonomous Risk Intelligence Flow
            </h2>
            <p className="text-base text-slate-600 leading-relaxed">
              Mapped directly to our LangGraph state machine nodes for verifiable, deterministic safety execution.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
            <div className="p-6 rounded-2xl bg-slate-50 border border-slate-200 space-y-4 relative">
              <div className="w-10 h-10 rounded-xl bg-blue-600 text-white font-extrabold flex items-center justify-center">
                1
              </div>
              <h3 className="font-bold text-base text-slate-900">Collect Site Data</h3>
              <p className="text-xs text-slate-600 leading-relaxed">
                Node: <code className="text-blue-600 bg-blue-50 px-1.5 py-0.5 rounded">load_data</code>
                <br />
                Aggregates site observations, micro-weather, subcontractor headcounts, and recent vision logs.
              </p>
            </div>

            <div className="p-6 rounded-2xl bg-slate-50 border border-slate-200 space-y-4 relative">
              <div className="w-10 h-10 rounded-xl bg-blue-600 text-white font-extrabold flex items-center justify-center">
                2
              </div>
              <h3 className="font-bold text-base text-slate-900">Detect Hazards</h3>
              <p className="text-xs text-slate-600 leading-relaxed">
                Node: <code className="text-blue-600 bg-blue-50 px-1.5 py-0.5 rounded">detect_hazards</code>
                <br />
                Applies deterministic safety thresholds (wind &gt; 40 km/h, overdue machinery) and YOLO detections.
              </p>
            </div>

            <div className="p-6 rounded-2xl bg-slate-50 border border-slate-200 space-y-4 relative">
              <div className="w-10 h-10 rounded-xl bg-blue-600 text-white font-extrabold flex items-center justify-center">
                3
              </div>
              <h3 className="font-bold text-base text-slate-900">Score Risk</h3>
              <p className="text-xs text-slate-600 leading-relaxed">
                Node: <code className="text-blue-600 bg-blue-50 px-1.5 py-0.5 rounded">score_risk</code>
                <br />
                Calculates formulaic 0–100 project and portfolio risk metrics, assigning appropriate risk bands.
              </p>
            </div>

            <div className="p-6 rounded-2xl bg-slate-50 border border-slate-200 space-y-4 relative">
              <div className="w-10 h-10 rounded-xl bg-blue-600 text-white font-extrabold flex items-center justify-center">
                4
              </div>
              <h3 className="font-bold text-base text-slate-900">Recommend & Alert</h3>
              <p className="text-xs text-slate-600 leading-relaxed">
                Nodes: <code className="text-blue-600 bg-blue-50 px-1.5 py-0.5 rounded">recommend</code> &amp; <code className="text-blue-600 bg-blue-50 px-1.5 py-0.5 rounded">decide_and_act</code>
                <br />
                Generates mitigation actions, checks OSHA benchmarks, and issues critical notifications.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* SECTION 7: DASHBOARD PREVIEW */}
      <section className="py-24 bg-slate-100/70 border-b border-slate-200">
        <div className="max-w-7xl mx-auto px-6 space-y-12">
          <div className="text-center max-w-3xl mx-auto space-y-4">
            <span className="text-xs font-bold uppercase tracking-wider text-blue-600 bg-blue-50 px-3 py-1 rounded-full border border-blue-200">
              Live Interface Preview
            </span>
            <h2 className="text-3xl sm:text-4xl font-extrabold text-slate-900 tracking-tight">
              Intuitive workspace built for construction safety executives.
            </h2>
            <p className="text-base text-slate-600 leading-relaxed">
              Real-time portfolio gauge, top-priority hazards, actionable agent alerts, and industry benchmark comparisons.
            </p>
          </div>

          {/* Screenshot-style mock layout */}
          <div className="rounded-2xl border border-slate-300 bg-white shadow-xl p-8 space-y-8">
            <div className="flex items-center justify-between pb-4 border-b border-slate-100">
              <div className="flex items-center gap-3">
                <div className="w-3 h-3 rounded-full bg-red-400"></div>
                <div className="w-3 h-3 rounded-full bg-amber-400"></div>
                <div className="w-3 h-3 rounded-full bg-emerald-400"></div>
                <span className="text-xs font-semibold text-slate-400 pl-2">BuildSure AI — Risk Dashboard (Illustrative sample view)</span>
              </div>
              <span className="text-xs font-bold text-blue-600">Milestone 1 Core</span>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
              {/* Left Gauge Mock */}
              <div className="lg:col-span-4 p-6 rounded-2xl bg-slate-50 border border-slate-200 flex flex-col items-center text-center">
                <span className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-2">Portfolio Risk Score</span>
                <div className="w-36 h-36 rounded-full border-8 border-amber-500 border-t-amber-200 flex flex-col items-center justify-center my-3">
                  <span className="text-4xl font-black text-slate-800">42</span>
                  <span className="text-[10px] font-bold text-slate-400 uppercase">Moderate</span>
                </div>
                <p className="text-xs text-slate-500">Based on active hazard severity and site telemetries</p>
              </div>

              {/* Center Priority Hazards Mock */}
              <div className="lg:col-span-5 space-y-3">
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">Top Priority Hazards</h4>
                <div className="space-y-2">
                  <div className="p-3 rounded-xl bg-red-50 border border-red-200 flex items-center justify-between">
                    <div>
                      <p className="text-xs font-bold text-red-900">Unprotected scaffold edge</p>
                      <p className="text-[11px] text-red-600">Working at Height • North Tower</p>
                    </div>
                    <span className="px-2 py-0.5 rounded text-xs font-bold bg-red-600 text-white">Score: 15</span>
                  </div>
                  <div className="p-3 rounded-xl bg-amber-50 border border-amber-200 flex items-center justify-between">
                    <div>
                      <p className="text-xs font-bold text-amber-900">Excavation barricade missing</p>
                      <p className="text-[11px] text-amber-600">Excavation • Metro Line</p>
                    </div>
                    <span className="px-2 py-0.5 rounded text-xs font-bold bg-amber-500 text-white">Score: 16</span>
                  </div>
                </div>
              </div>

              {/* Right Alerts Mock */}
              <div className="lg:col-span-3 space-y-3">
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">Proactive Alerts</h4>
                <div className="p-4 rounded-xl bg-blue-50 border border-blue-200 space-y-2">
                  <div className="flex items-center gap-2 text-blue-700 font-bold text-xs">
                    <Bell className="w-4 h-4" />
                    <span>Wind Gust Advisory</span>
                  </div>
                  <p className="text-xs text-blue-900 leading-snug">
                    Exterior scaffolding works paused due to &gt;40 km/h wind readings.
                  </p>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* SECTION 8: TECH STACK STRIP */}
      <section className="py-16 bg-navy-950 text-white border-b border-slate-800">
        <div className="max-w-7xl mx-auto px-6 space-y-8">
          <div className="text-center">
            <span className="text-xs font-bold uppercase tracking-widest text-slate-400">
              Modern Enterprise Full-Stack &amp; AI Technologies
            </span>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-4 text-center">
            <div className="p-4 rounded-xl bg-slate-900 border border-slate-800 flex flex-col items-center justify-center gap-2">
              <Cpu className="w-5 h-5 text-cyan-400" />
              <span className="text-xs font-bold text-slate-200">React 18</span>
            </div>
            <div className="p-4 rounded-xl bg-slate-900 border border-slate-800 flex flex-col items-center justify-center gap-2">
              <Layers className="w-5 h-5 text-sky-400" />
              <span className="text-xs font-bold text-slate-200">Tailwind v3.4</span>
            </div>
            <div className="p-4 rounded-xl bg-slate-900 border border-slate-800 flex flex-col items-center justify-center gap-2">
              <Workflow className="w-5 h-5 text-emerald-400" />
              <span className="text-xs font-bold text-slate-200">FastAPI</span>
            </div>
            <div className="p-4 rounded-xl bg-slate-900 border border-slate-800 flex flex-col items-center justify-center gap-2">
              <Database className="w-5 h-5 text-blue-400" />
              <span className="text-xs font-bold text-slate-200">PostgreSQL</span>
            </div>
            <div className="p-4 rounded-xl bg-slate-900 border border-slate-800 flex flex-col items-center justify-center gap-2">
              <Bot className="w-5 h-5 text-indigo-400" />
              <span className="text-xs font-bold text-slate-200">LangGraph</span>
            </div>
            <div className="p-4 rounded-xl bg-slate-900 border border-slate-800 flex flex-col items-center justify-center gap-2">
              <Eye className="w-5 h-5 text-amber-400" />
              <span className="text-xs font-bold text-slate-200">YOLO &amp; OpenCV</span>
            </div>
            <div className="p-4 rounded-xl bg-slate-900 border border-slate-800 flex flex-col items-center justify-center gap-2">
              <Lock className="w-5 h-5 text-rose-400" />
              <span className="text-xs font-bold text-slate-200">JWT Auth</span>
            </div>
            <div className="p-4 rounded-xl bg-slate-900 border border-slate-800 flex flex-col items-center justify-center gap-2">
              <Layers className="w-5 h-5 text-blue-500" />
              <span className="text-xs font-bold text-slate-200">Docker</span>
            </div>
          </div>
        </div>
      </section>

      {/* SECTION 9: FINAL CTA & FOOTER */}
      <section className="py-24 bg-gradient-to-b from-navy-900 to-navy-950 text-white text-center">
        <div className="max-w-4xl mx-auto px-6 space-y-8">
          <div className="inline-flex items-center gap-2 p-3 rounded-2xl bg-blue-600/20 text-blue-400 border border-blue-500/30">
            <HardHat className="w-6 h-6" />
          </div>

          <h2 className="text-4xl sm:text-5xl font-black tracking-tight leading-tight">
            Ready to see risk sooner?
          </h2>

          <p className="text-base text-slate-300 max-w-xl mx-auto">
            Experience proactive construction risk intelligence with automated hazard detection, site scoring, and autonomous agents.
          </p>

          <div>
            <Link
              to={targetLaunchRoute}
              className="inline-flex items-center gap-2 px-8 py-4 rounded-xl bg-blue-600 hover:bg-blue-500 text-white font-bold text-base shadow-xl shadow-blue-600/30 transition-all hover:scale-105"
            >
              <span>Launch your workspace</span>
              <ArrowRight className="w-5 h-5" />
            </Link>
          </div>
        </div>
      </section>

      <footer className="py-8 bg-navy-950 text-slate-500 text-xs text-center border-t border-slate-900">
        <div className="max-w-7xl mx-auto px-6 flex flex-col sm:flex-row items-center justify-between gap-4">
          <div className="flex items-center gap-2 font-bold text-slate-400">
            <HardHat className="w-4 h-4 text-blue-500" />
            <span>BuildSure AI — Construction Risk Intelligence</span>
          </div>
          <div>
            <span>Scoped to <span className="text-blue-400 font-semibold">Milestone 1</span>: Site Risk Monitoring &amp; Hazard Detection</span>
          </div>
        </div>
      </footer>

    </div>
  );
};

export default LandingPage;
