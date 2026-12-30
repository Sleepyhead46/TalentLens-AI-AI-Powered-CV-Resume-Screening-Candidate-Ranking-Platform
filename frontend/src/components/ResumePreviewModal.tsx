import React, { useEffect, useState } from 'react';
import { Download, FileText, X } from 'lucide-react';
import { api } from '@/services/api';

interface ResumePreviewModalProps {
  resumeId: string | null;
  candidateName?: string;
  onClose: () => void;
}

export const ResumePreviewModal: React.FC<ResumePreviewModalProps> = ({
  resumeId,
  candidateName,
  onClose,
}) => {
  const [filename, setFilename] = useState('');
  const [text, setText] = useState('');
  const [fileUrl, setFileUrl] = useState<string | null>(null);
  const [isPdf, setIsPdf] = useState(false);
  const [loading, setLoading] = useState(false);
  const [viewMode, setViewMode] = useState<'file' | 'text'>('file');

  useEffect(() => {
    if (!resumeId) return;
    let objectUrl: string | null = null;
    setLoading(true);
    setFileUrl(null);

    Promise.all([
      api.get<{ id: string; original_filename: string; cleaned_text: string }>(
        `/resumes/${resumeId}/text`
      ),
      api.get(`/resumes/${resumeId}/file`, { responseType: 'blob' }),
    ])
      .then(([textRes, fileRes]) => {
        setFilename(textRes.data.original_filename);
        setText(textRes.data.cleaned_text || 'No extracted text available.');
        const pdf = textRes.data.original_filename.toLowerCase().endsWith('.pdf');
        setIsPdf(pdf);
        setViewMode(pdf ? 'file' : 'text');
        objectUrl = window.URL.createObjectURL(fileRes.data);
        setFileUrl(objectUrl);
      })
      .catch(() => {
        setText('Unable to load resume content.');
        setViewMode('text');
      })
      .finally(() => setLoading(false));

    return () => {
      if (objectUrl) window.URL.revokeObjectURL(objectUrl);
    };
  }, [resumeId]);

  if (!resumeId) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
      <div className="w-full max-w-4xl rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-2xl flex flex-col max-h-[90vh]">
        <div className="flex items-center justify-between border-b border-slate-200 dark:border-slate-800 px-6 py-4">
          <div className="flex items-center gap-2.5 min-w-0">
            <FileText className="h-5 w-5 text-indigo-600 shrink-0" />
            <div className="min-w-0">
              <h3 className="font-bold text-base truncate">
                {candidateName ? `${candidateName} — CV` : 'Candidate CV'}
              </h3>
              <p className="text-xs text-slate-500 truncate">{filename}</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            {isPdf && fileUrl && (
              <div className="inline-flex rounded-lg border border-slate-200 dark:border-slate-700 p-0.5 text-xs">
                <button
                  onClick={() => setViewMode('file')}
                  className={`px-2.5 py-1 rounded-md font-medium ${
                    viewMode === 'file' ? 'bg-indigo-600 text-white' : 'text-slate-600 dark:text-slate-300'
                  }`}
                >
                  PDF View
                </button>
                <button
                  onClick={() => setViewMode('text')}
                  className={`px-2.5 py-1 rounded-md font-medium ${
                    viewMode === 'text' ? 'bg-indigo-600 text-white' : 'text-slate-600 dark:text-slate-300'
                  }`}
                >
                  Extracted Text
                </button>
              </div>
            )}
            {fileUrl && (
              <a
                href={fileUrl}
                download={filename || 'resume'}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 dark:border-slate-700 px-3 py-1.5 text-xs font-medium hover:bg-slate-50 dark:hover:bg-slate-800"
              >
                <Download className="h-3.5 w-3.5" /> Download
              </a>
            )}
            <button
              onClick={onClose}
              className="p-1.5 rounded-lg text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>

        <div className="flex-1 overflow-auto p-6">
          {loading ? (
            <div className="py-12 text-center text-sm text-slate-500">Loading CV...</div>
          ) : viewMode === 'file' && isPdf && fileUrl ? (
            <iframe
              src={fileUrl}
              title={filename}
              className="w-full h-[65vh] rounded-lg border border-slate-200 dark:border-slate-800"
            />
          ) : (
            <pre className="whitespace-pre-wrap font-sans text-sm leading-relaxed text-slate-700 dark:text-slate-300 bg-slate-50 dark:bg-slate-950 rounded-xl p-5 border border-slate-200 dark:border-slate-800">
              {text}
            </pre>
          )}
        </div>
      </div>
    </div>
  );
};
