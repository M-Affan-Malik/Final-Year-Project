import { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { useToast } from '../../contexts/ToastContext';
import { ArrowLeft } from 'lucide-react';
import { api } from '../../lib/api';

export default function CreateJob() {
  const [title, setTitle] = useState('');
  const [jdtext, setJdtext] = useState('');
  const [errors, setErrors] = useState({});
  const [submitting, setSubmitting] = useState(false);
  const navigate = useNavigate();
  const { addToast } = useToast();

  const handleSubmit = async (e) => {
    e.preventDefault();
    const errs = {};
    if (!title.trim()) errs.title = 'Job title is required';
    if (!jdtext.trim()) errs.jdtext = 'Job description is required';
    else if (jdtext.trim().length < 50) errs.jdtext = 'Please provide a more detailed description (min 50 chars)';
    setErrors(errs);
    if (Object.keys(errs).length) return;

    setSubmitting(true);
    try {
      const created = await api.createJob({ title: title.trim(), description: jdtext.trim() });
      addToast('Job created successfully!', 'success');
      navigate(`/dashboard/jobs/${created.job_id}`);
    } catch (err) {
      addToast(`Failed to create job: ${err.message}`, 'error');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="max-w-2xl">
      <Link to="/dashboard/jobs" className="inline-flex items-center gap-1.5 text-sm text-slate-500 hover:text-slate-700 mb-6">
        <ArrowLeft className="w-4 h-4" /> Back to Jobs
      </Link>

      <h1 className="text-2xl font-bold text-slate-900 mb-1">Create New Job</h1>
      <p className="text-sm text-slate-500 mb-8">Define the role and requirements for candidate screening.</p>

      <form onSubmit={handleSubmit} className="space-y-6">
        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1.5">Job Title</label>
          <input
            type="text"
            value={title}
            onChange={e => setTitle(e.target.value)}
            placeholder="e.g. Senior Frontend Developer"
            className={`w-full px-3.5 py-2.5 rounded-lg border text-sm focus:outline-none focus:ring-2 focus:ring-primary-500 ${errors.title ? 'border-red-300 bg-red-50' : 'border-slate-200'}`}
          />
          {errors.title && <p className="text-xs text-red-500 mt-1">{errors.title}</p>}
        </div>

        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1.5">Job Description</label>
          <textarea
            value={jdtext}
            onChange={e => setJdtext(e.target.value)}
            placeholder="Describe the role, responsibilities, required skills, and qualifications..."
            rows={10}
            className={`w-full px-3.5 py-2.5 rounded-lg border text-sm focus:outline-none focus:ring-2 focus:ring-primary-500 resize-y ${errors.jdtext ? 'border-red-300 bg-red-50' : 'border-slate-200'}`}
          />
          <div className="flex items-center justify-between mt-1">
            {errors.jdtext ? (
              <p className="text-xs text-red-500">{errors.jdtext}</p>
            ) : (
              <span className="text-xs text-slate-400">This description is used by the AI to generate relevant interview questions.</span>
            )}
            <span className="text-xs text-slate-400">{jdtext.length} chars</span>
          </div>
        </div>

        <div className="flex items-center gap-3 pt-2">
          <button
            type="submit"
            disabled={submitting}
            className="px-6 py-2.5 bg-primary-600 text-white text-sm font-semibold rounded-lg hover:bg-primary-700 transition-colors"
          >
            {submitting ? 'Creating...' : 'Create Job'}
          </button>
          <button
            type="button"
            onClick={() => navigate('/dashboard/jobs')}
            className="px-6 py-2.5 border border-slate-200 text-slate-600 text-sm font-medium rounded-lg hover:bg-slate-50 transition-colors"
          >
            Cancel
          </button>
        </div>
      </form>
    </div>
  );
}
