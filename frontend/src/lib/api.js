const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000';

const AUTH_STORAGE_KEY = 'ai_interviewer_auth';

export function getAuthToken() {
  try {
    const raw = localStorage.getItem(AUTH_STORAGE_KEY);
    const parsed = raw ? JSON.parse(raw) : null;
    return parsed?.token || null;
  } catch {
    return null;
  }
}

export function setAuthSession(session) {
  localStorage.setItem(AUTH_STORAGE_KEY, JSON.stringify(session));
}

export function clearAuthSession() {
  localStorage.removeItem(AUTH_STORAGE_KEY);
}

async function request(path, options = {}) {
  const token = getAuthToken();
  const res = await fetch(`${API_BASE_URL}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(options.headers || {}),
    },
    ...options,
  });

  let data = null;
  try {
    data = await res.json();
  } catch {
    data = null;
  }

  if (!res.ok) {
    const detail = data?.detail || `Request failed (${res.status})`;
    throw new Error(typeof detail === 'string' ? detail : JSON.stringify(detail));
  }
  return data;
}

/** Reflects backend email_sent / email_error (invite + bulk import). */
export function formatInviteEmailSummary(items) {
  if (!Array.isArray(items) || items.length === 0) return '';
  const sent = items.filter((x) => x?.email_sent).length;
  const notSent = items.length - sent;
  if (sent === items.length) {
    return ` Email sent (${sent}).`;
  }
  if (sent === 0) {
    const reason = items[0]?.email_error || 'unknown';
    return ` No email sent: ${reason}`;
  }
  const errSample = items.find((x) => !x?.email_sent)?.email_error || '';
  return ` Email sent: ${sent}/${items.length}. Not sent: ${notSent}${errSample ? ` (${errSample})` : ''}.`;
}

export const api = {
  register: (payload) => request('/auth/register', { method: 'POST', body: JSON.stringify(payload) }),
  login: (payload) => request('/auth/login', { method: 'POST', body: JSON.stringify(payload) }),
  listJobs: () => request('/admin/jobs'),
  createJob: (payload) => request('/admin/jobs', { method: 'POST', body: JSON.stringify(payload) }),
  getJob: (jobId) => request(`/admin/jobs/${jobId}`),
  listJobCandidates: (jobId) => request(`/admin/jobs/${jobId}/candidates`),
  createCandidate: (jobId, payload) =>
    request(`/admin/jobs/${jobId}/candidates`, { method: 'POST', body: JSON.stringify(payload) }),
  deleteCandidate: (jobId, candidateId) =>
    request(`/admin/jobs/${jobId}/candidates/${candidateId}`, { method: 'DELETE' }),
  inviteCandidate: (jobId, payload) =>
    request(`/admin/jobs/${jobId}/candidates/invite`, { method: 'POST', body: JSON.stringify(payload) }),
  inviteExistingCandidate: (jobId, candidateId, payload) =>
    request(`/admin/jobs/${jobId}/candidates/${candidateId}/invite`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  scoreJobCandidates: (jobId, payload = {}) =>
    request(`/admin/jobs/${jobId}/score`, {
      method: 'POST',
      body: JSON.stringify(payload || {}),
    }),
  generateCandidateQuestions: (jobId, candidateId, payload) =>
    request(`/admin/jobs/${jobId}/candidates/${candidateId}/generate-questions`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getCandidate: (candidateId) => request(`/admin/candidates/${candidateId}`),
  getCandidateAnswers: (candidateId) => request(`/admin/candidates/${candidateId}/answers`),
  getCandidateCheatLogs: (candidateId) => request(`/admin/candidates/${candidateId}/cheat-logs`),
  candidateSession: (token) => request(`/candidate/session?token=${encodeURIComponent(token)}`),
  startAnswer: (payload) => request('/candidate/answers/start', { method: 'POST', body: JSON.stringify(payload) }),
  submitAnswer: (payload) => request('/candidate/answers/submit', { method: 'POST', body: JSON.stringify(payload) }),
  /** multipart FormData: token, meta (JSON string), files[] — uploaded at end of interview */
  interviewComplete: async (formData) => {
    const res = await fetch(`${API_BASE_URL}/candidate/interview/complete`, {
      method: 'POST',
      body: formData,
    });
    let data = null;
    try {
      data = await res.json();
    } catch {
      data = null;
    }
    if (!res.ok) {
      const detail = data?.detail || `Request failed (${res.status})`;
      throw new Error(typeof detail === 'string' ? detail : JSON.stringify(detail));
    }
    return data;
  },
  candidateProgress: (token) => request(`/candidate/progress?token=${encodeURIComponent(token)}`),
  cheatLog: (payload) => request('/candidate/cheat-log', { method: 'POST', body: JSON.stringify(payload) }),
  startInterview: (token) => request('/candidate/interview/start', { method: 'POST', body: JSON.stringify({ token }) }),

  bulkImportCandidatesFromFolder: async (jobId, files, options = {}) => {
    const token = getAuthToken();
    const fd = new FormData();
    for (const f of files) {
      fd.append('files', f);
    }
    fd.append('question_count', String(options.question_count ?? 5));
    fd.append('link_expires_minutes', String(options.link_expires_minutes ?? 60));
    fd.append('send_email', String(Boolean(options.send_email)));

    const res = await fetch(`${API_BASE_URL}/admin/jobs/${jobId}/candidates/import-folder`, {
      method: 'POST',
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body: fd,
    });

    let data = null;
    try {
      data = await res.json();
    } catch {
      data = null;
    }

    if (!res.ok) {
      const detail = data?.detail || `Request failed (${res.status})`;
      throw new Error(typeof detail === 'string' ? detail : JSON.stringify(detail));
    }
    return data;
  },
};

export { API_BASE_URL };
