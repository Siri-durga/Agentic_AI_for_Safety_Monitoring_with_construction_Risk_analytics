import React from 'react';
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Legend
} from 'recharts';
import { ShieldCheck, Info } from 'lucide-react';

const OshaBenchmarkCard = ({ oshaBenchmarks = [], hazardsByCategory = [] }) => {
  // Calculate total user open hazards
  const totalUserHazards = hazardsByCategory.reduce((acc, curr) => acc + (curr.count || 0), 0);

  // Map category data for comparison
  const chartData = oshaBenchmarks.map((b) => {
    const userCat = hazardsByCategory.find((h) => h.category === b.category);
    const userCount = userCat ? userCat.count : 0;
    const userSharePct = totalUserHazards > 0
      ? Number(((userCount / totalUserHazards) * 100).toFixed(1))
      : 0;

    return {
      category: b.category,
      osha_share: b.share_pct,
      user_share: userSharePct,
      top_standard: b.top_standard,
      count: userCount,
    };
  });

  return (
    <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-100">
        <div className="flex items-center gap-3">
          <div className="p-2.5 rounded-xl bg-blue-50 text-blue-600">
            <ShieldCheck className="w-5 h-5" />
          </div>
          <div>
            <h3 className="text-base font-bold text-slate-900">
              Industry benchmark (OSHA, US construction)
            </h3>
            <p className="text-xs text-slate-500">
              Violations benchmark by category: OSHA historical distribution vs site open hazards
            </p>
          </div>
        </div>
        <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-slate-100 text-slate-600 text-xs font-medium self-start sm:self-auto">
          <Info className="w-3.5 h-3.5 text-slate-400" />
          <span>US OSHA historical data, shown for context, not real-time</span>
        </div>
      </div>

      <div className="mt-6 h-72 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={chartData} margin={{ top: 10, right: 10, left: -10, bottom: 25 }}>
            <XAxis
              dataKey="category"
              tick={{ fontSize: 11, fill: '#64748b' }}
              interval={0}
              angle={-25}
              textAnchor="end"
            />
            <YAxis
              tick={{ fontSize: 11, fill: '#64748b' }}
              unit="%"
            />
            <Tooltip
              content={({ active, payload, label }) => {
                if (active && payload && payload.length) {
                  const item = payload[0].payload;
                  return (
                    <div className="bg-slate-900 text-white p-3 rounded-xl shadow-xl text-xs space-y-1">
                      <p className="font-bold text-sm text-blue-300">{label}</p>
                      <p className="text-slate-300">OSHA Historical Share: <span className="font-semibold text-white">{item.osha_share}%</span></p>
                      <p className="text-slate-300">Site Open Hazards Share: <span className="font-semibold text-blue-400">{item.user_share}%</span> ({item.count} items)</p>
                      {item.top_standard && (
                        <p className="text-slate-400 text-[11px] pt-1 border-t border-slate-700">Top Standard: {item.top_standard}</p>
                      )}
                    </div>
                  );
                }
                return null;
              }}
            />
            <Legend wrapperStyle={{ paddingTop: '10px', fontSize: '12px' }} />
            <Bar dataKey="osha_share" name="OSHA Historical Citations %" fill="#94a3b8" radius={[4, 4, 0, 0]} />
            <Bar dataKey="user_share" name="Your Site Open Hazards %" fill="#2563eb" radius={[4, 4, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>

      <div className="mt-4 pt-4 border-t border-slate-100 grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
        <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-100">
          <span className="text-slate-500 block">Top Cited Category</span>
          <span className="font-bold text-slate-800">Working at Height</span>
        </div>
        <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-100">
          <span className="text-slate-500 block">Top Cited Standard</span>
          <span className="font-bold text-slate-800">1926.501 (Fall Protection)</span>
        </div>
        <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-100">
          <span className="text-slate-500 block">Agent Benchmark Rules</span>
          <span className="font-bold text-slate-800">Top 3 Categories Flagged</span>
        </div>
        <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-100">
          <span className="text-slate-500 block">Data Authority</span>
          <span className="font-bold text-slate-800">US Dept of Labor / OSHA</span>
        </div>
      </div>
    </div>
  );
};

export default OshaBenchmarkCard;
