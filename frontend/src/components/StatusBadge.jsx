const styles = {
  invited: 'bg-blue-50 text-blue-700 ring-blue-200',
  completed: 'bg-amber-50 text-amber-700 ring-amber-200',
  scored: 'bg-green-50 text-green-700 ring-green-200',
  processing: 'bg-purple-50 text-purple-700 ring-purple-200',
  expired: 'bg-slate-100 text-slate-500 ring-slate-200',
};

export default function StatusBadge({ status }) {
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold ring-1 ring-inset capitalize ${styles[status] || styles.expired}`}>
      {status}
    </span>
  );
}
