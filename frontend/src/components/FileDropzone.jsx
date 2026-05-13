import { useCallback, useState } from 'react';
import { Upload, File, CheckCircle, XCircle } from 'lucide-react';

export default function FileDropzone({
  onFiles,
  accept = '.pdf,.docx',
  multiple = true,
  directory = false,
}) {
  const [dragging, setDragging] = useState(false);
  const [files, setFiles] = useState([]);

  const handleDrop = useCallback((e) => {
    e.preventDefault();
    setDragging(false);
    const dropped = Array.from(e.dataTransfer.files);
    setFiles(prev => [...prev, ...dropped.map(f => ({ file: f, status: 'uploading' }))]);
    onFiles?.(dropped);
    setTimeout(() => {
      setFiles(prev => prev.map(f => ({ ...f, status: 'success' })));
    }, 1500);
  }, [onFiles]);

  const handleSelect = (e) => {
    const selected = Array.from(e.target.files);
    setFiles(prev => [...prev, ...selected.map(f => ({ file: f, status: 'uploading' }))]);
    onFiles?.(selected);
    setTimeout(() => {
      setFiles(prev => prev.map(f => ({ ...f, status: 'success' })));
    }, 1500);
  };

  return (
    <div className="space-y-4">
      <div
        onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
        onDragLeave={() => setDragging(false)}
        onDrop={handleDrop}
        className={`border-2 border-dashed rounded-xl p-10 text-center cursor-pointer transition-colors
          ${dragging ? 'border-primary-500 bg-primary-50' : 'border-slate-300 hover:border-primary-400 hover:bg-slate-50'}`}
      >
        <Upload className="w-10 h-10 mx-auto text-slate-400 mb-3" />
        <p className="text-sm font-medium text-slate-700">
          Drag & drop CV files here, or{' '}
          <label className="text-primary-600 underline cursor-pointer">
            browse
            <input
              type="file"
              className="hidden"
              accept={accept}
              multiple={multiple || directory}
              webkitdirectory={directory ? true : undefined}
              onChange={handleSelect}
            />
          </label>
        </p>
        <p className="text-xs text-slate-400 mt-1">PDF and DOCX files supported</p>
      </div>

      {files.length > 0 && (
        <div className="space-y-2">
          {files.map((item, idx) => (
            <div key={idx} className="flex items-center gap-3 p-3 bg-slate-50 rounded-lg">
              <File className="w-5 h-5 text-slate-400 flex-shrink-0" />
              <span className="text-sm text-slate-700 flex-1 truncate">{item.file.name}</span>
              <span className="text-xs text-slate-400">{(item.file.size / 1024).toFixed(0)} KB</span>
              {item.status === 'uploading' && (
                <div className="w-4 h-4 border-2 border-primary-500 border-t-transparent rounded-full animate-spin" />
              )}
              {item.status === 'success' && <CheckCircle className="w-5 h-5 text-green-500" />}
              {item.status === 'error' && <XCircle className="w-5 h-5 text-red-500" />}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
