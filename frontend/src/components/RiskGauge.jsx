import React from 'react';

const RiskGauge = ({ score = 0, band = 'Low', size = 180, strokeWidth = 14 }) => {
  const radius = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * radius;
  const clampedScore = Math.min(100, Math.max(0, score));
  const strokeDashoffset = circumference - (clampedScore / 100) * circumference;

  const getBandStyles = (b) => {
    switch (b) {
      case 'Critical':
        return {
          stroke: '#ef4444',
          bgBadge: 'bg-red-50 text-red-700 border-red-200',
          text: 'text-red-600',
          track: '#fee2e2',
        };
      case 'Elevated':
        return {
          stroke: '#f97316',
          bgBadge: 'bg-orange-50 text-orange-700 border-orange-200',
          text: 'text-orange-600',
          track: '#ffedd5',
        };
      case 'Moderate':
        return {
          stroke: '#f59e0b',
          bgBadge: 'bg-amber-50 text-amber-700 border-amber-200',
          text: 'text-amber-600',
          track: '#fef3c7',
        };
      case 'Low':
      default:
        return {
          stroke: '#10b981',
          bgBadge: 'bg-emerald-50 text-emerald-700 border-emerald-200',
          text: 'text-emerald-600',
          track: '#d1fae5',
        };
    }
  };

  const style = getBandStyles(band);

  return (
    <div className="flex flex-col items-center justify-center">
      <div className="relative" style={{ width: size, height: size }}>
        <svg width={size} height={size} className="transform -rotate-90">
          {/* Background track circle */}
          <circle
            cx={size / 2}
            cy={size / 2}
            r={radius}
            stroke="#f1f5f9"
            strokeWidth={strokeWidth}
            fill="transparent"
          />
          {/* Active progress arc */}
          <circle
            cx={size / 2}
            cy={size / 2}
            r={radius}
            stroke={style.stroke}
            strokeWidth={strokeWidth}
            strokeDasharray={circumference}
            strokeDashoffset={strokeDashoffset}
            strokeLinecap="round"
            fill="transparent"
            className="transition-all duration-1000 ease-out"
          />
        </svg>

        {/* Center label */}
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span className="text-4xl font-extrabold text-slate-800 tracking-tight">
            {clampedScore}
          </span>
          <span className="text-xs uppercase tracking-wider font-semibold text-slate-400">
            Out of 100
          </span>
        </div>
      </div>

      <div className={`mt-3 px-3.5 py-1 rounded-full text-xs font-bold border ${style.bgBadge} tracking-wide`}>
        {band.toUpperCase()} RISK
      </div>
    </div>
  );
};

export default RiskGauge;
