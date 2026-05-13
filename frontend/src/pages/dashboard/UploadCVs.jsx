import { useEffect, useState } from 'react';
import { useParams, Link, useNavigate } from 'react-router-dom';
import { ArrowLeft, Mail } from 'lucide-react';
import FileDropzone from '../../components/FileDropzone';
import { useToast } from '../../contexts/ToastContext';
import { api, formatInviteEmailSummary } from '../../lib/api';

export default function UploadCVs() {
  const { jobId } = useParams();
  const navigate = useNavigate();
  const { addToast } = useToast();
  const [jobTitle, setJobTitle] = useState('Job');
  const [importMode, setImportMode] = useState('single'); // 'single' | 'folder'
  const [files, setFiles] = useState([]);
  const [sendEmails, setSendEmails] = useState(false);

  useEffect(() => {
    api.getJob(jobId).then((j) => setJobTitle(j.title)).catch(() => {});
  }, [jobId]);

  const handleFiles = (incoming) => {
    setFiles(incoming);
    addToast(`${incoming.length} file(s) selected`, 'info');
  };

  const importSelected = async (overrideMode) => {
    const normalized = files.filter((f) => {
      const n = (f.name || '').toLowerCase();
      return n.endsWith('.pdf') || n.endsWith('.docx');
    });

    if (!normalized.length) {
      addToast(
        overrideMode === 'folder'
          ? 'Please select a folder containing .pdf or .docx CVs.'
          : 'Please select a single .pdf or .docx CV.',
        'error'
      );
      return;
    }

    try {
      addToast(
        overrideMode === 'folder'
          ? 'Importing CV folder and generating interviews...'
          : 'Importing CV and generating interview... ',
        'info'
      );
      const result = await api.bulkImportCandidatesFromFolder(jobId, normalized, {
        question_count: 5,
        link_expires_minutes: 48 * 60,
        send_email: sendEmails,
      });
      const created = result.created_count;
      if (sendEmails) {
        const emailNote = formatInviteEmailSummary(result.candidates || []);
        const toastKind = emailNote.includes('No email sent') ? 'warning' : 'success';
        addToast(`Imported ${created} candidate(s).${emailNote}`, toastKind);
      } else {
        addToast(
          `Imported ${created} candidate(s). Send invite emails from the Candidates page when ready.`,
          'success'
        );
      }
      navigate(`/dashboard/jobs/${jobId}/candidates`);
    } catch (e) {
      addToast(`Import failed: ${e.message}`, 'error');
    }
  };

  return (
    <div className="max-w-2xl">
      <Link to={`/dashboard/jobs/${jobId}`} className="inline-flex items-center gap-1.5 text-sm text-slate-500 hover:text-slate-700 mb-6">
        <ArrowLeft className="w-4 h-4" /> Back to {jobTitle}
      </Link>

      <h1 className="text-2xl font-bold text-slate-900 mb-1">Upload Candidate CVs</h1>
      <p className="text-sm text-slate-500 mb-8">
        Upload PDF or DOCX CVs. We&apos;ll parse resumes and create candidate invite links —
        emails are sent only when you choose to.
      </p>

      <div className="mb-4 bg-white rounded-xl border border-slate-200 p-4">
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={() => setImportMode('single')}
            className={`px-4 py-2 text-sm font-semibold rounded-lg transition-colors ${
              importMode === 'single' ? 'bg-primary-600 text-white' : 'bg-slate-50 text-slate-700 hover:bg-slate-100'
            }`}
          >
            Single CV
          </button>
          <button
            type="button"
            onClick={() => setImportMode('folder')}
            className={`px-4 py-2 text-sm font-semibold rounded-lg transition-colors ${
              importMode === 'folder' ? 'bg-primary-600 text-white' : 'bg-slate-50 text-slate-700 hover:bg-slate-100'
            }`}
          >
            CV Folder (bulk)
          </button>
        </div>
        <p className="text-xs text-slate-500 mt-2">
          Folder mode bulk-imports every PDF/DOCX file and generates personalized interviews.
        </p>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 p-6">
        <FileDropzone onFiles={handleFiles} directory={importMode === 'folder'} />
      </div>

      <div className="mt-4 bg-white rounded-xl border border-slate-200 p-6 space-y-4">
        <label className="flex items-start gap-3 cursor-pointer select-none">
          <input
            type="checkbox"
            checked={sendEmails}
            onChange={(e) => setSendEmails(e.target.checked)}
            className="mt-0.5 h-4 w-4 rounded border-slate-300 text-primary-600 focus:ring-primary-400"
          />
          <span className="flex items-start gap-2">
            <Mail className="w-4 h-4 text-slate-400 mt-0.5 flex-shrink-0" />
            <span>
              <span className="block text-sm font-medium text-slate-900">
                Send invite emails immediately
              </span>
              <span className="block text-xs text-slate-500 mt-0.5">
                Off by default. Leave unchecked to review candidates first and send invites
                manually from the Candidates page.
              </span>
            </span>
          </span>
        </label>

        <button
          onClick={() => importSelected(importMode)}
          className="w-full px-4 py-2.5 bg-primary-600 text-white text-sm font-semibold rounded-lg hover:bg-primary-700 transition-colors"
        >
          {importMode === 'folder' ? 'Import CV Folder & Generate Interviews' : 'Import CV & Generate Interview'}
        </button>
      </div>
    </div>
  );
}
