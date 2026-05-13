import { useEffect, useMemo, useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import {
  ArrowLeft, Upload, Users, Trophy, Send, Play, FileText, Loader2,
  Plus, Trash2, X, Sliders,
} from 'lucide-react';
import { useToast } from '../../contexts/ToastContext';
import StatusBadge from '../../components/StatusBadge';
import { api, formatInviteEmailSummary } from '../../lib/api';
import ScoreBadge from '../../components/ScoreBadge';

const DEFAULT_RUBRIC = [
  { label: 'Relevance', weight: 0.34, description: 'How well the answer addresses the question being asked.' },
  { label: 'Accuracy', weight: 0.33, description: 'Whether the technical or factual content is correct.' },
  { label: 'Completeness', weight: 0.33, description: 'Whether the answer covers the full scope of the question.' },
];

export default function JobDetail() {
  const { jobId } = useParams();
  const { addToast } = useToast();
  const [job, setJob] = useState(null);
  const [candidates, setCandidates] = useState([]);
  const [loading, setLoading] = useState(true);
  const [scoring, setScoring] = useState(false);
  const [showScoringDialog, setShowScoringDialog] = useState(false);
  const [rubric, setRubric] = useState(DEFAULT_RUBRIC);
  const [systemPrompt, setSystemPrompt] = useState('');
  const [extraInstructions, setExtraInstructions] = useState('');

  const totalWeight = useMemo(
    () => rubric.reduce((sum, c) => sum + (Number(c.weight) || 0), 0),
    [rubric]
  );

  // Hooks must run unconditionally on every render — keep this above the
  // early `if (!job)` / `if (loading)` returns below.
  const isUsingDefault = useMemo(() => {
    if (systemPrompt.trim() || extraInstructions.trim()) return false;
    if (rubric.length !== DEFAULT_RUBRIC.length) return false;
    return rubric.every((r, i) =>
      r.label === DEFAULT_RUBRIC[i].label
      && Number(r.weight) === DEFAULT_RUBRIC[i].weight
      && (r.description || '') === DEFAULT_RUBRIC[i].description
    );
  }, [rubric, systemPrompt, extraInstructions]);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const [jobData, candidatesData] = await Promise.all([
          api.getJob(jobId),
          api.listJobCandidates(jobId),
        ]);
        if (!active) return;
        setJob(jobData);
        setCandidates(candidatesData);
      } catch (err) {
        addToast(`Failed to load job: ${err.message}`, 'error');
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, [jobId, addToast]);

  const handleSendInvites = async () => {
    const pending = candidates.filter((c) => c.status === 'invited' || c.status === 'created');
    if (pending.length === 0) {
      addToast('No pending candidates to invite.', 'info');
      return;
    }
    try {
      const responses = await Promise.all(
        pending.map((c) =>
          api.inviteExistingCandidate(jobId, c.candidate_id, {
            full_name: c.full_name,
            email: c.email || null,
            link_expires_minutes: 48 * 60,
          })
        )
      );
      const emailNote = formatInviteEmailSummary(responses);
      const toastKind = emailNote.includes('No email sent') ? 'warning' : 'success';
      addToast(`Invite links created (${pending.length}).${emailNote}`, toastKind);
    } catch (e) {
      addToast(`Failed sending invites: ${e.message}`, 'error');
    }
  };

  const updateRubricRow = (idx, patch) =>
    setRubric((rows) => rows.map((r, i) => (i === idx ? { ...r, ...patch } : r)));

  const addRubricRow = () =>
    setRubric((rows) => [...rows, { label: '', weight: 0, description: '' }]);

  const removeRubricRow = (idx) =>
    setRubric((rows) => rows.filter((_, i) => i !== idx));

  const resetScoringConfig = () => {
    setRubric(DEFAULT_RUBRIC);
    setSystemPrompt('');
    setExtraInstructions('');
  };

  const runScoring = async () => {
    if (scoring) return;

    const usable = rubric
      .map((r) => ({
        label: String(r.label || '').trim(),
        weight: Number(r.weight) || 0,
        description: String(r.description || '').trim(),
      }))
      .filter((r) => r.label);

    if (rubric.length > 0 && usable.length === 0 && !isUsingDefault) {
      addToast('Add at least one rubric criterion (or click "Use defaults").', 'warning');
      return;
    }

    const payload = {};
    if (!isUsingDefault) {
      payload.rubric = usable;
      if (systemPrompt.trim()) payload.system_prompt = systemPrompt.trim();
      if (extraInstructions.trim()) payload.extra_instructions = extraInstructions.trim();
    }

    setShowScoringDialog(false);

    try {
      setScoring(true);
      addToast(
        isUsingDefault
          ? 'Scoring with the default rubric…'
          : 'Scoring with your custom rubric…',
        'info'
      );
      const result = await api.scoreJobCandidates(jobId, payload);
      const scored = result.scored_count ?? 0;
      const total = result.total_eligible ?? 0;
      const errored = (result.results || []).filter((r) => r.status === 'error').length;
      if (scored === 0 && total === 0) {
        addToast('No candidates with submitted answers to score yet.', 'info');
      } else if (errored > 0) {
        addToast(
          `Scored ${scored}/${total} candidate(s); ${errored} errored — check backend logs.`,
          'warning'
        );
      } else {
        addToast(`Scored ${scored} candidate(s).`, 'success');
      }
      const fresh = await api.listJobCandidates(jobId);
      setCandidates(fresh);
    } catch (e) {
      addToast(`Scoring failed: ${e.message}`, 'error');
    } finally {
      setScoring(false);
    }
  };

  if (loading) return <p className="text-sm text-slate-500">Loading job...</p>;

  if (!job) {
    return (
      <div className="text-center py-20">
        <h2 className="text-xl font-bold text-slate-900">Job not found</h2>
        <Link to="/dashboard/jobs" className="text-primary-600 text-sm mt-2 inline-block">Back to Jobs</Link>
      </div>
    );
  }

  return (
    <div>
      <Link to="/dashboard/jobs" className="inline-flex items-center gap-1.5 text-sm text-slate-500 hover:text-slate-700 mb-6">
        <ArrowLeft className="w-4 h-4" /> Back to Jobs
      </Link>

      <div className="flex items-start justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">{job.title}</h1>
          <p className="text-sm text-slate-500 mt-1">Created {new Date(job.created_at).toLocaleDateString()}</p>
        </div>
      </div>

      {/* Action Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
        <Link
          to={`/dashboard/jobs/${jobId}/upload`}
          className="flex items-center gap-3 p-4 bg-white rounded-xl border border-slate-200 hover:border-primary-300 hover:shadow-md transition-all group"
        >
          <div className="w-10 h-10 rounded-xl bg-primary-50 flex items-center justify-center group-hover:bg-primary-100">
            <Upload className="w-5 h-5 text-primary-600" />
          </div>
          <div>
            <p className="text-sm font-semibold text-slate-900">Upload CVs</p>
            <p className="text-xs text-slate-500">Add candidate resumes</p>
          </div>
        </Link>
        <Link
          to={`/dashboard/jobs/${jobId}/candidates`}
          className="flex items-center gap-3 p-4 bg-white rounded-xl border border-slate-200 hover:border-primary-300 hover:shadow-md transition-all group"
        >
          <div className="w-10 h-10 rounded-xl bg-green-50 flex items-center justify-center group-hover:bg-green-100">
            <Users className="w-5 h-5 text-green-600" />
          </div>
          <div>
            <p className="text-sm font-semibold text-slate-900">Candidates</p>
            <p className="text-xs text-slate-500">{candidates.length} total</p>
          </div>
        </Link>
        <button
          onClick={handleSendInvites}
          className="flex items-center gap-3 p-4 bg-white rounded-xl border border-slate-200 hover:border-amber-300 hover:shadow-md transition-all group text-left"
        >
          <div className="w-10 h-10 rounded-xl bg-amber-50 flex items-center justify-center group-hover:bg-amber-100">
            <Send className="w-5 h-5 text-amber-600" />
          </div>
          <div>
            <p className="text-sm font-semibold text-slate-900">Send Invites</p>
            <p className="text-xs text-slate-500">Email candidates</p>
          </div>
        </button>
        <Link
          to={`/dashboard/jobs/${jobId}/shortlist`}
          className="flex items-center gap-3 p-4 bg-white rounded-xl border border-slate-200 hover:border-purple-300 hover:shadow-md transition-all group"
        >
          <div className="w-10 h-10 rounded-xl bg-purple-50 flex items-center justify-center group-hover:bg-purple-100">
            <Trophy className="w-5 h-5 text-purple-600" />
          </div>
          <div>
            <p className="text-sm font-semibold text-slate-900">Shortlist</p>
            <p className="text-xs text-slate-500">Ranked candidates</p>
          </div>
        </Link>
      </div>

      {/* Job Description */}
      <div className="bg-white rounded-xl border border-slate-200 p-6 mb-6">
        <div className="flex items-center gap-2 mb-3">
          <FileText className="w-5 h-5 text-slate-400" />
          <h2 className="font-semibold text-slate-900">Job Description</h2>
        </div>
        <p className="text-sm text-slate-600 leading-relaxed whitespace-pre-wrap">{job.description || 'No description provided.'}</p>
      </div>

      {/* Scoring Config Dialog */}
      {showScoringDialog && (
        <div
          className="fixed inset-0 z-40 bg-slate-900/50 flex items-start justify-center p-4 overflow-y-auto"
          onClick={() => setShowScoringDialog(false)}
        >
          <div
            className="bg-white rounded-xl shadow-xl w-full max-w-2xl my-8"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between px-5 py-4 border-b border-slate-200">
              <div className="flex items-center gap-2">
                <Sliders className="w-5 h-5 text-slate-400" />
                <h3 className="text-base font-semibold text-slate-900">Scoring configuration</h3>
              </div>
              <button
                onClick={() => setShowScoringDialog(false)}
                className="p-1 rounded-md text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                aria-label="Close"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="px-5 py-5 space-y-5 max-h-[70vh] overflow-y-auto">
              <p className="text-xs text-slate-500">
                Customize the rubric and prompts used by the LLM judge. Leave the defaults
                untouched to score with relevance / accuracy / completeness (weights ~33% each).
                Weights are renormalised on the server, so they don&apos;t need to add up to 1 exactly.
              </p>

              <div>
                <div className="flex items-center justify-between mb-2">
                  <label className="text-sm font-medium text-slate-700">Rubric criteria</label>
                  <span
                    className={`text-xs ${
                      Math.abs(totalWeight - 1) < 0.01
                        ? 'text-slate-400'
                        : 'text-amber-600'
                    }`}
                  >
                    Sum: {totalWeight.toFixed(2)} {Math.abs(totalWeight - 1) < 0.01 ? '' : '(will be normalised)'}
                  </span>
                </div>
                <div className="space-y-2">
                  {rubric.map((row, idx) => (
                    <div
                      key={idx}
                      className="grid grid-cols-12 gap-2 items-start bg-slate-50 border border-slate-200 rounded-lg p-2"
                    >
                      <input
                        type="text"
                        placeholder="Label (e.g. Technical Depth)"
                        value={row.label}
                        onChange={(e) => updateRubricRow(idx, { label: e.target.value })}
                        className="col-span-4 px-2 py-1.5 text-sm border border-slate-200 rounded-md bg-white focus:ring-2 focus:ring-primary-200 focus:border-primary-400 outline-none"
                      />
                      <input
                        type="number"
                        step="0.01"
                        min="0"
                        max="1"
                        placeholder="Weight"
                        value={row.weight}
                        onChange={(e) => updateRubricRow(idx, { weight: e.target.value })}
                        className="col-span-2 px-2 py-1.5 text-sm border border-slate-200 rounded-md bg-white focus:ring-2 focus:ring-primary-200 focus:border-primary-400 outline-none"
                      />
                      <input
                        type="text"
                        placeholder="Description (optional)"
                        value={row.description}
                        onChange={(e) => updateRubricRow(idx, { description: e.target.value })}
                        className="col-span-5 px-2 py-1.5 text-sm border border-slate-200 rounded-md bg-white focus:ring-2 focus:ring-primary-200 focus:border-primary-400 outline-none"
                      />
                      <button
                        type="button"
                        onClick={() => removeRubricRow(idx)}
                        className="col-span-1 inline-flex items-center justify-center h-8 rounded-md text-slate-400 hover:bg-red-50 hover:text-red-600"
                        aria-label="Remove criterion"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  ))}
                </div>
                <button
                  type="button"
                  onClick={addRubricRow}
                  className="mt-2 inline-flex items-center gap-1.5 text-xs font-medium text-primary-600 hover:text-primary-700"
                >
                  <Plus className="w-3.5 h-3.5" /> Add criterion
                </button>
              </div>

              <div>
                <label className="text-sm font-medium text-slate-700 block mb-1.5">
                  System prompt <span className="text-slate-400 font-normal">(optional)</span>
                </label>
                <textarea
                  rows={2}
                  placeholder="Defaults to: 'You evaluate interview answers using the rubric below…'"
                  value={systemPrompt}
                  onChange={(e) => setSystemPrompt(e.target.value)}
                  className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:ring-2 focus:ring-primary-200 focus:border-primary-400 outline-none resize-y"
                />
              </div>

              <div>
                <label className="text-sm font-medium text-slate-700 block mb-1.5">
                  Extra instructions <span className="text-slate-400 font-normal">(optional)</span>
                </label>
                <textarea
                  rows={3}
                  placeholder="e.g. Be lenient with junior candidates. Reward concrete examples over generic claims."
                  value={extraInstructions}
                  onChange={(e) => setExtraInstructions(e.target.value)}
                  className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:ring-2 focus:ring-primary-200 focus:border-primary-400 outline-none resize-y"
                />
              </div>
            </div>

            <div className="flex items-center justify-between gap-2 px-5 py-3 border-t border-slate-200 bg-slate-50 rounded-b-xl">
              <button
                type="button"
                onClick={resetScoringConfig}
                className="text-xs font-medium text-slate-500 hover:text-slate-700"
              >
                Reset to defaults
              </button>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setShowScoringDialog(false)}
                  className="px-3 py-1.5 text-sm font-medium border border-slate-200 rounded-lg hover:bg-white"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  onClick={runScoring}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 text-sm font-semibold bg-primary-600 text-white rounded-lg hover:bg-primary-700"
                >
                  <Play className="w-3.5 h-3.5" />
                  {isUsingDefault ? 'Run with defaults' : 'Run scoring'}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Recent Candidates */}
      <div className="bg-white rounded-xl border border-slate-200 p-6">
        <div className="flex items-center justify-between mb-4">
          <h2 className="font-semibold text-slate-900">Candidates</h2>
          <div className="flex items-center gap-2">
            <button
              onClick={() => setShowScoringDialog(true)}
              disabled={scoring}
              className="text-xs px-3 py-1.5 bg-primary-50 text-primary-600 font-medium rounded-lg hover:bg-primary-100 transition-colors disabled:opacity-60 disabled:cursor-not-allowed inline-flex items-center"
            >
              {scoring ? (
                <Loader2 className="w-3 h-3 inline mr-1 animate-spin" />
              ) : (
                <Play className="w-3 h-3 inline mr-1" />
              )}
              {scoring ? 'Scoring…' : 'Trigger Scoring'}
            </button>
          </div>
        </div>
        {candidates.length === 0 ? (
          <p className="text-sm text-slate-400 py-6 text-center">No candidates yet. Upload CVs to get started.</p>
        ) : (
          <div className="divide-y divide-slate-100">
            {candidates.map(c => (
              <Link
                key={c.candidate_id}
                to={`/dashboard/candidates/${c.candidate_id}`}
                className="flex items-center justify-between py-3 hover:bg-slate-50 -mx-2 px-2 rounded-lg transition-colors"
              >
                <div className="flex items-center gap-3">
                  <div className="w-9 h-9 rounded-full bg-gradient-to-br from-primary-400 to-blue-500 flex items-center justify-center text-white text-sm font-bold">
                    {c.full_name.charAt(0)}
                  </div>
                  <div>
                    <p className="text-sm font-medium text-slate-900">{c.full_name}</p>
                    <p className="text-xs text-slate-400">{c.email}</p>
                  </div>
                </div>
                <div className="flex items-center gap-3">
                  <ScoreBadge score={c.totalscore} size="sm" />
                  <StatusBadge status={c.status} />
                </div>
              </Link>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
