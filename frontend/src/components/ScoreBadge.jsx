export default function ScoreBadge({ score, size = 'md' }) {
  if (score === null || score === undefined) {
    return <span className="text-xs text-slate-400 italic">Pending</span>;
  }

  const getColor = (s) => {
    if (s >= 85) return 'text-green-600 bg-green-50 ring-green-200';
    if (s >= 70) return 'text-primary-600 bg-primary-50 ring-primary-200';
    if (s >= 50) return 'text-amber-600 bg-amber-50 ring-amber-200';
    return 'text-red-600 bg-red-50 ring-red-200';
  };

  const sizes = {
    sm: 'w-8 h-8 text-xs',
    md: 'w-12 h-12 text-sm font-bold',
    lg: 'w-20 h-20 text-xl font-bold',
  };

  return (
    <div className={`${sizes[size]} ${getColor(score)} rounded-full ring-2 flex items-center justify-center`}>
      {score.toFixed(0)}
    </div>
  );
}
