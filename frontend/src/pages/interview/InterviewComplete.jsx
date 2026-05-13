import { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { CheckCircle, Bot, RotateCcw } from 'lucide-react';
import { api } from '../../lib/api';

export default function InterviewComplete() {
  const { token } = useParams();
  const navigate = useNavigate();
  const [attemptsUsed, setAttemptsUsed] = useState(0);
  const [maxAttempts, setMaxAttempts] = useState(3);
  const [canRetry, setCanRetry] = useState(false);

  useEffect(() => {
    if (!token) return;
    (async () => {
      try {
        const session = await api.candidateSession(token);
        const iv = session.interview || {};
        setAttemptsUsed(iv.attempts_used || 0);
        setMaxAttempts(iv.max_attempts || 3);
        setCanRetry((iv.attempts_remaining || 0) > 0);
      } catch {
        // Token may be expired; that's fine on the completion page.
      }
    })();
  }, [token]);

  const remaining = maxAttempts - attemptsUsed;

  return (
    <div className="min-h-screen bg-slate-50 flex items-center justify-center px-6">
      <div className="max-w-md text-center">
        <div className="w-20 h-20 rounded-full bg-green-100 flex items-center justify-center mx-auto mb-6">
          <CheckCircle className="w-10 h-10 text-green-600" />
        </div>
        <h1 className="text-2xl font-bold text-slate-900 mb-3">Interview Complete!</h1>
        <p className="text-sm text-slate-500 leading-relaxed mb-8">
          Thank you for completing your interview. Your responses have been submitted successfully and will be evaluated by our AI system.
        </p>

        <div className="bg-white rounded-xl border border-slate-200 p-6 text-left space-y-4 mb-8">
          <h3 className="text-sm font-semibold text-slate-900">What happens next?</h3>
          <div className="space-y-3">
            <div className="flex items-start gap-3">
              <div className="w-6 h-6 rounded-full bg-primary-100 flex items-center justify-center flex-shrink-0 mt-0.5">
                <span className="text-xs font-bold text-primary-600">1</span>
              </div>
              <p className="text-sm text-slate-600">Your video responses will be transcribed using AI speech recognition.</p>
            </div>
            <div className="flex items-start gap-3">
              <div className="w-6 h-6 rounded-full bg-primary-100 flex items-center justify-center flex-shrink-0 mt-0.5">
                <span className="text-xs font-bold text-primary-600">2</span>
              </div>
              <p className="text-sm text-slate-600">Each answer will be evaluated against objective scoring criteria.</p>
            </div>
            <div className="flex items-start gap-3">
              <div className="w-6 h-6 rounded-full bg-primary-100 flex items-center justify-center flex-shrink-0 mt-0.5">
                <span className="text-xs font-bold text-primary-600">3</span>
              </div>
              <p className="text-sm text-slate-600">The recruiter will review your results and may contact you for next steps.</p>
            </div>
          </div>
        </div>

        {/* Retry section */}
        {canRetry && (
          <div className="bg-blue-50 border border-blue-200 rounded-xl p-4 mb-6">
            <div className="flex items-center gap-2 mb-2">
              <RotateCcw className="w-4 h-4 text-blue-600" />
              <span className="text-sm font-semibold text-blue-900">
                {remaining} attempt{remaining !== 1 ? 's' : ''} remaining
              </span>
            </div>
            <p className="text-xs text-blue-700 mb-3">
              Not satisfied with your performance? You can retake the interview with a fresh set of questions.
              Your best score will be considered.
            </p>
            <button
              onClick={() => {
                sessionStorage.removeItem(`interview_start_${token}`);
                navigate(`/interview/${token}`);
              }}
              className="w-full py-2.5 bg-blue-600 text-white font-semibold rounded-lg hover:bg-blue-700 transition-colors text-sm"
            >
              Retake Interview (Attempt {attemptsUsed + 1} of {maxAttempts})
            </button>
          </div>
        )}

        {!canRetry && (
          <div className="bg-slate-50 border border-slate-200 rounded-xl p-4 mb-6">
            <p className="text-xs text-slate-500">
              You have used all {maxAttempts} interview attempts. Your best performance will be reviewed by the recruiter.
            </p>
          </div>
        )}

        <div className="flex items-center justify-center gap-2 text-slate-400 text-sm">
          <Bot className="w-4 h-4" />
          <span>Powered by AI Interviewer</span>
        </div>
      </div>
    </div>
  );
}
