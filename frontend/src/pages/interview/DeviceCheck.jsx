import { useState, useEffect, useRef } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { Camera, Mic, CheckCircle, XCircle, Monitor } from 'lucide-react';
import { api } from '../../lib/api';

export default function DeviceCheck() {
  const { token } = useParams();
  const navigate = useNavigate();
  const videoRef = useRef(null);
  const [cameraOk, setCameraOk] = useState(null);
  const [micOk, setMicOk] = useState(null);
  const [stream, setStream] = useState(null);
  const [starting, setStarting] = useState(false);

  useEffect(() => {
    async function checkDevices() {
      try {
        const mediaStream = await navigator.mediaDevices.getUserMedia({ video: true, audio: true });
        setStream(mediaStream);
        setCameraOk(true);
        setMicOk(true);
        if (videoRef.current) {
          videoRef.current.srcObject = mediaStream;
        }
      } catch (err) {
        if (err.name === 'NotAllowedError' || err.name === 'PermissionDeniedError') {
          setCameraOk(false);
          setMicOk(false);
        } else {
          setCameraOk(false);
          setMicOk(false);
        }
      }
    }
    checkDevices();
    return () => {
      if (stream) {
        stream.getTracks().forEach(t => t.stop());
      }
    };
  }, []);

  const allGood = cameraOk && micOk;

  const handleStart = async () => {
    if (starting) return;
    setStarting(true);
    try {
      // Count an attempt only when the candidate explicitly starts.
      const started = await api.startInterview(token);
      // Gate /session access to explicit starts in this tab.
      sessionStorage.setItem(
        `interview_start_${token}`,
        JSON.stringify({
          at: Date.now(),
          attempts_used: started?.attempts_used ?? null,
        })
      );
      navigate(`/interview/${token}/session`);
    } catch (e) {
      // If max attempts reached, send them back to the landing page message.
      const msg = String(e?.message || '');
      if (msg.toLowerCase().includes('maximum interview attempts')) {
        navigate(`/interview/${token}`);
        return;
      }
      // Fall back to landing; it will surface invalid/expired too.
      navigate(`/interview/${token}`);
    } finally {
      setStarting(false);
    }
  };

  const StatusIcon = ({ ok }) => {
    if (ok === null) return <div className="w-5 h-5 border-2 border-slate-300 border-t-transparent rounded-full animate-spin" />;
    return ok ? <CheckCircle className="w-5 h-5 text-green-500" /> : <XCircle className="w-5 h-5 text-red-500" />;
  };

  return (
    <div className="min-h-screen bg-slate-50 flex items-center justify-center px-6">
      <div className="max-w-xl w-full">
        <div className="text-center mb-8">
          <h1 className="text-2xl font-bold text-slate-900 mb-2">Device Setup</h1>
          <p className="text-sm text-slate-500">Make sure your camera and microphone are working properly before starting.</p>
        </div>

        {/* Video Preview */}
        <div className="bg-black rounded-2xl overflow-hidden mb-6 aspect-video relative">
          <video ref={videoRef} autoPlay muted playsInline className="w-full h-full object-cover" />
          {cameraOk === false && (
            <div className="absolute inset-0 flex items-center justify-center bg-slate-900">
              <div className="text-center">
                <Camera className="w-12 h-12 text-slate-500 mx-auto mb-2" />
                <p className="text-sm text-slate-400">Camera access denied</p>
              </div>
            </div>
          )}
          {cameraOk === null && (
            <div className="absolute inset-0 flex items-center justify-center bg-slate-900">
              <div className="w-8 h-8 border-3 border-white border-t-transparent rounded-full animate-spin" />
            </div>
          )}
        </div>

        {/* Checks */}
        <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-4 mb-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <Camera className="w-5 h-5 text-slate-400" />
              <span className="text-sm font-medium text-slate-700">Camera</span>
            </div>
            <StatusIcon ok={cameraOk} />
          </div>
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <Mic className="w-5 h-5 text-slate-400" />
              <span className="text-sm font-medium text-slate-700">Microphone</span>
            </div>
            <StatusIcon ok={micOk} />
          </div>
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <Monitor className="w-5 h-5 text-slate-400" />
              <span className="text-sm font-medium text-slate-700">Browser</span>
            </div>
            <CheckCircle className="w-5 h-5 text-green-500" />
          </div>
        </div>

        {!allGood && cameraOk !== null && (
          <div className="bg-red-50 border border-red-200 rounded-xl p-4 mb-6">
            <p className="text-sm text-red-700 font-medium">
              Please allow camera and microphone access in your browser settings, then refresh this page.
            </p>
          </div>
        )}

        <button
          onClick={handleStart}
          disabled={!allGood || starting}
          className={`w-full py-3 font-semibold rounded-xl text-sm transition-colors ${
            allGood
              ? 'bg-primary-600 text-white hover:bg-primary-700'
              : 'bg-slate-200 text-slate-400 cursor-not-allowed'
          }`}
        >
          {starting ? 'Starting…' : allGood ? 'Start Interview' : 'Waiting for device access...'}
        </button>
      </div>
    </div>
  );
}
