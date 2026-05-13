import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Plus, Briefcase, Users, CheckCircle2, Clock } from 'lucide-react';
import { api } from '../../lib/api';
import { useToast } from '../../contexts/ToastContext';

function formatCreatedAt(value) {
  if (!value) return 'Unknown date';
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? 'Unknown date' : parsed.toLocaleDateString();
}

export default function JobsList() {
  const navigate = useNavigate();
  const { addToast } = useToast();
  const [jobs, setJobs] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const data = await api.listJobs();
        if (!active) return;
        setJobs(Array.isArray(data) ? data : []);
      } catch (e) {
        addToast(`Failed to load jobs: ${e.message}`, 'error');
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, [addToast]);

  return (
    <div>
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Jobs</h1>
          <p className="text-sm text-slate-500 mt-1">Manage your job postings and candidates.</p>
        </div>
        <Link
          to="/dashboard/jobs/new"
          className="inline-flex items-center gap-2 px-4 py-2.5 bg-primary-600 text-white text-sm font-semibold rounded-lg hover:bg-primary-700 transition-colors"
        >
          <Plus className="w-4 h-4" /> New Job
        </Link>
      </div>

      {loading ? (
        <p className="text-sm text-slate-500">Loading jobs...</p>
      ) : (
        jobs.length === 0 ? (
          <div className="bg-white rounded-xl border border-dashed border-slate-300 p-10 text-center">
            <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-primary-50">
              <Briefcase className="h-6 w-6 text-primary-600" />
            </div>
            <h2 className="text-lg font-semibold text-slate-900">No jobs to show yet</h2>
            <p className="mt-2 text-sm text-slate-500">
              Create a new role to start collecting candidates, or refresh after legacy jobs finish loading.
            </p>
          </div>
        ) : (
          <div className="grid gap-4">
            {jobs.map((job) => (
              <div
                key={job.job_id}
                onClick={() => navigate(`/dashboard/jobs/${job.job_id}`)}
                className="bg-white rounded-xl border border-slate-200 p-5 hover:shadow-md hover:border-primary-200 transition-all cursor-pointer"
              >
                <div className="flex items-start justify-between">
                  <div className="flex items-center gap-3">
                    <div className="w-10 h-10 rounded-xl bg-primary-50 flex items-center justify-center">
                      <Briefcase className="w-5 h-5 text-primary-600" />
                    </div>
                    <div>
                      <h3 className="font-semibold text-slate-900">{job.title}</h3>
                      <p className="text-xs text-slate-400 mt-0.5">
                        Created {formatCreatedAt(job.created_at)}
                      </p>
                    </div>
                  </div>
                </div>
                <p className="text-sm text-slate-600 mt-3 line-clamp-2">{job.description || 'No description'}</p>
                <div className="flex items-center gap-5 mt-4 pt-4 border-t border-slate-100">
                  <div className="flex items-center gap-1.5 text-sm text-slate-500">
                    <Users className="w-4 h-4" />
                    <span>{job.candidate_count ?? 0} candidates</span>
                  </div>
                  <div className="flex items-center gap-1.5 text-sm text-slate-500">
                    <Clock className="w-4 h-4" />
                    <span>{job.submitted_answers ?? 0} submitted</span>
                  </div>
                  <div className="flex items-center gap-1.5 text-sm text-slate-500">
                    <CheckCircle2 className="w-4 h-4" />
                    <span>LLM scoring pending</span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )
      )}
    </div>
  );
}
