import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from 'recharts';
import { Briefcase, CheckCircle2, FileText, TrendingUp, Users } from 'lucide-react';
import { api } from '@/services/api';
import { DashboardAnalytics } from '@/types';

export const DashboardPage: React.FC = () => {
  const { data: stats, isLoading } = useQuery({
    queryKey: ['dashboard-analytics'],
    queryFn: async () => (await api.get<DashboardAnalytics>('/analytics/dashboard')).data,
  });

  const { data: funnel } = useQuery({
    queryKey: ['recruitment-funnel'],
    queryFn: async () => (await api.get<{ stage: string; count: number }[]>('/analytics/recruitment-funnel')).data,
  });

  const cards = [
    { label: 'Active Jobs', value: stats?.total_jobs ?? 0, icon: Briefcase, color: 'text-indigo-600 bg-indigo-50 dark:bg-indigo-950/50' },
    { label: 'Total Applicants', value: stats?.total_applicants ?? 0, icon: Users, color: 'text-sky-600 bg-sky-50 dark:bg-sky-950/50' },
    { label: 'Resumes Processed', value: stats?.resumes_processed ?? 0, icon: FileText, color: 'text-violet-600 bg-violet-50 dark:bg-violet-950/50' },
    { label: 'Shortlisted', value: stats?.candidates_shortlisted ?? 0, icon: CheckCircle2, color: 'text-emerald-600 bg-emerald-50 dark:bg-emerald-950/50' },
    { label: 'Avg Match Score', value: `${stats?.average_match_score ?? 0}%`, icon: TrendingUp, color: 'text-amber-600 bg-amber-50 dark:bg-amber-950/50' },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
          Recruitment Overview
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Real-time hiring metrics, pipeline funnel, and AI screening activity.
        </p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        {cards.map(({ label, value, icon: Icon, color }) => (
          <div
            key={label}
            className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 shadow-sm"
          >
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-slate-500 dark:text-slate-400">{label}</span>
              <span className={`p-2 rounded-lg ${color}`}>
                <Icon className="h-4 w-4" />
              </span>
            </div>
            <div className="mt-3 text-2xl font-bold text-slate-900 dark:text-white">
              {isLoading ? '—' : value}
            </div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-sm">
          <h2 className="text-base font-semibold mb-4">Recruitment Pipeline Funnel</h2>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={funnel || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="stage" tick={{ fontSize: 11 }} interval={0} angle={-20} textAnchor="end" height={60} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#4f46e5" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-sm">
          <h2 className="text-base font-semibold mb-4">Recent Activity</h2>
          <div className="space-y-3">
            {(stats?.recent_activities || []).length === 0 ? (
              <p className="text-sm text-slate-500">No recent activity yet.</p>
            ) : (
              stats?.recent_activities.map((act) => (
                <div key={act.id} className="flex items-start justify-between border-b border-slate-100 dark:border-slate-800 pb-2.5 last:border-0">
                  <div>
                    <div className="text-sm font-medium text-slate-800 dark:text-slate-200">
                      {act.action}
                    </div>
                    <div className="text-xs text-slate-500">{act.resource_type}</div>
                  </div>
                  <span className="text-xs text-slate-400">
                    {new Date(act.created_at).toLocaleDateString()}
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
