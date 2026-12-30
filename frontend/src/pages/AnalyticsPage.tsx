import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { PieChart, Pie, Cell, Tooltip, ResponsiveContainer } from 'recharts';
import { Download } from 'lucide-react';
import { api } from '@/services/api';
import { Job } from '@/types';

const COLORS = ['#10b981', '#4f46e5', '#f59e0b', '#ef4444'];

export const AnalyticsPage: React.FC = () => {
  const [selectedJobId, setSelectedJobId] = useState('');

  const { data: jobsData } = useQuery({
    queryKey: ['jobs'],
    queryFn: async () => (await api.get<{ items: Job[] }>('/jobs')).data,
  });
  const activeJobId = selectedJobId || jobsData?.items?.[0]?.id || '';

  const { data: jobStats } = useQuery({
    queryKey: ['job-analytics', activeJobId],
    enabled: Boolean(activeJobId),
    queryFn: async () => (await api.get(`/analytics/jobs/${activeJobId}`)).data,
  });

  const pieData = jobStats?.tier_distribution
    ? Object.entries(jobStats.tier_distribution).map(([name, value]) => ({ name, value }))
    : [];

  const downloadExport = async (type: 'csv' | 'pdf') => {
    const resp = await api.get(`/analytics/export/${activeJobId}/${type}`, { responseType: 'blob' });
    const url = window.URL.createObjectURL(new Blob([resp.data]));
    const a = document.createElement('a');
    a.href = url;
    a.download = `screening_${activeJobId}.${type}`;
    a.click();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Analytics & Reports</h1>
          <p className="text-sm text-slate-500">Screening distribution, skill gap insights, and CSV/PDF exports.</p>
        </div>
        <div className="flex items-center gap-2">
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
          {activeJobId && (
            <>
              <button
                onClick={() => downloadExport('csv')}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 dark:border-slate-700 px-3 py-2 text-xs font-medium"
              >
                <Download className="h-3.5 w-3.5" /> CSV
              </button>
              <button
                onClick={() => downloadExport('pdf')}
                className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 text-white px-3 py-2 text-xs font-medium"
              >
                <Download className="h-3.5 w-3.5" /> PDF
              </button>
            </>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-sm">
          <h2 className="font-semibold mb-4">Candidate Match Tier Distribution</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={pieData} dataKey="value" nameKey="name" cx="50%" cy="50%" outerRadius={85} label>
                  {pieData.map((_, i) => (
                    <Cell key={i} fill={COLORS[i % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-sm">
          <h2 className="font-semibold mb-4">Top Missing Skills (Skill Gaps)</h2>
          <div className="space-y-3">
            {(jobStats?.top_skill_gaps || []).length === 0 ? (
              <p className="text-sm text-slate-500">No skill gap data available yet.</p>
            ) : (
              jobStats.top_skill_gaps.map((g: { skill: string; count: number }) => (
                <div key={g.skill} className="flex items-center justify-between text-sm">
                  <span>{g.skill}</span>
                  <span className="rounded-full bg-rose-50 dark:bg-rose-950/60 px-2.5 py-0.5 text-xs font-medium text-rose-700 dark:text-rose-300">
                    {g.count} candidate(s)
                  </span>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
