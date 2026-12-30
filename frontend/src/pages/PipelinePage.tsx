import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '@/services/api';
import { CandidateSummary, Job } from '@/types';

const STAGES = [
  'Applied',
  'Resume Processing',
  'Screening Completed',
  'Under Review',
  'Shortlisted',
  'Interview Scheduled',
  'Interview Completed',
  'Selected',
  'Rejected',
];

export const PipelinePage: React.FC = () => {
  const qc = useQueryClient();
  const [selectedJobId, setSelectedJobId] = useState('');

  const { data: jobsData } = useQuery({
    queryKey: ['jobs'],
    queryFn: async () => (await api.get<{ items: Job[] }>('/jobs')).data,
  });
  const activeJobId = selectedJobId || jobsData?.items?.[0]?.id || '';

  const { data: candidates } = useQuery({
    queryKey: ['pipeline-candidates', activeJobId],
    enabled: Boolean(activeJobId),
    queryFn: async () => (await api.get<CandidateSummary[]>('/candidates', { params: { job_id: activeJobId } })).data,
  });

  const moveMutation = useMutation({
    mutationFn: async ({ candidateId, stage }: { candidateId: string; stage: string }) => {
      await api.post(`/candidates/${candidateId}/stage`, { job_id: activeJobId, stage });
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ['pipeline-candidates', activeJobId] }),
  });

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Recruitment Pipeline</h1>
          <p className="text-sm text-slate-500">Move candidates across hiring stages with full audit history.</p>
        </div>
        <select
          value={activeJobId}
          onChange={(e) => setSelectedJobId(e.target.value)}
          className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
        >
          {(jobsData?.items || []).map((j) => (
            <option key={j.id} value={j.id}>
              {j.title}
            </option>
          ))}
        </select>
      </div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
        {STAGES.map((stage) => {
          const items = (candidates || []).filter((c) =>
            c.applications.some((a) => a.job_id === activeJobId && a.stage === stage)
          );
          return (
            <div
              key={stage}
              className="min-h-40 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-100/70 dark:bg-slate-900/60 p-3"
            >
              <div className="flex items-center justify-between mb-3 px-1">
                <span className="text-xs font-semibold text-slate-700 dark:text-slate-300">{stage}</span>
                <span className="rounded-full bg-white dark:bg-slate-800 px-2 py-0.5 text-xs font-medium">
                  {items.length}
                </span>
              </div>
              <div className="space-y-2.5">
                {items.map((c) => (
                  <div
                    key={c.id}
                    className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-3 shadow-sm space-y-2"
                  >
                    <div className="font-medium text-sm">{c.full_name}</div>
                    <div className="text-xs text-slate-500">{c.total_experience_years} yrs exp</div>
                    <select
                      value={stage}
                      onChange={(e) => moveMutation.mutate({ candidateId: c.id, stage: e.target.value })}
                      className="w-full rounded border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 px-2 py-1 text-xs"
                    >
                      {STAGES.map((s) => (
                        <option key={s} value={s}>
                          {s}
                        </option>
                      ))}
                    </select>
                  </div>
                ))}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
