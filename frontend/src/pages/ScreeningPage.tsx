import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, Eye, Play, ShieldCheck, Upload, XCircle } from 'lucide-react';
import { ResumePreviewModal } from '@/components/ResumePreviewModal';
import { api } from '@/services/api';
import { Job, ScreeningResult } from '@/types';

export const ScreeningPage: React.FC = () => {
  const qc = useQueryClient();
  const [selectedJobId, setSelectedJobId] = useState<string>('');
  const [files, setFiles] = useState<File[]>([]);
  const [minScore, setMinScore] = useState<string>('');
  const [uploadMsg, setUploadMsg] = useState<string>('');
  const [errorMsg, setErrorMsg] = useState<string>('');
  const [selectedResult, setSelectedResult] = useState<ScreeningResult | null>(null);
  const [previewResume, setPreviewResume] = useState<{ id: string; name?: string } | null>(null);

  const { data: jobsData } = useQuery({
    queryKey: ['jobs'],
    queryFn: async () => (await api.get<{ items: Job[] }>('/jobs')).data,
  });

  const activeJobId = selectedJobId || jobsData?.items?.[0]?.id || '';

  const { data: results, isLoading: loadingResults } = useQuery({
    queryKey: ['screening-results', activeJobId, minScore],
    enabled: Boolean(activeJobId),
    queryFn: async () => {
      const params: Record<string, string> = {};
      if (minScore) params.min_score = minScore;
      return (await api.get<ScreeningResult[]>(`/screening/${activeJobId}/results`, { params })).data;
    },
  });

  const uploadSelectedFiles = async () => {
    if (!activeJobId || files.length === 0) return null;
    const formData = new FormData();
    files.forEach((f) => formData.append('files', f));
    formData.append('job_id', activeJobId);
    const { data } = await api.post('/resumes/bulk-upload', formData, {
      headers: { 'Content-Type': undefined },
    });
    return data;
  };

  const uploadMutation = useMutation({
    mutationFn: uploadSelectedFiles,
    onSuccess: (data) => {
      setErrorMsg('');
      setFiles([]);
      if (data?.total_failed > 0) {
        const errs = data.failed.map((f: any) => `${f.filename}: ${f.error}`).join('; ');
        setErrorMsg(`Failed to upload ${data.total_failed} file(s): ${errs}`);
      }
      setUploadMsg(`Uploaded ${data?.total_uploaded ?? 0} resume(s). Ready to run AI screening.`);
    },
    onError: (err: any) => {
      setErrorMsg(err?.response?.data?.detail || 'Resume upload failed.');
    },
  });

  const screenMutation = useMutation({
    mutationFn: async () => {
      setErrorMsg('');
      if (files.length > 0) {
        const upData = await uploadSelectedFiles();
        setFiles([]);
        if (upData?.total_failed > 0) {
          const errs = upData.failed.map((f: any) => `${f.filename}: ${f.error}`).join('; ');
          setErrorMsg(`Some uploads failed: ${errs}`);
        }
      }
      return (await api.post(`/screening/${activeJobId}/start`, { run_async: false })).data;
    },
    onSuccess: (session) => {
      qc.invalidateQueries({ queryKey: ['screening-results', activeJobId] });
      qc.invalidateQueries({ queryKey: ['candidates'] });
      setUploadMsg(
        `AI screening completed: ${session?.processed_candidates ?? 0} candidate(s) evaluated and ranked.`
      );
    },
    onError: (err: any) => {
      setErrorMsg(err?.response?.data?.detail || 'AI screening failed.');
    },
  });

  const shortlistMutation = useMutation({
    mutationFn: async (candidateId: string) => {
      await api.post(`/candidates/${candidateId}/shortlist`, { job_id: activeJobId });
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['candidates'] });
    },
  });

  const rejectMutation = useMutation({
    mutationFn: async ({ candidateId, reason }: { candidateId: string; reason: string }) => {
      await api.post(`/candidates/${candidateId}/reject`, { job_id: activeJobId, reason });
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['candidates'] });
    },
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">AI Resume Screening</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Upload PDF/DOCX resumes and evaluate candidates with evidence-backed Gemini AI scoring.
          </p>
        </div>
        <select
          value={activeJobId}
          onChange={(e) => setSelectedJobId(e.target.value)}
          className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3.5 py-2 text-sm font-medium"
        >
          {(jobsData?.items || []).map((j) => (
            <option key={j.id} value={j.id}>
              {j.title}
            </option>
          ))}
        </select>
      </div>

      {/* Upload & Run Bar */}
      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-sm">
        <div className="flex flex-col md:flex-row items-center justify-between gap-4">
          <label className="flex-1 w-full cursor-pointer rounded-xl border-2 border-dashed border-slate-300 dark:border-slate-700 p-6 text-center hover:border-indigo-500 transition-colors">
            <Upload className="h-6 w-6 mx-auto text-indigo-600 mb-2" />
            <div className="text-sm font-medium">
              {files.length > 0
                ? `${files.length} file(s) selected: ${files.map((f) => f.name).join(', ')}`
                : 'Click to select PDF or DOCX resumes (single or bulk)'}
            </div>
            <input
              type="file"
              multiple
              accept=".pdf,.docx"
              className="hidden"
              onChange={(e) => setFiles(Array.from(e.target.files || []))}
            />
          </label>
          <div className="flex flex-col sm:flex-row gap-3 shrink-0">
            <button
              onClick={() => uploadMutation.mutate()}
              disabled={!activeJobId || files.length === 0 || uploadMutation.isPending}
              className="rounded-lg border border-slate-300 dark:border-slate-700 px-4 py-2.5 text-sm font-medium hover:bg-slate-50 dark:hover:bg-slate-800 disabled:opacity-40"
            >
              {uploadMutation.isPending ? 'Uploading...' : 'Upload Resumes'}
            </button>
            <button
              onClick={() => screenMutation.mutate()}
              disabled={!activeJobId || screenMutation.isPending}
              className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white px-5 py-2.5 text-sm font-medium disabled:opacity-40"
            >
              <Play className="h-4 w-4" />
              {screenMutation.isPending ? 'Screening...' : 'Run AI Screening'}
            </button>
          </div>
        </div>
        {uploadMsg && (
          <div className="mt-3 text-sm text-emerald-600 dark:text-emerald-400 font-medium">{uploadMsg}</div>
        )}
        {errorMsg && (
          <div className="mt-2 text-sm text-rose-600 dark:text-rose-400 font-medium">{errorMsg}</div>
        )}
      </div>

      {/* Results Table */}
      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 shadow-sm overflow-hidden">
        <div className="flex items-center justify-between border-b border-slate-200 dark:border-slate-800 px-6 py-4">
          <h2 className="font-semibold">Ranked Candidates</h2>
          <input
            type="number"
            min={0}
            max={100}
            placeholder="Min score..."
            value={minScore}
            onChange={(e) => setMinScore(e.target.value)}
            className="w-36 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-1.5 text-sm"
          />
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 dark:bg-slate-800/50 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-6 py-3">Candidate</th>
                <th className="px-6 py-3">Match Score</th>
                <th className="px-6 py-3">Tier</th>
                <th className="px-6 py-3">Matched Skills</th>
                <th className="px-6 py-3">Recommendation</th>
                <th className="px-6 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {loadingResults ? (
                <tr>
                  <td colSpan={6} className="px-6 py-8 text-center text-slate-500">
                    Loading screening results...
                  </td>
                </tr>
              ) : (results || []).length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-6 py-8 text-center text-slate-500">
                    No screening results yet. Upload resumes and click Run AI Screening.
                  </td>
                </tr>
              ) : (
                results?.map((r) => (
                  <tr key={r.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                    <td className="px-6 py-4">
                      <button
                        onClick={() => setSelectedResult(r)}
                        className="font-medium text-indigo-600 hover:underline text-left"
                      >
                        {r.candidate_name || 'Candidate'}
                      </button>
                      <div className="text-xs text-slate-500">{r.candidate_email}</div>
                    </td>
                    <td className="px-6 py-4 font-bold text-slate-900 dark:text-white">
                      {r.overall_score}%
                    </td>
                    <td className="px-6 py-4">
                      <span className="rounded-full bg-indigo-50 dark:bg-indigo-950/60 px-2.5 py-0.5 text-xs font-medium text-indigo-700 dark:text-indigo-300">
                        {r.match_tier}
                      </span>
                    </td>
                    <td className="px-6 py-4">
                      <div className="flex flex-wrap gap-1">
                        {r.matched_skills.slice(0, 4).map((s) => (
                          <span key={s} className="rounded bg-emerald-50 dark:bg-emerald-950/40 px-1.5 py-0.5 text-xs text-emerald-700 dark:text-emerald-300">
                            {s}
                          </span>
                        ))}
                      </div>
                    </td>
                    <td className="px-6 py-4 text-xs font-medium">
                      {r.human_override_recommendation || r.recommendation}
                    </td>
                    <td className="px-6 py-4 text-right space-x-2">
                      {r.resume_id && (
                        <button
                          onClick={() => setPreviewResume({ id: r.resume_id!, name: r.candidate_name })}
                          title="View CV"
                          className="inline-flex items-center gap-1 rounded-md border border-slate-300 dark:border-slate-700 px-2.5 py-1 text-xs font-medium text-slate-700 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
                        >
                          <Eye className="h-3.5 w-3.5" /> View CV
                        </button>
                      )}
                      <button
                        onClick={() => shortlistMutation.mutate(r.candidate_id)}
                        title="Shortlist"
                        className="inline-flex items-center gap-1 rounded-md bg-emerald-50 dark:bg-emerald-950/50 px-2.5 py-1 text-xs font-medium text-emerald-700 dark:text-emerald-300 hover:bg-emerald-100"
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" /> Shortlist
                      </button>
                      <button
                        onClick={() => {
                          const reason = window.prompt('Enter human-reviewed rejection reason:');
                          if (reason && reason.length >= 5) {
                            rejectMutation.mutate({ candidateId: r.candidate_id, reason });
                          }
                        }}
                        title="Reject"
                        className="inline-flex items-center gap-1 rounded-md bg-rose-50 dark:bg-rose-950/50 px-2.5 py-1 text-xs font-medium text-rose-700 dark:text-rose-300 hover:bg-rose-100"
                      >
                        <XCircle className="h-3.5 w-3.5" /> Reject
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Explainable Report Drawer/Modal */}
      {selectedResult && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-2xl rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-6 shadow-xl max-h-[90vh] overflow-y-auto space-y-4">
            <div className="flex items-start justify-between">
              <div>
                <h3 className="text-lg font-bold">{selectedResult.candidate_name}</h3>
                <p className="text-sm text-slate-500">
                  Overall Score: <span className="font-bold text-indigo-600">{selectedResult.overall_score}%</span> ({selectedResult.match_tier})
                </p>
              </div>
              <button onClick={() => setSelectedResult(null)} className="text-sm text-slate-500 hover:text-slate-900">
                Close
              </button>
            </div>
            <p className="text-sm text-slate-700 dark:text-slate-300">{selectedResult.explanation}</p>
            <div className="grid grid-cols-2 gap-3">
              {Object.entries(selectedResult.category_scores).map(([k, v]) => (
                <div key={k} className="rounded-lg border border-slate-200 dark:border-slate-800 p-3">
                  <div className="text-xs text-slate-500 capitalize">{k.replace(/_/g, ' ')}</div>
                  <div className="text-base font-bold">{v}%</div>
                </div>
              ))}
            </div>
            <div>
              <h4 className="text-sm font-semibold mb-2 flex items-center gap-1.5">
                <ShieldCheck className="h-4 w-4 text-emerald-600" /> Verified Resume Evidence
              </h4>
              <div className="space-y-2">
                {selectedResult.evidences.map((ev) => (
                  <div key={ev.id} className="rounded-lg bg-slate-50 dark:bg-slate-800/60 p-3 text-xs">
                    <div className="font-semibold">{ev.criterion}</div>
                    <div className="text-slate-600 dark:text-slate-300 mt-0.5">{ev.claim}</div>
                    <blockquote className="mt-1 border-l-2 border-indigo-500 pl-2 italic text-slate-500">
                      "{ev.quote_from_resume}"
                    </blockquote>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}
      <ResumePreviewModal
        resumeId={previewResume?.id ?? null}
        candidateName={previewResume?.name}
        onClose={() => setPreviewResume(null)}
      />
    </div>
  );
};
