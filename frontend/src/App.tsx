import { lazy, Suspense, useEffect } from 'react';
import { createBrowserRouter, RouterProvider, Routes, Route, Navigate } from 'react-router-dom';
import ErrorBoundary from './components/ErrorBoundary';
import ToastContainer from './components/ToastContainer';
import { useAppStore } from './store';
import { ContentLibrary, ReviewQueue, SessionGate, Workbench } from './editorial/Workspace';
import { ContentEditor, NewContent } from './editorial/ContentEditor';
import { AdminConsole, TaskCenter } from './editorial/Management';
import { Performance } from './editorial/Performance';
import type { Member } from './services/editorial';

const PatientPage = lazy(() => import('./pages/PatientPage'));
const DashboardPage = lazy(() => import('./pages/DashboardPage'));
const ChatPage = lazy(() => import('./pages/ChatPage'));
const SettingsPage = lazy(() => import('./pages/SettingsPage'));
const CompliancePage = lazy(() => import('./pages/CompliancePage'));
const ContentPage = lazy(() => import('./pages/ContentPage'));
const CompetitorPage = lazy(() => import('./pages/CompetitorPage'));
const ContentOptimizerPage = lazy(() => import('./pages/ContentOptimizerPage'));
const PharmacyPage = lazy(() => import('./pages/PharmacyPage'));
const ExecutionPage = lazy(() => import('./pages/ExecutionPage'));
const ReportsPage = lazy(() => import('./pages/ReportsPage'));
const CollaborationPage = lazy(() => import('./pages/CollaborationPage'));
const ApprovalPage = lazy(() => import('./pages/ApprovalPage'));
const KnowledgeBasePage = lazy(() => import('./pages/KnowledgeBasePage'));
const ObservabilityPage = lazy(() => import('./pages/ObservabilityPage'));
const DoctorPage = lazy(() => import('./pages/DoctorPage'));
const AIContentPage = lazy(() => import('./pages/AIContentPage'));
const BrainDashboardPage = lazy(() => import('./pages/BrainDashboardPage'));
const CompetitorMonitorPage = lazy(() => import('./pages/CompetitorMonitorPage'));
const AttributionPage = lazy(() => import('./pages/AttributionPage'));

function AppContent() {
  return (
    <ErrorBoundary>
      <SessionGate>{member => <WorkspaceRoutes member={member} />}</SessionGate>
    </ErrorBoundary>
  );
}

function WorkspaceRoutes({ member }: { member: Member }) {
  const admin = member.role === 'admin';
  useEffect(() => {
    if (admin) {
      void useAppStore.getState().fetchBadges();
      void useAppStore.getState().fetchAgents();
    }
  }, [admin]);

  return <>
        <Suspense fallback={<div className="flex items-center justify-center h-96"><div className="text-slate-400 animate-pulse">加载中...</div></div>}>
          <Routes>
            <Route path="/" element={<Navigate to="/dashboard" replace />} />
            <Route path="/dashboard" element={admin ? <DashboardPage /> : <Navigate to="/content-workbench" replace />} />
            <Route path="/content-workbench" element={<Workbench member={member} />} />
            <Route path="/content-factory" element={<ContentLibrary member={member} />} />
            <Route path="/content-factory/new" element={member.role === 'operator' ? <NewContent /> : <Navigate to="/content-factory" replace />} />
            <Route path="/content-factory/:scriptId" element={<ContentEditor member={member} />} />
            <Route path="/approval" element={<ReviewQueue member={member} />} />
            <Route path="/tasks" element={<TaskCenter />} />
            <Route path="/performance" element={<Performance />} />
            <Route path="/content" element={<Navigate to="/content-factory" replace />} />
            {admin && <>
            <Route path="/admin" element={<AdminConsole member={member} />} />
            <Route path="/ai-agent" element={<ChatPage />} />
            <Route path="/patient" element={<PatientPage />} />
            <Route path="/compliance" element={<CompliancePage />} />
            <Route path="/product-analysis" element={<CompetitorPage />} />
            <Route path="/ad-optimization" element={<ContentOptimizerPage />} />
            <Route path="/supply-chain" element={<PharmacyPage />} />
            <Route path="/doctor" element={<DoctorPage />} />
            <Route path="/execution" element={<ExecutionPage />} />
            <Route path="/collaboration" element={<CollaborationPage />} />
            <Route path="/legacy-approval" element={<ApprovalPage />} />
            <Route path="/legacy-content" element={<ContentPage />} />
            <Route path="/knowledge-base" element={<KnowledgeBasePage />} />
            <Route path="/observability" element={<ObservabilityPage />} />
            <Route path="/reports" element={<ReportsPage />} />
            <Route path="/ai-content" element={<AIContentPage />} />
            <Route path="/brain" element={<BrainDashboardPage />} />
            <Route path="/competitor-monitor" element={<CompetitorMonitorPage />} />
            <Route path="/attribution" element={<AttributionPage />} />
            <Route path="/settings" element={<SettingsPage />} />
            <Route path="/chat" element={<Navigate to="/ai-agent" replace />} />
            <Route path="/comments" element={<Navigate to="/patient" replace />} />
            <Route path="/selection" element={<Navigate to="/product-analysis" replace />} />
            <Route path="/ads" element={<Navigate to="/ad-optimization" replace />} />
            <Route path="/inventory" element={<Navigate to="/supply-chain" replace />} />
            </>}
            <Route path="*" element={<Navigate to="/dashboard" replace />} />
          </Routes>
        </Suspense>
        <ToastContainer />
  </>;
}

const router = createBrowserRouter([{ path: '*', element: <AppContent /> }]);

export default function App() {
  return <RouterProvider router={router} />;
}
