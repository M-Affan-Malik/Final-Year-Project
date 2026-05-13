import { useEffect, useMemo, useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import { ArrowLeft, User, AlertTriangle, MessageSquare, Award, Eye } from 'lucide-react';
import ScoreBadge from '../../components/ScoreBadge';
import StatusBadge from '../../components/StatusBadge';
import { api } from '../../lib/api';
import { useToast } from '../../contexts/ToastContext';

export default function CandidateReport() {
  const { candidateId } = useParams();
  const { addToast } = useToast();
  const [candidate, setCandidate] = useState(null);
  const [loadError, setLoadError] = useState(null);
  const [answers, setAnswers] = useState([]);
  const [cheatLogs, setCheatLogs] = useState([]);
  const questions = answers.map((a) => ({
    id: a.questionid,
    candidateid: candidateId,
    questiontext: a.questiontext,
    category: a.category || 'custom',
    orderno: a.orderno,
  }));

  useEffect(() => {
    let active = true;
    (async () => {
      // Candidate is required — failure here means the page can't render.
      try {
        const cand = await api.getCandidate(candidateId);
        if (!active) return;
        setCandidate(cand);
      } catch (e) {
        if (!active) return;
        setLoadError(e.message || 'Failed to load candidate');
        addToast(`Failed to load candidate: ${e.message}`, 'error');
        return;
      }

      // Answers and cheat logs are optional — degrade gracefully if they fail
      // (e.g. a fresh candidate before the cheat_logs table has any rows).
      const [answersResult, cheatResult] = await Promise.allSettled([
        api.getCandidateAnswers(candidateId),
        api.getCandidateCheatLogs(candidateId),
      ]);
      if (!active) return;

      if (answersResult.status === 'fulfilled') {
        setAnswers(
          answersResult.value.map((a) => ({
            id: a.answer_id,
            candidateid: candidateId,
            questionid: a.question_id,
            questiontext: a.prompt,
            orderno: a.order_index,
            category: a.type || 'custom',
            transcript: a.response_text || '',
            score_json: a.score_json,
            createdat: a.submitted_at || a.started_at,
            response_audio_s3_key: a.response_audio_s3_key,
            response_video_s3_key: a.response_video_s3_key,
          }))
        );
      } else {
        addToast(`Could not load answers: ${answersResult.reason?.message || 'unknown error'}`, 'warning');
      }

      if (cheatResult.status === 'fulfilled') {
        setCheatLogs(
          cheatResult.value.map((l) => ({
            id: l.cheat_log_id,
            candidateid: candidateId,
            eventtype: l.event_type,
            timestamp: l.created_at,
            metadata: l.meta,
          }))
        );
      } else {
        addToast(`Could not load cheat logs: ${cheatResult.reason?.message || 'unknown error'}`, 'warning');
      }
    })();
    return () => {
      active = false;
    };
  }, [candidateId, addToast]);

  // Hooks must run on every render — call useMemo BEFORE the early returns.
  const overallScore = candidate?.interview_score?.overall?.score;
  const avgScore = useMemo(
    () => (typeof overallScore === 'number' ? overallScore : null),
    [overallScore]
  );

  if (loadError) {
    return (
      <div className="text-center py-20">
        <h2 className="text-xl font-bold text-slate-900">Could not load candidate</h2>
        <p className="text-sm text-slate-500 mt-2 max-w-md mx-auto break-words">{loadError}</p>
        <Link to="/dashboard/jobs" className="text-primary-600 text-sm mt-4 inline-block">Back to Jobs</Link>
      </div>
    );
  }

  if (!candidate) {
    return (
      <div className="text-center py-20">
        <p className="text-sm text-slate-500">Loading candidate…</p>
      </div>
    );
  }

  return (
    <div>
      <Link to={`/dashboard/jobs/${candidate.job_id}/candidates`} className="inline-flex items-center gap-1.5 text-sm text-slate-500 hover:text-slate-700 mb-6">
        <ArrowLeft className="w-4 h-4" /> Back to Candidates
      </Link>

      {/* Header */}
      <div className="bg-white rounded-xl border border-slate-200 p-6 mb-6">
        <div className="flex items-start justify-between">
          <div className="flex items-center gap-4">
            <div className="w-14 h-14 rounded-full bg-gradient-to-br from-primary-400 to-blue-500 flex items-center justify-center text-white text-xl font-bold">
              {(candidate.full_name || '?').charAt(0)}
            </div>
            <div>
              <h1 className="text-xl font-bold text-slate-900">{candidate.full_name || 'Unnamed candidate'}</h1>
              <p className="text-sm text-slate-500">{candidate.email || 'No email on file'}</p>
              <div className="flex items-center gap-2 mt-2">
                <StatusBadge status={candidate.status} />
                {cheatLogs.length > 0 && (
                  <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-semibold bg-red-50 text-red-700 ring-1 ring-inset ring-red-200">
                    <AlertTriangle className="w-3 h-3" /> {cheatLogs.length} cheat flag{cheatLogs.length > 1 ? 's' : ''}
                  </span>
                )}
              </div>
            </div>
          </div>
          <div className="text-right">
            <p className="text-xs text-slate-400 mb-1">Overall Score</p>
            <ScoreBadge score={avgScore} size="lg" />
          </div>
        </div>
      </div>

      {/* Score Summary */}
      {answers.length > 0 && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 mb-6">
          <div className="bg-white rounded-xl border border-slate-200 p-4 text-center">
            <p className="text-2xl font-bold text-slate-900">{questions.length}</p>
            <p className="text-xs text-slate-500 mt-0.5">Questions</p>
          </div>
          <div className="bg-white rounded-xl border border-slate-200 p-4 text-center">
            <p className="text-2xl font-bold text-slate-900">{answers.length}</p>
            <p className="text-xs text-slate-500 mt-0.5">Answered</p>
          </div>
          <div className="bg-white rounded-xl border border-slate-200 p-4 text-center">
            <p className="text-2xl font-bold text-green-600">{avgScore?.toFixed(1) || 'N/A'}</p>
            <p className="text-xs text-slate-500 mt-0.5">Avg Score</p>
          </div>
          <div className="bg-white rounded-xl border border-slate-200 p-4 text-center">
            <p className="text-2xl font-bold text-slate-900">N/A</p>
            <p className="text-xs text-slate-500 mt-0.5">Best Score</p>
          </div>
        </div>
      )}

      {/* Per-Question Breakdown */}
      <div className="space-y-4 mb-6">
        <h2 className="text-lg font-bold text-slate-900 flex items-center gap-2">
          <MessageSquare className="w-5 h-5 text-slate-400" /> Question-by-Question Evaluation
        </h2>
        {answers.length === 0 && (
          <div className="bg-white rounded-xl border border-dashed border-slate-300 p-8 text-center">
            <MessageSquare className="w-7 h-7 text-slate-300 mx-auto mb-2" />
            <p className="text-sm font-medium text-slate-600">
              {candidate.status === 'completed'
                ? 'Interview submitted but no answers were recorded.'
                : 'This candidate has not completed the interview yet.'}
            </p>
            <p className="text-xs text-slate-400 mt-1">
              Answers and AI scoring will appear here once the candidate finishes their session.
            </p>
          </div>
        )}
        {questions.map(q => {
          const answer = answers.find(a => a.questionid === q.id);
          return (
            <div key={q.id} className="bg-white rounded-xl border border-slate-200 p-5">
              <div className="flex items-start justify-between mb-3">
                <div className="flex-1">
                  <div className="flex items-center gap-2 mb-1">
                    <span className="text-xs font-semibold text-slate-400">Q{q.orderno}</span>
                    <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${
                      q.category === 'technical' ? 'bg-blue-50 text-blue-700' : 'bg-purple-50 text-purple-700'
                    }`}>
                      {q.category}
                    </span>
                  </div>
                  <p className="text-sm font-medium text-slate-900">{q.questiontext}</p>
                </div>
                {answer && (
                  <ScoreBadge
                    score={typeof answer.score_json?.score === 'number' ? answer.score_json.score : null}
                    size="md"
                  />
                )}
              </div>

              {answer ? (
                <div className="space-y-3 mt-4 pt-4 border-t border-slate-100">
                  <div>
                    <p className="text-xs font-semibold text-slate-400 mb-1 flex items-center gap-1">
                      <User className="w-3 h-3" /> TRANSCRIPT
                    </p>
                    <p className="text-sm text-slate-600 leading-relaxed bg-slate-50 rounded-lg p-3">{answer.transcript}</p>
                  </div>
                  <div>
                    <p className="text-xs font-semibold text-slate-400 mb-1 flex items-center gap-1">
                      <Award className="w-3 h-3" /> AI FEEDBACK
                    </p>
                    <p className="text-sm text-slate-600 leading-relaxed bg-green-50 rounded-lg p-3 border border-green-100">
                      {answer.score_json?.feedback ||
                        (typeof answer.score_json === 'object' && answer.score_json
                          ? `Relevance ${answer.score_json.relevance ?? '—'} · Accuracy ${answer.score_json.accuracy ?? '—'} · Completeness ${answer.score_json.completeness ?? '—'}`
                          : 'No AI feedback yet.')}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <button className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium border border-slate-200 rounded-lg hover:bg-slate-50 transition-colors">
                      <Eye className="w-3 h-3" /> Watch Video
                    </button>
                  </div>
                </div>
              ) : (
                <p className="text-sm text-slate-400 italic mt-2">No answer recorded</p>
              )}
            </div>
          );
        })}
      </div>

      {/* Anti-Cheat Logs */}
      {cheatLogs.length > 0 && (
        <div className="bg-white rounded-xl border border-red-200 p-6">
          <h2 className="text-lg font-bold text-slate-900 flex items-center gap-2 mb-4">
            <AlertTriangle className="w-5 h-5 text-red-500" /> Anti-Cheat Log
          </h2>
          <div className="space-y-2">
            {cheatLogs.map(log => (
              <div key={log.id} className="flex items-center gap-3 p-3 bg-red-50 rounded-lg">
                <div className="w-2 h-2 rounded-full bg-red-500 flex-shrink-0" />
                <div className="flex-1">
                  <p className="text-sm font-medium text-red-900">{log.eventtype}</p>
                  <p className="text-xs text-red-600">{new Date(log.timestamp).toLocaleString()}</p>
                </div>
                {log.metadata && (
                  <code className="text-xs text-red-700 bg-red-100 px-2 py-0.5 rounded">
                    {JSON.stringify(log.metadata)}
                  </code>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
