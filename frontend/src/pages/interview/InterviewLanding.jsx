import { useState, useEffect } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import { Bot, Clock, Video, Shield, AlertTriangle, RotateCcw } from 'lucide-react';
import { api } from '../../lib/api';

export default function InterviewLanding() {
  const { token } = useParams();
  const navigate = useNavigate();
  const [status, setStatus] = useState('loading');
  const [questionCount, setQuestionCount] = useState(0);
  const [attemptsUsed, setAttemptsUsed] = useState(0);
  const [maxAttempts, setMaxAttempts] = useState(3);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const session = await api.candidateSession(token);
        if (!active) return;
        const iv = session.interview || {};
        setAttemptsUsed(iv.attempts_used || 0);
        setMaxAttempts(iv.max_attempts || 3);
        if (iv.can_start === false && iv.attempts_remaining <= 0) {
          setStatus('no_attempts');
          return;
        }
        setQuestionCount(session.questions?.length || 0);
        setStatus('valid');
      } catch {
        if (!active) return;
        setStatus('expired');
      }
    })();
    return () => {
      active = false;
    };
  }, [token]);

  if (status === 'loading') {
    return (
      <div className="min-h-screen bg-slate-50 flex items-center justify-center">
        <div className="text-center">
          <div className="w-12 h-12 border-4 border-primary-500 border-t-transparent rounded-full animate-spin mx-auto mb-4" />
          <p className="text-sm text-slate-500">Validating your interview link...</p>
        </div>
      </div>
    );
  }

  if (status === 'no_attempts') {
    return (
      <div className="min-h-screen bg-slate-50 flex items-center justify-center px-6">
        <div className="max-w-md text-center">
          <div className="w-16 h-16 rounded-2xl bg-amber-50 flex items-center justify-center mx-auto mb-6">
            <AlertTriangle className="w-8 h-8 text-amber-600" />
          </div>
          <h1 className="text-2xl font-bold text-slate-900 mb-2">No attempts left</h1>
          <p className="text-sm text-slate-500 mb-6">
            You have already used the maximum number of interview attempts for this invitation. Contact your recruiter if you need help.
          </p>
        </div>
      </div>
    );
  }

  if (status === 'expired') {
    return (
      <div className="min-h-screen bg-slate-50 flex items-center justify-center px-6">
        <div className="max-w-md text-center">
          <div className="w-16 h-16 rounded-2xl bg-red-50 flex items-center justify-center mx-auto mb-6">
            <AlertTriangle className="w-8 h-8 text-red-500" />
          </div>
          <h1 className="text-2xl font-bold text-slate-900 mb-2">Link Expired or Invalid</h1>
          <p className="text-sm text-slate-500 mb-6">
            This interview link has either expired or is no longer valid. Interview links are active for 48 hours after being sent.
          </p>
          <p className="text-sm text-slate-400">
            Please contact your recruiter for a new interview invitation.
          </p>
        </div>
      </div>
    );
  }

  const remaining = maxAttempts - attemptsUsed;
  const isRetry = attemptsUsed > 0;

  return (
    <div className="min-h-screen bg-slate-50 flex items-center justify-center px-6">
      <div className="max-w-lg w-full">
        <div className="text-center mb-8">
          <div className="w-16 h-16 rounded-2xl bg-primary-600 flex items-center justify-center mx-auto mb-6">
            <Bot className="w-9 h-9 text-white" />
          </div>
          <h1 className="text-2xl font-bold text-slate-900 mb-2">
            {isRetry ? 'Retake Your AI Interview' : 'Welcome to Your AI Interview'}
          </h1>
          <p className="text-sm text-slate-500">
            {isRetry
              ? 'You can retake the interview with a fresh set of questions. Review the instructions below before starting.'
              : 'You have been invited to complete an AI-powered interview. Please review the instructions below before starting.'}
          </p>
        </div>

        {/* Attempt tracker */}
        <div className="bg-white rounded-xl border border-slate-200 p-4 mb-4">
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm font-medium text-slate-700">Attempts</span>
            <span className="text-sm font-semibold text-slate-900">{attemptsUsed} / {maxAttempts} used</span>
          </div>
          <div className="w-full bg-slate-100 rounded-full h-2">
            <div
              className={`h-2 rounded-full transition-all ${
                remaining <= 1 ? 'bg-amber-500' : 'bg-primary-500'
              }`}
              style={{ width: `${(attemptsUsed / maxAttempts) * 100}%` }}
            />
          </div>
          <p className="text-xs text-slate-400 mt-1.5">
            {remaining} attempt{remaining !== 1 ? 's' : ''} remaining.
            {remaining === 1 && ' This is your last chance!'}
            {isRetry && ' A new set of questions will be generated.'}
          </p>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-6 space-y-5 mb-6">
          <div className="flex items-start gap-3">
            <div className="w-9 h-9 rounded-lg bg-blue-50 flex items-center justify-center flex-shrink-0">
              <Video className="w-5 h-5 text-blue-600" />
            </div>
            <div>
              <h3 className="text-sm font-semibold text-slate-900">Camera & Microphone Required</h3>
              <p className="text-xs text-slate-500 mt-0.5">You will need to allow access to your camera and microphone. Your video responses will be recorded.</p>
            </div>
          </div>
          <div className="flex items-start gap-3">
            <div className="w-9 h-9 rounded-lg bg-amber-50 flex items-center justify-center flex-shrink-0">
              <Clock className="w-5 h-5 text-amber-600" />
            </div>
            <div>
              <h3 className="text-sm font-semibold text-slate-900">{questionCount || 'Personalized'} Questions</h3>
              <p className="text-xs text-slate-500 mt-0.5">
                {isRetry
                  ? 'A fresh set of personalized questions will be generated when you start. Each question will be read aloud by the AI.'
                  : 'The interview consists of personalized questions. Each question will be read aloud by the AI. Take your time to answer.'}
              </p>
            </div>
          </div>
          <div className="flex items-start gap-3">
            <div className="w-9 h-9 rounded-lg bg-purple-50 flex items-center justify-center flex-shrink-0">
              <RotateCcw className="w-5 h-5 text-purple-600" />
            </div>
            <div>
              <h3 className="text-sm font-semibold text-slate-900">Attempt Is Counted on Start</h3>
              <p className="text-xs text-slate-500 mt-0.5">
                Clicking "Start Interview" uses one attempt. Make sure you are ready before proceeding.
              </p>
            </div>
          </div>
          <div className="flex items-start gap-3">
            <div className="w-9 h-9 rounded-lg bg-red-50 flex items-center justify-center flex-shrink-0">
              <Shield className="w-5 h-5 text-red-600" />
            </div>
            <div>
              <h3 className="text-sm font-semibold text-slate-900">Stay on This Tab</h3>
              <p className="text-xs text-slate-500 mt-0.5">Tab switching and window minimization will be monitored. Please stay focused on the interview screen throughout.</p>
            </div>
          </div>
        </div>

        <button
          onClick={() => navigate(`/interview/${token}/setup`)}
          className="w-full py-3 bg-primary-600 text-white font-semibold rounded-xl hover:bg-primary-700 transition-colors text-sm"
        >
          {isRetry ? `Start Attempt ${attemptsUsed + 1} of ${maxAttempts}` : 'Continue to Device Setup'}
        </button>
      </div>
    </div>
  );
}
