import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '@/services/api';

export const SettingsPage: React.FC = () => {
  const qc = useQueryClient();
  const [inviteEmail, setInviteEmail] = useState('');
  const [inviteName, setInviteName] = useState('');
  const [inviteRole, setInviteRole] = useState('recruiter');
  const [invitePassword, setInvitePassword] = useState('');

  const { data: org } = useQuery({
    queryKey: ['org-current'],
    queryFn: async () => (await api.get('/organizations/current')).data,
  });

  const { data: members } = useQuery({
    queryKey: ['org-members'],
    queryFn: async () => (await api.get('/organizations/members')).data,
  });

  const { data: aiSettings } = useQuery({
    queryKey: ['org-ai-settings'],
    queryFn: async () => (await api.get('/organizations/ai-settings')).data,
  });

  const inviteMutation = useMutation({
    mutationFn: async () => {
      await api.post('/organizations/members', {
        email: inviteEmail,
        full_name: inviteName,
        role: inviteRole,
        password: invitePassword,
      });
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['org-members'] });
      setInviteEmail('');
      setInviteName('');
      setInvitePassword('');
    },
  });

  const updateProviderMutation = useMutation({
    mutationFn: async (primary_provider: string) => {
      await api.put('/organizations/ai-settings', { primary_provider });
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ['org-ai-settings'] }),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Organization & AI Settings</h1>
        <p className="text-sm text-slate-500">Manage company profile, team RBAC roles, and LLM provider configuration.</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-sm space-y-3">
          <h2 className="font-semibold">Company Profile</h2>
          <div className="text-sm"><span className="text-slate-500">Name:</span> {org?.name}</div>
          <div className="text-sm"><span className="text-slate-500">Slug:</span> {org?.slug}</div>
          <div className="text-sm"><span className="text-slate-500">Plan:</span> <span className="capitalize">{org?.subscription_tier}</span></div>
        </div>

        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-sm space-y-3">
          <h2 className="font-semibold">AI Provider Configuration</h2>
          <div className="text-xs text-slate-500">Primary LLM Provider</div>
          <select
            value={aiSettings?.primary_provider || 'gemini'}
            onChange={(e) => updateProviderMutation.mutate(e.target.value)}
            className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
          >
            <option value="gemini">Google Gemini (gemini-2.5-flash / pro)</option>
            <option value="openai">OpenAI (gpt-4o-mini)</option>
            <option value="anthropic">Anthropic Claude (claude-3-5-sonnet)</option>
          </select>
        </div>
      </div>

      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-sm space-y-4">
        <h2 className="font-semibold">Team Members</h2>
        <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
          <input
            placeholder="Full Name"
            value={inviteName}
            onChange={(e) => setInviteName(e.target.value)}
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
          />
          <input
            placeholder="Email"
            type="email"
            value={inviteEmail}
            onChange={(e) => setInviteEmail(e.target.value)}
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
          />
          <select
            value={inviteRole}
            onChange={(e) => setInviteRole(e.target.value)}
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
          >
            <option value="recruiter">Recruiter</option>
            <option value="hiring_manager">Hiring Manager</option>
            <option value="company_admin">Company Admin</option>
          </select>
          <div className="flex gap-2">
            <input
              placeholder="Temp Password"
              type="password"
              value={invitePassword}
              onChange={(e) => setInvitePassword(e.target.value)}
              className="flex-1 min-w-0 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
            />
            <button
              onClick={() => inviteMutation.mutate()}
              disabled={!inviteEmail || !inviteName || invitePassword.length < 8}
              className="rounded-lg bg-indigo-600 text-white px-4 py-2 text-sm font-medium disabled:opacity-40"
            >
              Add
            </button>
          </div>
        </div>

        <div className="divide-y divide-slate-200 dark:divide-slate-800">
          {(members || []).map((m: any) => (
            <div key={m.id} className="flex items-center justify-between py-3 text-sm">
              <div>
                <div className="font-medium">{m.full_name}</div>
                <div className="text-xs text-slate-500">{m.email}</div>
              </div>
              <span className="rounded-full bg-slate-100 dark:bg-slate-800 px-2.5 py-0.5 text-xs capitalize">
                {m.role.replace('_', ' ')}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
