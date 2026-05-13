import { useEffect, useState } from 'react';
import { useParams, Link, useNavigate } from 'react-router-dom';
import { ArrowLeft, Send, Play, Trash2, Loader2 } from 'lucide-react';
import DataTable from '../../components/DataTable';
import StatusBadge from '../../components/StatusBadge';
import ScoreBadge from '../../components/ScoreBadge';
import { useToast } from '../../contexts/ToastContext';
import { api, formatInviteEmailSummary } from '../../lib/api';

export default function CandidatesList() {
  const { jobId } = useParams();
  const navigate = useNavigate();
  const { addToast } = useToast();
  const [job, setJob] = useState(null);
  const [candidates, setCandidates] = useState([]);
  const [removingId, setRemovingId] = useState(null);
  const [invitingId, setInvitingId] = useState(null);
  const [bulkInviting, setBulkInviting] = useState(false);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const [jobData, candidateData] = await Promise.all([
          api.getJob(jobId),
          api.listJobCandidates(jobId),
        ]);
        if (!active) return;
        setJob(jobData);
        setCandidates(candidateData.map((c) => ({ ...c, id: c.candidate_id })));
      } catch (e) {
        addToast(`Failed to load candidates: ${e.message}`, 'error');
      }
    })();
    return () => {
      active = false;
    };
  }, [jobId, addToast]);

  const handleSendOneInvite = async (row) => {
    if (!row?.email) {
      addToast(`No email address on file for ${row?.full_name || 'this candidate'}.`, 'warning');
      return;
    }
    try {
      setInvitingId(row.candidate_id);
      const response = await api.inviteExistingCandidate(jobId, row.candidate_id, {
        full_name: row.full_name,
        email: row.email,
        link_expires_minutes: 48 * 60,
      });
      if (response?.email_sent) {
        addToast(`Invite sent to ${row.email}.`, 'success');
        setCandidates((prev) =>
          prev.map((c) =>
            c.candidate_id === row.candidate_id && c.status === 'created'
              ? { ...c, status: 'invited' }
              : c
          )
        );
      } else {
        addToast(
          `Link refreshed but email not sent: ${response?.email_error || 'unknown error'}.`,
          'warning'
        );
      }
    } catch (e) {
      addToast(`Failed to send invite: ${e.message}`, 'error');
    } finally {
      setInvitingId(null);
    }
  };

  const handleRemoveCandidate = async (row) => {
    const name = row?.full_name || 'this candidate';
    const ok = window.confirm(`Remove ${name}? This will delete the candidate and their generated questions.`);
    if (!ok) return;
    try {
      setRemovingId(row.candidate_id);
      await api.deleteCandidate(jobId, row.candidate_id);
      setCandidates((prev) => prev.filter((c) => c.candidate_id !== row.candidate_id));
      addToast('Candidate removed.', 'success');
    } catch (e) {
      addToast(`Failed to remove candidate: ${e.message}`, 'error');
    } finally {
      setRemovingId(null);
    }
  };

  const columns = [
    {
      header: 'Candidate',
      accessor: 'full_name',
      render: (row) => (
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-full bg-gradient-to-br from-primary-400 to-blue-500 flex items-center justify-center text-white text-xs font-bold flex-shrink-0">
            {(row.full_name || '').charAt(0)}
          </div>
          <div>
            <p className="font-medium text-slate-900">{row.full_name}</p>
            <p className="text-xs text-slate-400">{row.email}</p>
          </div>
        </div>
      ),
    },
    {
      header: 'Status',
      accessor: 'status',
      render: (row) => <StatusBadge status={row.status} />,
    },
    {
      header: 'Score',
      accessor: 'totalscore',
      render: (row) => <ScoreBadge score={row.totalscore} size="sm" />,
    },
    {
      header: 'Cheat Flags',
      accessor: 'cheat_flags',
      render: (row) => (
        row.cheat_flags > 0 ? (
          <span className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-semibold bg-red-50 text-red-700 ring-1 ring-inset ring-red-200">
            {row.cheat_flags} flag{row.cheat_flags > 1 ? 's' : ''}
          </span>
        ) : (
          <span className="text-xs text-slate-400">Clean</span>
        )
      ),
    },
    {
      header: 'Date',
      accessor: 'created_at',
      render: (row) => <span className="text-xs text-slate-500">{new Date(row.created_at).toLocaleDateString()}</span>,
    },
    {
      header: '',
      accessor: 'actions',
      render: (row) => {
        const sending = invitingId === row.candidate_id;
        const removing = removingId === row.candidate_id;
        const alreadyInvited = row.status === 'invited';
        const sendDisabled = sending || !row.email || bulkInviting;
        const sendTitle = !row.email
          ? 'No email address on file'
          : alreadyInvited
            ? 'Resend invite email'
            : 'Send invite email';
        return (
          <div className="flex items-center justify-end gap-2">
            <button
              type="button"
              onClick={(e) => {
                e.preventDefault();
                e.stopPropagation();
                handleSendOneInvite(row);
              }}
              disabled={sendDisabled}
              className="inline-flex items-center justify-center w-9 h-9 rounded-lg border border-slate-200 text-slate-600 hover:bg-primary-50 hover:border-primary-200 hover:text-primary-700 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
              title={sendTitle}
              aria-label={sendTitle}
            >
              {sending ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Send className="w-4 h-4" />
              )}
            </button>
            <button
              type="button"
              onClick={(e) => {
                e.preventDefault();
                e.stopPropagation();
                handleRemoveCandidate(row);
              }}
              disabled={removing}
              className="inline-flex items-center justify-center w-9 h-9 rounded-lg border border-slate-200 text-slate-600 hover:bg-red-50 hover:border-red-200 hover:text-red-700 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
              title="Remove candidate"
              aria-label="Remove candidate"
            >
              <Trash2 className="w-4 h-4" />
            </button>
          </div>
        );
      },
    },
  ];

  const handleSendInvites = async () => {
    const pending = candidates.filter(
      (c) => (c.status === 'invited' || c.status === 'created') && c.email
    );
    const skippedNoEmail = candidates.filter(
      (c) => (c.status === 'invited' || c.status === 'created') && !c.email
    ).length;

    if (pending.length === 0) {
      addToast(
        skippedNoEmail > 0
          ? `No emails on file for ${skippedNoEmail} pending candidate(s).`
          : 'No pending candidates to invite.',
        'info'
      );
      return;
    }

    try {
      setBulkInviting(true);
      const responses = await Promise.all(
        pending.map((c) =>
          api.inviteExistingCandidate(jobId, c.candidate_id, {
            full_name: c.full_name,
            email: c.email,
            // UI promises 48h validity.
            link_expires_minutes: 48 * 60,
          })
        )
      );
      const sentIds = new Set(
        responses
          .filter((r) => r?.email_sent)
          .map((r) => r.candidate_id)
      );
      if (sentIds.size > 0) {
        setCandidates((prev) =>
          prev.map((c) =>
            sentIds.has(c.candidate_id) && c.status === 'created'
              ? { ...c, status: 'invited' }
              : c
          )
        );
      }
      let summary = formatInviteEmailSummary(responses);
      if (skippedNoEmail > 0) {
        summary += ` Skipped ${skippedNoEmail} without email.`;
      }
      const toastKind = summary.includes('No email sent') ? 'warning' : 'success';
      addToast(`Invite links refreshed (${pending.length}).${summary}`, toastKind);
    } catch (e) {
      addToast(`Failed to send invites: ${e.message}`, 'error');
    } finally {
      setBulkInviting(false);
    }
  };

  return (
    <div>
      <Link to={`/dashboard/jobs/${jobId}`} className="inline-flex items-center gap-1.5 text-sm text-slate-500 hover:text-slate-700 mb-6">
        <ArrowLeft className="w-4 h-4" /> Back to {job?.title || 'Job'}
      </Link>

      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Candidates</h1>
          <p className="text-sm text-slate-500 mt-1">{candidates.length} candidates for {job?.title}</p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={handleSendInvites}
            disabled={bulkInviting}
            className="inline-flex items-center gap-1.5 px-3 py-2 text-sm font-medium border border-slate-200 rounded-lg hover:bg-slate-50 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {bulkInviting ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Send className="w-4 h-4" />
            )}
            {bulkInviting ? 'Sending…' : 'Send Invites'}
          </button>
          <button
            onClick={() => addToast('Batch evaluation is not implemented yet.', 'info')}
            className="inline-flex items-center gap-1.5 px-3 py-2 text-sm font-medium bg-primary-600 text-white rounded-lg hover:bg-primary-700 transition-colors"
          >
            <Play className="w-4 h-4" /> Evaluate All
          </button>
        </div>
      </div>

      <DataTable
        columns={columns}
        data={candidates}
        onRowClick={(row) => navigate(`/dashboard/candidates/${row.candidate_id}`)}
      />
    </div>
  );
}
