import { useEffect, useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import { ArrowLeft, Download, Trophy, ArrowUpDown } from 'lucide-react';
import { useToast } from '../../contexts/ToastContext';
import ScoreBadge from '../../components/ScoreBadge';
import StatusBadge from '../../components/StatusBadge';
import { api } from '../../lib/api';

export default function ShortlistExport() {
  const { jobId } = useParams();
  const { addToast } = useToast();
  const [job, setJob] = useState(null);
  const [scored, setScored] = useState([]);

  useEffect(() => {
    (async () => {
      const [j, candidates] = await Promise.all([api.getJob(jobId).catch(() => null), api.listJobCandidates(jobId).catch(() => [])]);
      setJob(j);
      const normalized = candidates
        .map((c) => ({
          ...c,
          id: c.candidate_id,
          name: c.full_name,
          totalscore: typeof c.totalscore === 'number' ? c.totalscore : null,
          cheatFlags: c.cheat_flags,
        }))
        .sort((a, b) => {
          if (a.totalscore == null && b.totalscore == null) return 0;
          if (a.totalscore == null) return 1;
          if (b.totalscore == null) return -1;
          return b.totalscore - a.totalscore;
        });
      
      setScored(normalized);
    })();
  }, [jobId]);

  const handleExport = (format) => {
    addToast(`Generating ${format.toUpperCase()} report... Download will start shortly.`, 'info');
    setTimeout(() => {
      addToast(`${format.toUpperCase()} report downloaded!`, 'success');
    }, 1500);
  };

  return (
    <div>
      <Link to={`/dashboard/jobs/${jobId}`} className="inline-flex items-center gap-1.5 text-sm text-slate-500 hover:text-slate-700 mb-6">
        <ArrowLeft className="w-4 h-4" /> Back to {job?.title || 'Job'}
      </Link>

      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
            <Trophy className="w-6 h-6 text-amber-500" /> Candidate Shortlist
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            {scored.length} scored candidate{scored.length !== 1 ? 's' : ''} ranked by total score
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => handleExport('csv')}
            className="inline-flex items-center gap-1.5 px-3 py-2 text-sm font-medium border border-slate-200 rounded-lg hover:bg-slate-50 transition-colors"
          >
            <Download className="w-4 h-4" /> CSV
          </button>
          <button
            onClick={() => handleExport('pdf')}
            className="inline-flex items-center gap-1.5 px-3 py-2 text-sm font-medium bg-primary-600 text-white rounded-lg hover:bg-primary-700 transition-colors"
          >
            <Download className="w-4 h-4" /> PDF Report
          </button>
        </div>
      </div>

      {scored.length === 0 ? (
        <div className="text-center py-20 bg-white rounded-xl border border-slate-200">
          <Trophy className="w-12 h-12 text-slate-300 mx-auto mb-3" />
          <h3 className="text-lg font-semibold text-slate-700">No Scored Candidates Yet</h3>
          <p className="text-sm text-slate-400 mt-1">Complete evaluations to see the ranked shortlist.</p>
        </div>
      ) : (
        <div className="space-y-3">
          {scored.map((candidate, idx) => (
            <Link
              key={candidate.id}
              to={`/dashboard/candidates/${candidate.id}`}
              className="flex items-center gap-4 bg-white rounded-xl border border-slate-200 p-5 hover:shadow-md hover:border-primary-200 transition-all"
            >
              <div className={`w-10 h-10 rounded-full flex items-center justify-center text-white font-bold text-sm
                ${idx === 0 ? 'bg-amber-500' : idx === 1 ? 'bg-slate-400' : idx === 2 ? 'bg-amber-700' : 'bg-slate-300'}`}>
                #{idx + 1}
              </div>
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2">
                  <p className="font-semibold text-slate-900">{candidate.name}</p>
                  <StatusBadge status={candidate.status} />
                  {candidate.cheatFlags > 0 && (
                    <span className="text-xs px-2 py-0.5 rounded-full bg-red-50 text-red-600 font-medium">
                      {candidate.cheatFlags} flag{candidate.cheatFlags > 1 ? 's' : ''}
                    </span>
                  )}
                </div>
                <p className="text-xs text-slate-400 mt-0.5">{candidate.email}</p>
              </div>
              <ScoreBadge score={candidate.totalscore} size="md" />
            </Link>
          ))}
        </div>
      )}

      {/* Comparison Table */}
      {scored.length >= 2 && (
        <div className="mt-8 bg-white rounded-xl border border-slate-200 p-6">
          <h2 className="font-semibold text-slate-900 flex items-center gap-2 mb-4">
            <ArrowUpDown className="w-5 h-5 text-slate-400" /> Side-by-Side Comparison
          </h2>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-200">
                  <th className="text-left py-2 px-3 text-xs text-slate-500 font-semibold">Metric</th>
                  {scored.slice(0, 5).map(c => (
                    <th key={c.id} className="text-center py-2 px-3 text-xs text-slate-500 font-semibold">{c.name.split(' ')[0]}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                <tr>
                  <td className="py-3 px-3 text-slate-600">Total Score</td>
                  {scored.slice(0, 5).map(c => (
                    <td key={c.id} className="py-3 px-3 text-center font-bold text-slate-900">{c.totalscore != null ? c.totalscore.toFixed(1) : '—'}</td>
                  ))}
                </tr>
                <tr>
                  <td className="py-3 px-3 text-slate-600">Status</td>
                  {scored.slice(0, 5).map(c => (
                    <td key={c.id} className="py-3 px-3 text-center"><StatusBadge status={c.status} /></td>
                  ))}
                </tr>
                <tr>
                  <td className="py-3 px-3 text-slate-600">Cheat Flags</td>
                  {scored.slice(0, 5).map(c => (
                    <td key={c.id} className="py-3 px-3 text-center">
                      <span className={c.cheatFlags > 0 ? 'text-red-600 font-semibold' : 'text-green-600'}>{c.cheatFlags}</span>
                    </td>
                  ))}
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
