import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Briefcase, Pencil, Plus, Sparkles, Trash2 } from 'lucide-react';
import { api } from '@/services/api';
import { Job } from '@/types';

const TECHNICAL_DEPARTMENTS = [
  'Engineering',
  'Software Development',
  'IT',
  'Data & AI',
  'Cybersecurity',
  'DevOps',
  'Quality Assurance',
  'Product',
  'Platform',
  'Security',
  'Mobile',
  'AI & Data',
];

const NON_TECHNICAL_DEPARTMENTS = [
  'Finance',
  'Marketing',
  'Sales',
  'Human Resources',
  'Operations',
  'Administration',
  'Customer Service',
  'Management',
  'Manager',
];

const JOB_TITLE_SUGGESTIONS: Record<string, string[]> = {
  Finance: [
    'Accountant',
    'Financial Analyst',
    'Finance Manager',
    'Senior Accountant',
    'Payroll Specialist',
    'Tax Analyst',
    'Auditor',
    'Accounts Payable Specialist',
    'Accounts Receivable Specialist',
    'Budget Analyst',
    'Credit Analyst',
    'Treasury Analyst',
  ],
  Marketing: [
    'Marketing Manager',
    'Digital Marketing Specialist',
    'SEO Specialist',
    'Content Marketing Manager',
    'Brand Manager',
    'Social Media Manager',
    'Marketing Executive',
    'Product Marketing Manager',
    'Growth Marketing Manager',
    'Marketing Analyst',
    'Email Marketing Specialist',
    'Public Relations Manager',
  ],
  Sales: [
    'Sales Manager',
    'Sales Executive',
    'Account Executive',
    'Business Development Manager',
    'Sales Representative',
    'Inside Sales Representative',
    'Regional Sales Manager',
    'Key Account Manager',
    'Sales Analyst',
    'Territory Sales Manager',
    'B2B Sales Executive',
    'Customer Success Manager',
  ],
};

