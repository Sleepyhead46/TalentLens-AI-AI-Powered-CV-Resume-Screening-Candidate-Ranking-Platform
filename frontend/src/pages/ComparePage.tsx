import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { api } from '@/services/api';
import { CandidateSummary, Job } from '@/types';

export const ComparePage: React.FC = () => {
  const [selectedJobId, setSelectedJobId] = useState('');
  const [selectedIds, setSelectedIds] = useState<string[]>([]);

  const { data: jobsData } = useQuery({
    queryKey: ['jobs'],
    queryFn: async () => (await api.get<{ items: Job[] }>('/jobs')).data,
  });
  const activeJobId = selectedJobId || jobsData?.items?.[0]?.id || '';

  const { data: candidates } = useQuery({
    queryKey: ['candidates-for-compare', activeJobId],
    enabled: Boolean(activeJobId),
    queryFn: async () => (await api.get<CandidateSummary[]>('/candidates', { params: { job_id: activeJobId } })).data,
  });

  const { data: comparison } = useQuery({
    queryKey: ['compare-candidates', activeJobId, selectedIds.join(',')],
    enabled: Boolean(activeJobId) && selectedIds.length >= 2 && selectedIds.length <= 5,
    queryFn: async () =>
      (await api.get('/candidates/compare', { params: { job_id: activeJobId, candidate_ids: selectedIds.join(',') } })).data,
  });

  const toggleCandidate = (id: string) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : prev.length < 5 ? [...prev, id] : prev
    );
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Candidate Comparison</h1>
          <p className="text-sm text-slate-500">Select 2 to 5 candidates to compare side-by-side.</p>
        </div>
        <select
          value={activeJobId}
          onChange={(e) => {
            setSelectedJobId(e.target.value);
            setSelectedIds([]);
          }}
          className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
        >
          {(jobsData?.items || []).map((j) => (
            <option key={j.id} value={j.id}>
              {j.title}
            </option>
          ))}
        </select>
      </div>

      <div className="flex flex-wrap gap-2">
        {(candidates || []).map((c) => {
          const active = selectedIds.includes(c.id);
          return (
            <button
              key={c.id}
              onClick={() => toggleCandidate(c.id)}
              className={`rounded-full px-3.5 py-1.5 text-xs font-medium border transition-colors ${
                active
                  ? 'bg-indigo-600 text-white border-indigo-600'
                  : 'bg-white dark:bg-slate-900 border-slate-300 dark:border-slate-700'
              }`}
            >
              {c.full_name}
            </button>
          );
        })}
      </div>

      {comparison?.candidates?.length >= 2 && (
        <div className="overflow-x-auto rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 shadow-sm">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 dark:bg-slate-800/50 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Criterion</th>
                {comparison.candidates.map((c: any) => (
                  <th key={c.candidate_id} className="px-4 py-3 font-semibold text-slate-900 dark:text-white">
                    {c.full_name}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              <tr>
                <td className="px-4 py-3 font-medium">Overall Score</td>
                {comparison.candidates.map((c: any) => (
                  <td key={c.candidate_id} className="px-4 py-3 font-bold text-indigo-600">
                    {c.screening?.overall_score ?? 'N/A'}%
                  </td>
                ))}
              </tr>
              <tr>
                <td className="px-4 py-3 font-medium">Experience</td>
                {comparison.candidates.map((c: any) => (
                  <td key={c.candidate_id} className="px-4 py-3">{c.total_experience_years} yrs</td>
                ))}
              </tr>
              <tr>
                <td className="px-4 py-3 font-medium">Matched Skills</td>
                {comparison.candidates.map((c: any) => (
                  <td key={c.candidate_id} className="px-4 py-3 text-xs">
                    {(c.screening?.matched_skills || []).join(', ') || '—'}
                  </td>
                ))}
              </tr>
              <tr>
                <td className="px-4 py-3 font-medium">Missing Required Skills</td>
                {comparison.candidates.map((c: any) => (
                  <td key={c.candidate_id} className="px-4 py-3 text-xs text-rose-600">
                    {(c.screening?.missing_required_skills || []).join(', ') || 'None'}
                  </td>
                ))}
              </tr>
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};
