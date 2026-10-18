import React from 'react';
import { ShieldCheck, Coins, Sparkles, Layers, ArrowLeft } from 'lucide-react';
import { Link } from 'react-router-dom';

const MilestonePlaceholderPage = ({ title, milestone = 'Milestone 2', description, icon: Icon = ShieldCheck }) => {
  return (
    <div className="min-h-[70vh] flex flex-col items-center justify-center text-center p-8 bg-white rounded-2xl border border-slate-200 shadow-sm animate-fadeIn space-y-6">
      <div className="w-16 h-16 rounded-3xl bg-blue-50 text-blue-600 flex items-center justify-center shadow-lg shadow-blue-500/10">
        <Icon className="w-8 h-8" />
      </div>

      <div className="space-y-2 max-w-lg">
        <span className="px-3.5 py-1 rounded-full text-xs font-bold bg-amber-50 text-amber-700 border border-amber-200 uppercase tracking-wider">
          Coming in a later milestone ({milestone})
        </span>
        <h2 className="text-3xl font-black text-slate-900 tracking-tight pt-2">
          {title}
        </h2>
        <p className="text-sm text-slate-500 leading-relaxed">
          {description}
        </p>
      </div>

      <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 max-w-md text-xs text-slate-600 text-left space-y-2">
        <div className="flex items-center gap-2 font-bold text-slate-800">
          <Sparkles className="w-4 h-4 text-blue-600" />
          <span>Milestone 1 Active Scope:</span>
        </div>
        <p className="text-slate-500">
          This system is currently focused on <strong>Milestone 1: Site Risk Monitoring &amp; Hazard Detection</strong>. Please explore our live Site Risks, Projects, AI Agents, and OSHA benchmark capabilities.
        </p>
      </div>

      <Link
        to="/app"
        className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-xs font-bold shadow-md shadow-blue-600/20 transition-all hover:scale-105"
      >
        <ArrowLeft className="w-4 h-4" />
        <span>Return to Overview</span>
      </Link>
    </div>
  );
};

export default MilestonePlaceholderPage;
