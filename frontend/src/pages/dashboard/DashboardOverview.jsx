import { useEffect, useMemo, useState } from 'react';
import { Briefcase, Users, Clock, CheckCircle2, Activity } from 'lucide-react';
import StatCard from '../../components/StatCard';
import { useAuth } from '../../contexts/AuthContext';
import { api } from '../../lib/api';

export default function DashboardOverview() {
  const { user } = useAuth();
  const [jobs, setJobs] = useState([]);
  const [activity, setActivity] = useState([]);

  useEffect(() => {
    (async () => {
      const jobRowsRaw = await api.listJobs().catch(() => []);
      const jobRows = Array.isArray(jobRowsRaw) ? jobRowsRaw : [];
      setJobs(jobRows);
      setActivity(
        jobRows.slice(0, 8).map((j) => ({
          id: j.job_id,
          type: 'job_created',
          message: `Job "${j.title}" has ${j.candidate_count} candidate(s)`,
          time: new Date(j.created_at).toLocaleString(),
        }))
      );
    })();
  }, []);

  const totalJobs = jobs.length;
  const totalCandidates = useMemo(() => jobs.reduce((sum, j) => sum + (j.candidate_count || 0), 0), [jobs]);
  const pendingInterviews = 0;
  const scored = 0;
  const firstName = (user?.name || user?.full_name || 'Recruiter').split(' ')[0];

  return (
    <div>
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-slate-900">Welcome back, {firstName}</h1>
        <p className="text-sm text-slate-500 mt-1">Here&apos;s an overview of your recruitment pipeline.</p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
        <StatCard icon={Briefcase} label="Active Jobs" value={totalJobs} sub="Across all positions" color="primary" />
        <StatCard icon={Users} label="Total Candidates" value={totalCandidates} sub={`${scored} evaluated`} color="green" />
        <StatCard icon={Clock} label="Pending Interviews" value={pendingInterviews} sub="Awaiting completion" color="amber" />
        <StatCard icon={CheckCircle2} label="Scored" value={scored} sub="Ready for review" color="purple" />
      </div>

      <div className="bg-white rounded-xl border border-slate-200 p-6">
        <div className="flex items-center gap-2 mb-5">
          <Activity className="w-5 h-5 text-slate-400" />
          <h2 className="font-semibold text-slate-900">Recent Activity</h2>
        </div>
        <div className="space-y-4">
          {activity.map(item => (
            <div key={item.id} className="flex items-start gap-3">
              <div className={`w-2 h-2 mt-2 rounded-full flex-shrink-0 ${
                item.type === 'candidate_scored' ? 'bg-green-500' :
                item.type === 'interview_completed' ? 'bg-amber-500' :
                item.type === 'cvs_uploaded' ? 'bg-primary-500' :
                'bg-purple-500'
              }`} />
              <div className="flex-1 min-w-0">
                <p className="text-sm text-slate-700">{item.message}</p>
                <p className="text-xs text-slate-400 mt-0.5">{item.time}</p>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
