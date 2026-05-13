import { useState, useEffect, useRef, useCallback } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { MicOff, AlertTriangle, Bot } from 'lucide-react';
import { api } from '../../lib/api';

const PHASES = { READING: 'reading', RECORDING: 'recording', FINAL_UPLOAD: 'final_upload' };

export default function InterviewSession() {
  const { token } = useParams();
  const navigate = useNavigate();
  const videoRef = useRef(null);
  const mediaRecorderRef = useRef(null);
  const streamRef = useRef(null);
  const chunksRef = useRef([]);
  const questionsRef = useRef([]);
  const currentQRef = useRef(0);
  const recordingsRef = useRef([]);

  const [currentQ, setCurrentQ] = useState(0);
  const [phase, setPhase] = useState(PHASES.READING);
  const [timeLeft, setTimeLeft] = useState(0);
  const [cheatCount, setCheatCount] = useState(0);
  const [isRecording, setIsRecording] = useState(false);
  const [questions, setQuestions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [blocked, setBlocked] = useState(false);
  const [uploadError, setUploadError] = useState(null);
  const [isUploading, setIsUploading] = useState(false);

  useEffect(() => {
    questionsRef.current = questions;
  }, [questions]);
  useEffect(() => {
    currentQRef.current = currentQ;
  }, [currentQ]);

  useEffect(() => {
    async function setup() {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: true });
        streamRef.current = stream;
        if (videoRef.current) videoRef.current.srcObject = stream;
      } catch {
        // Device check should have caught this
      }
    }
    async function loadSession() {
      try {
        // Require explicit "Start Interview" in this browser tab.
        const gate = sessionStorage.getItem(`interview_start_${token}`);
        if (!gate) {
          navigate(`/interview/${token}/setup`, { replace: true });
          return;
        }
        const session = await api.candidateSession(token);
        // Block only if there are no attempts left AND no questions for the current attempt.
        // During an active attempt, can_start is false (status='in_progress') but questions exist.
        const iv = session.interview || {};
        if (iv.attempts_remaining <= 0 && (!session.questions || session.questions.length === 0)) {
          setBlocked(true);
          return;
        }
        setQuestions((session.questions || []).map((q) => ({
          id: q.question_id,
          questiontext: q.prompt,
          category: q.type || 'custom',
          time_limit_sec: q.time_limit_sec || 120,
        })));
      } catch (e) {
        throw e;
      } finally {
        setLoading(false);
      }
    }
    setup();
    loadSession();
    return () => {
      streamRef.current?.getTracks().forEach((t) => t.stop());
    };
  }, [token, navigate]);

  useEffect(() => {
    const handleVisibility = () => {
      if (document.hidden) {
        setCheatCount((c) => c + 1);
        api.cheatLog({ token, event_type: 'visibilitychange', meta: { hidden: true } }).catch(() => {});
      }
    };
    const handleBlur = () => {
      setCheatCount((c) => c + 1);
      api.cheatLog({ token, event_type: 'blur', meta: {} }).catch(() => {});
    };
    document.addEventListener('visibilitychange', handleVisibility);
    window.addEventListener('blur', handleBlur);
    return () => {
      document.removeEventListener('visibilitychange', handleVisibility);
      window.removeEventListener('blur', handleBlur);
    };
  }, [token]);

  const uploadAllRecordings = useCallback(async () => {
    setIsUploading(true);
    setUploadError(null);
    const fd = new FormData();
    fd.append('token', token);
    const meta = recordingsRef.current.map((r) => ({
      question_id: r.questionId,
      filename: r.filename,
    }));
    fd.append('meta', JSON.stringify(meta));
    recordingsRef.current.forEach((r) => {
      fd.append('files', r.blob, r.filename);
    });
    try {
      await api.interviewComplete(fd);
      sessionStorage.removeItem(`interview_start_${token}`);
      navigate(`/interview/${token}/complete`);
    } catch (e) {
      setUploadError(e?.message || 'Upload failed');
    } finally {
      setIsUploading(false);
    }
  }, [token, navigate]);

  const startRecording = useCallback(() => {
    if (!streamRef.current || !questionsRef.current[currentQRef.current]) return;
    chunksRef.current = [];
    const recorder = new MediaRecorder(streamRef.current, { mimeType: 'video/webm' });
    recorder.ondataavailable = (e) => {
      if (e.data.size > 0) chunksRef.current.push(e.data);
    };
    recorder.onstop = async () => {
      const idx = currentQRef.current;
      const qs = questionsRef.current;
      const blob = new Blob(chunksRef.current, { type: 'video/webm' });
      recordingsRef.current.push({
        questionId: qs[idx].id,
        filename: `q${idx + 1}.webm`,
        blob,
      });

      if (idx < qs.length - 1) {
        setCurrentQ(idx + 1);
        setPhase(PHASES.READING);
      } else {
        setPhase(PHASES.FINAL_UPLOAD);
        uploadAllRecordings();
      }
    };
    mediaRecorderRef.current = recorder;
    recorder.start();
    setIsRecording(true);
    setPhase(PHASES.RECORDING);
  }, [uploadAllRecordings]);

  const stopRecording = useCallback(() => {
    if (mediaRecorderRef.current && mediaRecorderRef.current.state === 'recording') {
      mediaRecorderRef.current.stop();
      setIsRecording(false);
    }
  }, []);

  useEffect(() => {
    if (phase === PHASES.READING && questions[currentQ]) {
      const utterance = new SpeechSynthesisUtterance(questions[currentQ].questiontext);
      utterance.rate = 0.9;
      utterance.onend = () => {
        startRecording();
      };
      window.speechSynthesis.cancel();
      window.speechSynthesis.speak(utterance);
    }
    return () => window.speechSynthesis.cancel();
  }, [currentQ, phase, questions, startRecording]);

  useEffect(() => {
    if (phase !== PHASES.RECORDING) return;
    setTimeLeft(questions[currentQ]?.time_limit_sec || 120);
    const timer = setInterval(() => {
      setTimeLeft((t) => {
        if (t <= 1) {
          stopRecording();
          return 0;
        }
        return t - 1;
      });
    }, 1000);
    return () => clearInterval(timer);
  }, [phase, questions, currentQ, stopRecording]);

  const progress = questions.length ? ((currentQ + 1) / questions.length) * 100 : 0;

  if (loading) {
    return (
      <div className="min-h-screen bg-slate-900 flex items-center justify-center">
        <p className="text-sm text-slate-300">Loading interview...</p>
      </div>
    );
  }
  if (blocked) {
    return (
      <div className="min-h-screen bg-slate-900 flex items-center justify-center px-6">
        <div className="max-w-md text-center text-slate-300">
          <p className="text-lg font-semibold text-white mb-2">No attempts remaining</p>
          <p className="text-sm">You have reached the maximum number of interview attempts for this invitation.</p>
        </div>
      </div>
    );
  }
  if (questions.length === 0) {
    return (
      <div className="min-h-screen bg-slate-900 flex items-center justify-center">
        <p className="text-sm text-slate-300">No questions available for this interview.</p>
      </div>
    );
  }

  if (phase === PHASES.FINAL_UPLOAD) {
    return (
      <div className="min-h-screen bg-slate-900 flex flex-col items-center justify-center gap-4 px-6">
        {isUploading ? (
          <div className="w-12 h-12 border-4 border-primary-500 border-t-transparent rounded-full animate-spin" />
        ) : (
          <div className="w-12 h-12 rounded-full bg-slate-800 border border-slate-700 flex items-center justify-center text-slate-300 text-lg">
            ✓
          </div>
        )}
        <p className="text-sm text-slate-300 text-center max-w-md">
          Uploading recordings and processing your interview (transcription & scoring). This may take a few minutes…
        </p>
        {uploadError && (
          <>
            <p className="text-sm text-red-400 max-w-md text-center">{uploadError}</p>
            <button
              type="button"
              onClick={uploadAllRecordings}
              disabled={isUploading}
              className="mt-2 px-4 py-2 rounded-lg bg-primary-600 text-white text-sm font-semibold hover:bg-primary-700 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              Retry upload
            </button>
          </>
        )}
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-900 flex flex-col">
      <div className="bg-slate-800 border-b border-slate-700 px-6 py-3 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Bot className="w-5 h-5 text-primary-400" />
          <span className="text-sm font-medium text-white">AI Interview</span>
        </div>
        <div className="flex items-center gap-4">
          {cheatCount > 0 && (
            <div className="flex items-center gap-1.5 text-red-400 text-xs font-medium">
              <AlertTriangle className="w-4 h-4" />
              {cheatCount} tab switch{cheatCount > 1 ? 'es' : ''} detected
            </div>
          )}
          <span className="text-xs text-slate-400">
            Question {currentQ + 1} of {questions.length}
          </span>
        </div>
      </div>

      <div className="h-1 bg-slate-800">
        <div className="h-full bg-primary-500 transition-all duration-500" style={{ width: `${progress}%` }} />
      </div>

      <div className="flex-1 flex flex-col lg:flex-row gap-6 p-6">
        <div className="lg:w-1/2 flex flex-col">
          <div className="relative bg-black rounded-2xl overflow-hidden aspect-video flex-shrink-0">
            <video ref={videoRef} autoPlay muted playsInline className="w-full h-full object-cover" />
            {isRecording && (
              <div className="absolute top-4 left-4 flex items-center gap-2 px-3 py-1.5 bg-red-600 rounded-full">
                <div className="w-2 h-2 rounded-full bg-white animate-pulse" />
                <span className="text-xs font-bold text-white">REC</span>
              </div>
            )}
            {phase === PHASES.RECORDING && (
              <div className="absolute top-4 right-4 px-3 py-1.5 bg-slate-900/70 rounded-full">
                <span className="text-sm font-mono text-white">
                  {Math.floor(timeLeft / 60)}:{String(timeLeft % 60).padStart(2, '0')}
                </span>
              </div>
            )}
          </div>
        </div>

        <div className="lg:w-1/2 flex flex-col justify-center">
          <div className="bg-slate-800 rounded-2xl p-6 mb-6">
            <div className="flex items-center gap-2 mb-3">
              <span
                className={`text-xs px-2 py-0.5 rounded-full font-medium ${
                  questions[currentQ].category === 'technical'
                    ? 'bg-blue-500/20 text-blue-400'
                    : 'bg-purple-500/20 text-purple-400'
                }`}
              >
                {questions[currentQ].category}
              </span>
              <span className="text-xs text-slate-500">Question {currentQ + 1}</span>
            </div>
            <p className="text-lg text-white leading-relaxed font-medium">{questions[currentQ].questiontext}</p>
          </div>

          <div className="mb-6">
            {phase === PHASES.READING && (
              <div className="flex items-center gap-3 text-primary-400">
                <div className="flex gap-1">
                  <div className="w-2 h-2 rounded-full bg-primary-400 animate-bounce" style={{ animationDelay: '0ms' }} />
                  <div className="w-2 h-2 rounded-full bg-primary-400 animate-bounce" style={{ animationDelay: '150ms' }} />
                  <div className="w-2 h-2 rounded-full bg-primary-400 animate-bounce" style={{ animationDelay: '300ms' }} />
                </div>
                <span className="text-sm font-medium">Reading the question (browser voice)…</span>
              </div>
            )}
            {phase === PHASES.RECORDING && (
              <p className="text-sm text-green-400 font-medium">Recording your answer. One video per question; all uploads happen at the end.</p>
            )}
          </div>

          {phase === PHASES.RECORDING && (
            <button
              type="button"
              onClick={stopRecording}
              className="w-full py-3 bg-red-600 text-white font-semibold rounded-xl hover:bg-red-700 transition-colors text-sm flex items-center justify-center gap-2"
            >
              <MicOff className="w-4 h-4" /> Stop answer
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
