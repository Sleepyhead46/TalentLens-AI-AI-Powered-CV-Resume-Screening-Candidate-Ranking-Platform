import React, { useState } from 'react';
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  BarChart3,
  Briefcase,
  ChevronLeft,
  ChevronRight,
  GitCompare,
  Kanban,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  Settings,
  Sparkles,
  Sun,
  Users,
  X,
} from 'lucide-react';
import { useAuth } from '@/hooks/useAuth';

const NAV_ITEMS = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/jobs', label: 'Jobs', icon: Briefcase },
  { to: '/screening', label: 'AI Screening', icon: Sparkles },
  { to: '/candidates', label: 'Candidates', icon: Users },
  { to: '/compare', label: 'Compare', icon: GitCompare },
  { to: '/pipeline', label: 'Pipeline', icon: Kanban },
  { to: '/analytics', label: 'Analytics', icon: BarChart3 },
  { to: '/settings', label: 'Settings', icon: Settings },
];

export const DashboardLayout: React.FC = () => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [dark, setDark] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);

  const toggleDark = () => {
    setDark((prev) => {
      const next = !prev;
      document.documentElement.classList.toggle('dark', next);
      return next;
    });
  };

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  const SidebarContent: React.FC<{ collapsed?: boolean }> = ({ collapsed = false }) => (
    <div className="flex h-full flex-col justify-between p-4">
      <div>
        <Link
          to="/"
          className={`flex items-center gap-2.5 px-2 py-3 mb-6 ${collapsed ? 'justify-center' : ''}`}
        >
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-600 text-white font-bold shadow-sm">
            TL
          </div>
          {!collapsed && (
            <div>
              <div className="text-sm font-semibold tracking-tight text-slate-900 dark:text-white">
                TalentLens AI
              </div>
              <div className="text-xs text-slate-500 dark:text-slate-400 truncate max-w-[140px]">
                {user?.organization_name}
              </div>
            </div>
          )}
        </Link>

        <nav className="space-y-1">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              onClick={() => setMobileOpen(false)}
              title={collapsed ? label : undefined}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                  isActive
                    ? 'bg-indigo-50 text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300'
                    : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800/60 dark:hover:text-slate-100'
                } ${collapsed ? 'justify-center px-0' : ''}`
              }
            >
              <Icon className="h-4 w-4 shrink-0" />
              {!collapsed && label}
            </NavLink>
          ))}
        </nav>
      </div>

      <div className="border-t border-slate-200 dark:border-slate-800 pt-4 space-y-2">
        {!collapsed && (
          <div className="px-3 py-1.5">
            <div className="text-sm font-medium text-slate-900 dark:text-slate-100 truncate">
              {user?.full_name}
            </div>
            <div className="text-xs text-slate-500 dark:text-slate-400 capitalize">
              {user?.role.replace('_', ' ')}
            </div>
          </div>
        )}
        <div className={`flex items-center gap-2 px-1 ${collapsed ? 'flex-col' : ''}`}>
          <button
            onClick={toggleDark}
            className={`flex items-center justify-center gap-1.5 rounded-lg border border-slate-200 dark:border-slate-800 py-1.5 text-xs font-medium text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 ${
              collapsed ? 'w-full flex-none px-0' : 'flex-1 px-2.5'
            }`}
          >
            {dark ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />}
            {!collapsed && (dark ? 'Light' : 'Dark')}
          </button>
          <button
            onClick={handleLogout}
            className={`flex items-center justify-center gap-1.5 rounded-lg border border-slate-200 dark:border-slate-800 py-1.5 text-xs font-medium text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40 ${
              collapsed ? 'w-full flex-none px-0' : 'flex-1 px-2.5'
            }`}
          >
            <LogOut className="h-3.5 w-3.5" />
            {!collapsed && 'Logout'}
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-slate-50 dark:bg-slate-950">
      {/* Desktop Sidebar */}
      <aside
        className={`relative hidden lg:block sticky top-0 h-screen shrink-0 overflow-hidden border-r border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 transition-[width] duration-200 ${
          sidebarCollapsed ? 'w-20' : 'w-64'
        }`}
      >
        <button
          onClick={() => setSidebarCollapsed((prev) => !prev)}
          aria-label={sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          title={sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          className="absolute right-0 top-1/2 z-20 flex h-12 w-3 -translate-y-1/2 items-center justify-center rounded-l-lg border-y border-l border-slate-200 bg-white text-slate-500 shadow-sm hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800"
        >
          {sidebarCollapsed ? <ChevronRight className="h-3 w-3" /> : <ChevronLeft className="h-3 w-3" />}
        </button>
        <SidebarContent collapsed={sidebarCollapsed} />
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-slate-900/50" onClick={() => setMobileOpen(false)} />
          <aside className="relative z-10 h-screen w-64 max-w-xs overflow-hidden bg-white dark:bg-slate-900 shadow-xl">
            <button
              onClick={() => setMobileOpen(false)}
              className="absolute right-3 top-3 p-1.5 text-slate-500"
            >
              <X className="h-5 w-5" />
            </button>
            <SidebarContent />
          </aside>
        </div>
      )}

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="lg:hidden flex items-center justify-between border-b border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 px-4 py-3">
          <button onClick={() => setMobileOpen(true)} className="p-1.5 text-slate-600 dark:text-slate-300">
            <Menu className="h-5 w-5" />
          </button>
          <span className="font-semibold text-sm">TalentLens AI</span>
          <div className="w-6" />
        </header>
        <main className="flex-1 p-6 lg:p-8 max-w-7xl w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
};