export const JobsPage: React.FC = () => {
  const qc = useQueryClient();
  const [showModal, setShowModal] = useState(false);
  const [editingJob, setEditingJob] = useState<Job | null>(null);
  const [title, setTitle] = useState('');
  const [department, setDepartment] = useState('');
  const [seniorityLevel, setSeniorityLevel] = useState('mid');
  const [employmentType, setEmploymentType] = useState('full_time');
  const [status, setStatus] = useState<'draft' | 'open' | 'paused' | 'closed'>('open');
  const [minExp, setMinExp] = useState(3);
  const [description, setDescription] = useState('');
  const [requiredSkills, setRequiredSkills] = useState('');
  const [preferredSkills, setPreferredSkills] = useState('');
  const [generating, setGenerating] = useState(false);

  const { data, isLoading } = useQuery({
    queryKey: ['jobs'],
    queryFn: async () => (await api.get<{ items: Job[] }>('/jobs', { params: { page_size: 100 } })).data,
  });

  const resetForm = () => {
    setEditingJob(null);
    setTitle('');
    setDepartment('');
    setSeniorityLevel('mid');
    setEmploymentType('full_time');
    setStatus('open');
    setMinExp(3);
    setDescription('');
    setRequiredSkills('');
    setPreferredSkills('');
  };

  const openCreateModal = () => {
    resetForm();
    setShowModal(true);
  };

  const openEditModal = (job: Job) => {
    setEditingJob(job);
    setTitle(job.title);
    setDepartment(job.department || 'Engineering');
    setSeniorityLevel(job.seniority_level || 'mid');
    setEmploymentType(job.employment_type || 'full_time');
    setStatus(job.status || 'open');
    setMinExp(job.min_experience_years ?? 0);
    setDescription(job.description || '');
    setRequiredSkills((job.required_skills || []).join(', '));
    setPreferredSkills((job.preferred_skills || []).join(', '));
    setShowModal(true);
  };

  const saveMutation = useMutation({
    mutationFn: async () => {
      const payload = {
        title,
        department,
        seniority_level: seniorityLevel,
        employment_type: employmentType,
        status,
        min_experience_years: Number(minExp),
        description,
        required_skills: requiredSkills.split(',').map((s) => s.trim()).filter(Boolean),
        preferred_skills: preferredSkills.split(',').map((s) => s.trim()).filter(Boolean),
      };
      if (editingJob) {
        await api.put(`/jobs/${editingJob.id}`, payload);
      } else {
        await api.post('/jobs', payload);
      }
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['jobs'] });
      qc.invalidateQueries({ queryKey: ['dashboard-analytics'] });
      setShowModal(false);
      resetForm();
    },
  });

  const deleteMutation = useMutation({
    mutationFn: async (jobId: string) => {
      await api.delete(`/jobs/${jobId}`);
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['jobs'] });
      qc.invalidateQueries({ queryKey: ['dashboard-analytics'] });
    },
  });

  const handleDelete = (job: Job) => {
    if (window.confirm(`Delete job "${job.title}"? This action cannot be undone.`)) {
      deleteMutation.mutate(job.id);
    }
  };

  const handleAIGenerate = async () => {
    if (!description || description.length < 20) return;
    setGenerating(true);
    try {
      const { data: gen } = await api.post('/jobs/generate-structure', {
        natural_language_description: description,
      });
      if (gen.title && !title) setTitle(gen.title);
      if (gen.department) setDepartment(gen.department);
      if (gen.seniority_level) setSeniorityLevel(gen.seniority_level);
      if (gen.employment_type) setEmploymentType(gen.employment_type);
      if (gen.min_experience_years !== undefined) setMinExp(gen.min_experience_years);
      if (gen.required_skills?.length) setRequiredSkills(gen.required_skills.join(', '));
      if (gen.preferred_skills?.length) setPreferredSkills(gen.preferred_skills.join(', '));
    } finally {
      setGenerating(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Job Vacancies</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Create, update, or delete jobs and extract structured requirements using Gemini AI.
          </p>
        </div>
        <button
          onClick={openCreateModal}
          className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white px-4 py-2 text-sm font-medium"
        >
          <Plus className="h-4 w-4" />
          New Job
        </button>
      </div>

      {isLoading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {[1, 2].map((i) => (
            <div key={i} className="h-36 rounded-xl bg-slate-200 dark:bg-slate-800 animate-pulse" />
          ))}
        </div>
      ) : (data?.items || []).length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 dark:border-slate-700 p-12 text-center">
          <Briefcase className="h-10 w-10 mx-auto text-slate-400 mb-3" />
          <h3 className="font-semibold">No jobs created yet</h3>
          <p className="text-sm text-slate-500 mt-1">Create your first job vacancy to start screening resumes.</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {data?.items.map((job) => (
            <div
              key={job.id}
              className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 shadow-sm flex flex-col justify-between"
            >
              <div>
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <h3 className="font-semibold text-lg text-slate-900 dark:text-white">{job.title}</h3>
                    <div className="flex flex-wrap items-center gap-3 text-xs text-slate-500 mt-1">
                      <span>{job.department || 'General'}</span>
                      <span className="capitalize">{job.seniority_level}</span>
                      <span>{job.min_experience_years}+ yrs exp</span>
                    </div>
                  </div>
                  <span className="rounded-full bg-emerald-50 dark:bg-emerald-950/60 px-2.5 py-0.5 text-xs font-medium text-emerald-700 dark:text-emerald-300 capitalize shrink-0">
                    {job.status}
                  </span>
                </div>
                <div className="mt-4 flex flex-wrap gap-1.5">
                  {job.required_skills.slice(0, 6).map((skill) => (
                    <span
                      key={skill}
                      className="rounded-md bg-slate-100 dark:bg-slate-800 px-2 py-0.5 text-xs font-medium text-slate-700 dark:text-slate-300"
                    >
                      {skill}
                    </span>
                  ))}
                </div>
              </div>

              <div className="mt-4 pt-3 border-t border-slate-100 dark:border-slate-800 flex items-center justify-end gap-2">
                <button
                  onClick={() => openEditModal(job)}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 dark:border-slate-700 px-3 py-1.5 text-xs font-medium hover:bg-slate-50 dark:hover:bg-slate-800"
                >
                  <Pencil className="h-3.5 w-3.5" /> Edit
                </button>
                <button
                  onClick={() => handleDelete(job)}
                  disabled={deleteMutation.isPending}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-rose-200 dark:border-rose-900 px-3 py-1.5 text-xs font-medium text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40 disabled:opacity-40"
                >
                  <Trash2 className="h-3.5 w-3.5" /> Delete
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="scrollbar-none w-full max-w-2xl rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-6 shadow-xl max-h-[90vh] overflow-y-auto">
            <h2 className="text-lg font-bold mb-4">
              {editingJob ? `Edit Job: ${editingJob.title}` : 'Create Job Vacancy'}
            </h2>
            <div className="space-y-4">
              <div>
                <div className="flex items-center justify-between mb-1">
                  <label className="text-sm font-medium">Job Description</label>
                  <button
                    type="button"
                    onClick={handleAIGenerate}
                    disabled={generating || description.length < 20}
                    className="inline-flex items-center gap-1.5 text-xs font-medium text-indigo-600 hover:text-indigo-500 disabled:opacity-40"
                  >
                    <Sparkles className="h-3.5 w-3.5" />
                    {generating ? 'Extracting...' : 'AI Extract Requirements'}
                  </button>
                </div>
                <textarea
                  rows={4}
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Paste full job description here, then click AI Extract Requirements..."
                  className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                />
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-medium mb-1">Job Title</label>
                  <input
                    list="job-title-options"
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                    placeholder="Select or type a job title"
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                  />
                  <datalist id="job-title-options">
                    {(JOB_TITLE_SUGGESTIONS[department] || []).map((item) => (
                      <option key={item} value={item} />
                    ))}
                  </datalist>
                </div>
                <div>
                  <label className="block text-sm font-medium mb-1">Department</label>
                  <input
                    list="department-options"
                    value={department}
                    onChange={(e) => setDepartment(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                    placeholder="Select or type a department"
                  />
                  <datalist id="department-options">
                    {([
                      ...TECHNICAL_DEPARTMENTS,
                      ...NON_TECHNICAL_DEPARTMENTS,
                      ...(department &&
                      !TECHNICAL_DEPARTMENTS.includes(department) &&
                      !NON_TECHNICAL_DEPARTMENTS.includes(department)
                        ? [department]
                        : []),
                    ]).map((item) => (
                      <option key={item} value={item} />
                    ))}
                  </datalist>
                </div>
                <div>
                  <label className="block text-sm font-medium mb-1">Min Experience (Years)</label>
                  <input
                    type="number"
                    min={0}
                    step="0.5"
                    value={minExp}
                    onChange={(e) => setMinExp(Number(e.target.value))}
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium mb-1">Seniority Level</label>
                  <select
                    value={seniorityLevel}
                    onChange={(e) => setSeniorityLevel(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                  >
                    <option value="intern">Intern</option>
                    <option value="junior">Junior</option>
                    <option value="mid">Mid</option>
                    <option value="senior">Senior</option>
                  </select>
                </div>
                <div>
                  <label className="block text-sm font-medium mb-1">Status</label>
                  <select
                    value={status}
                    onChange={(e) => setStatus(e.target.value as any)}
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                  >
                    <option value="open">Open</option>
                    <option value="draft">Draft</option>
                    <option value="paused">Paused</option>
                    <option value="closed">Closed</option>
                  </select>
                </div>
              </div>
              <div>
                <label className="block text-sm font-medium mb-1">Required Skills (comma-separated)</label>
                <input
                  value={requiredSkills}
                  onChange={(e) => setRequiredSkills(e.target.value)}
                  placeholder="Python, FastAPI, PostgreSQL, Docker"
                  className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-sm font-medium mb-1">Preferred Skills (comma-separated)</label>
                <input
                  value={preferredSkills}
                  onChange={(e) => setPreferredSkills(e.target.value)}
                  placeholder="Kubernetes, Redis, Celery"
                  className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                />
              </div>
            </div>
            <div className="mt-6 flex justify-end gap-3">
              <button
                onClick={() => {
                  setShowModal(false);
                  resetForm();
                }}
                className="rounded-lg border border-slate-300 dark:border-slate-700 px-4 py-2 text-sm font-medium"
              >
                Cancel
              </button>
              <button
                onClick={() => saveMutation.mutate()}
                disabled={!title || description.length < 10 || saveMutation.isPending}
                className="rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white px-4 py-2 text-sm font-medium disabled:opacity-50"
              >
                {saveMutation.isPending
                  ? 'Saving...'
                  : editingJob
                    ? 'Save Changes'
                    : 'Create Job'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
