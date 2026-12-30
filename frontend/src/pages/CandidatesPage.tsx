import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Eye, Search, User } from 'lucide-react';
import { ResumePreviewModal } from '@/components/ResumePreviewModal';
import { api } from '@/services/api';
import { CandidateSummary } from '@/types';

export const CandidatesPage: React.FC = () => {
  const [search, setSearch] = useState('');
  const [skill, setSkill] = useState('');
  const [previewResume, setPreviewResume] = useState<{ id: string; name?: string } | null>(null);

  const { data: candidates, isLoading } = useQuery({
    queryKey: ['candidates', search, skill],
    queryFn: async () => {
      const params: Record<string, string> = {};
      if (search) params.search = search;
      if (skill) params.skill = skill;
      return (await api.get<CandidateSummary[]>('/candidates', { params })).data;
    },
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Candidate Directory</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Search, filter, and inspect parsed candidate profiles across your organization.
        </p>
      </div>

      <div className="flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="h-4 w-4 absolute left-3 top-3 text-slate-400" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by candidate name..."
            className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 pl-9 pr-3 py-2 text-sm"
          />
        </div>
        <input
          value={skill}
          onChange={(e) => setSkill(e.target.value)}
          placeholder="Filter by skill (e.g. Python)..."
          className="sm:w-64 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
        />
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {isLoading ? (
          <p className="text-sm text-slate-500">Loading candidates...</p>
        ) : (candidates || []).length === 0 ? (
          <div className="col-span-full rounded-xl border border-dashed border-slate-300 dark:border-slate-700 p-10 text-center text-sm text-slate-500">
            No candidates found. Upload resumes on the AI Screening page.
          </div>
        ) : (
          candidates?.map((c) => (
            <div
              key={c.id}
              className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 shadow-sm"
            >
              <div className="flex items-center gap-3">
                <div className="flex h-10 w-10 items-center justify-center rounded-full bg-indigo-50 dark:bg-indigo-950 text-indigo-600">
                  <User className="h-5 w-5" />
                </div>
                <div>
                  <h3 className="font-semibold text-slate-900 dark:text-white">{c.full_name}</h3>
                  <div className="text-xs text-slate-500">{c.email || 'No email extracted'}</div>
                </div>
              </div>
              <div className="mt-3 text-xs text-slate-500">
                Experience: <span className="font-medium text-slate-700 dark:text-slate-300">{c.total_experience_years} yrs</span>
              </div>
              <div className="mt-3 flex flex-wrap gap-1">
                {c.skills.slice(0, 6).map((s) => (
                  <span key={s} className="rounded bg-slate-100 dark:bg-slate-800 px-2 py-0.5 text-xs">
                    {s}
                  </span>
                ))}
              </div>
              {c.applications.find((a) => a.resume_id)?.resume_id && (
                <button
                  onClick={() =>
                    setPreviewResume({
                      id: c.applications.find((a) => a.resume_id)!.resume_id!,
                      name: c.full_name,
                    })
                  }
                  className="mt-4 inline-flex items-center gap-1.5 rounded-lg border border-slate-300 dark:border-slate-700 px-3 py-1.5 text-xs font-medium hover:bg-slate-50 dark:hover:bg-slate-800"
                >
                  <Eye className="h-3.5 w-3.5" /> View CV
                </button>
              )}
            </div>
          ))
        )}
      </div>

      <ResumePreviewModal
        resumeId={previewResume?.id ?? null}
        candidateName={previewResume?.name}
        onClose={() => setPreviewResume(null)}
      />
    </div>
  );
};
