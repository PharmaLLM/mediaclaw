import { navItems, navPathMap } from '../../data/navItems';
import { useAppStore } from '../../store';
import type { BadgeCounts } from '../../store';
import {
  LayoutDashboard, Bot, Workflow, MessageCircle, MessageSquare,
  TrendingUp, Zap, Package, Sparkles, Settings, Users, Shield, ShieldCheck,
  BookOpen, Eye, BarChart3, Video, Stethoscope, Brain, Monitor, FileText, GitMerge,
} from 'lucide-react';
import { Link, useLocation } from 'react-router-dom';

const iconMap: Record<string, typeof LayoutDashboard> = {
  LayoutDashboard,
  Bot,
  Workflow,
  MessageCircle,
  MessageSquare,
  TrendingUp,
  Zap,
  Package,
  Sparkles,
  Settings,
  Users,
  Shield,
  ShieldCheck,
  BookOpen,
  Eye,
  BarChart3,
  Video,
  Stethoscope,
  Brain,
  FileText,
  Monitor,
  GitMerge,
};

const categoryLabels: Record<string, string> = {
  overview: '概览',
  operations: '运营',
  marketing: '营销',
  intelligence: '智能',
};

const badgeFieldMap: Record<string, keyof BadgeCounts> = {
  patient: 'pendingComments',
  'supply-chain': 'lowStock',
};

export default function Sidebar() {
  const { badges } = useAppStore();
  const location = useLocation();
  const currentPath = location.pathname.slice(1) || 'dashboard';

  const nonSystemItems = navItems.filter((item) => item.id !== 'settings');
  const systemItems = navItems.filter((item) => item.id === 'settings');

  const itemsByCategory = nonSystemItems.reduce((acc, item) => {
    if (!acc[item.category]) acc[item.category] = [];
    acc[item.category].push(item);
    return acc;
  }, {} as Record<string, typeof navItems>);

  return (
    <aside className="w-16 md:w-72 bg-white border-r border-slate-200/60 shadow-medical flex flex-col relative overflow-hidden transition-all duration-300">
      <div className="absolute top-0 left-0 w-full h-48 bg-gradient-to-br from-medical-100/40 to-health-100/20 blur-3xl pointer-events-none" />

      <div className="relative z-10 p-4 md:p-5 border-b border-slate-100">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 bg-gradient-to-br from-medical-500 to-medical-600 rounded-lg shadow-glow ring-2 ring-medical-200 flex items-center justify-center flex-shrink-0">
            <Zap size={18} className="text-white" />
          </div>
          <span className="font-display font-bold text-xl tracking-tight text-slate-900 hidden md:block">
            MediaClaw
          </span>
        </div>
      </div>

      <nav className="relative z-10 flex-1 p-3 space-y-4 overflow-y-auto">
        {Object.entries(itemsByCategory).map(([category, items]) => {
          return (
            <div key={category}>
              <div className="hidden md:block px-3 py-1.5 mb-1">
                <span className="text-[10px] uppercase tracking-wider text-slate-400 font-semibold">
                  {categoryLabels[category]}
                </span>
              </div>
              <div className="space-y-0.5">
                {items.map((item) => {
                  const Icon = iconMap[item.icon];
                  const path = navPathMap[item.id] || `/${item.id}`;
                  const isActive = currentPath === item.id || (item.id === 'dashboard' && !currentPath);
                  const badgeField = badgeFieldMap[item.id];
                  const badgeValue = badgeField ? badges[badgeField] : 0;

                  return (
                    <Link
                      key={item.id}
                      to={path}
                      className={`flex items-center gap-3 px-3 md:px-3.5 py-2.5 rounded-lg transition-all duration-200 w-full
                        ${isActive
                          ? 'bg-medical-50 text-medical-700 shadow-sm ring-1 ring-medical-200 font-medium'
                          : 'text-slate-500 hover:bg-slate-100 hover:text-slate-800'
                        }`}
                    >
                      <Icon size={20} className="flex-shrink-0" />
                      <span className="hidden md:block flex-1 text-left">{item.label}</span>
                      {badgeValue > 0 && (
                        <span className="hidden md:flex items-center justify-center w-4 h-4 bg-alert-500 text-white text-[9px] font-bold rounded-full shadow-sm">
                          {badgeValue > 9 ? '9+' : badgeValue}
                        </span>
                      )}
                    </Link>
                  );
                })}
              </div>
            </div>
          );
        })}
      </nav>

      <div className="relative z-10">
        {systemItems.length > 0 && (
          <div className="border-t border-slate-100">
            {systemItems.map((item) => {
              const Icon = iconMap[item.icon];
              const path = navPathMap[item.id] || `/${item.id}`;
              const isActive = currentPath === item.id;
              return (
                <Link
                  key={item.id}
                  to={path}
                  className={`flex items-center gap-3 px-3 md:px-3.5 py-2.5 transition-all duration-200
                    ${isActive
                      ? 'bg-medical-50 text-medical-700 shadow-sm ring-1 ring-medical-200 font-medium'
                      : 'text-slate-500 hover:bg-slate-100 hover:text-slate-800'
                    }`}
                >
                  <Icon size={20} className="flex-shrink-0" />
                  <span className="hidden md:block flex-1 text-left">{item.label}</span>
                </Link>
              );
            })}
          </div>
        )}
        <div className="flex items-center gap-3 px-3 md:px-4 py-3 border-t border-slate-100">
          <div className="w-8 h-8 rounded-full bg-gradient-to-tr from-medical-500 via-medical-400 to-health-500 border-2 border-white shadow-md ring-2 ring-medical-200 flex-shrink-0" />
          <div className="hidden md:block flex-1 min-w-0">
            <p className="text-sm font-medium text-slate-900 truncate">Admin</p>
          </div>
        </div>
      </div>
    </aside>
  );
}
