import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider } from './contexts/AuthContext';
import { ToastProvider } from './contexts/ToastContext';
import ProtectedRoute from './components/ProtectedRoute';
import DashboardLayout from './layouts/DashboardLayout';

import LandingPage from './pages/LandingPage';
import LoginPage from './pages/auth/LoginPage';
import RegisterPage from './pages/auth/RegisterPage';

import DashboardOverview from './pages/dashboard/DashboardOverview';
import JobsList from './pages/dashboard/JobsList';
import CreateJob from './pages/dashboard/CreateJob';
import JobDetail from './pages/dashboard/JobDetail';
import UploadCVs from './pages/dashboard/UploadCVs';
import CandidatesList from './pages/dashboard/CandidatesList';
import CandidateReport from './pages/dashboard/CandidateReport';
import ShortlistExport from './pages/dashboard/ShortlistExport';

import InterviewLanding from './pages/interview/InterviewLanding';
import DeviceCheck from './pages/interview/DeviceCheck';
import InterviewSession from './pages/interview/InterviewSession';
import InterviewComplete from './pages/interview/InterviewComplete';

import NotFound from './pages/errors/NotFound';

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <ToastProvider>
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />

            <Route path="/dashboard" element={
              <ProtectedRoute><DashboardLayout /></ProtectedRoute>
            }>
              <Route index element={<DashboardOverview />} />
              <Route path="jobs" element={<JobsList />} />
              <Route path="jobs/new" element={<CreateJob />} />
              <Route path="jobs/:jobId" element={<JobDetail />} />
              <Route path="jobs/:jobId/upload" element={<UploadCVs />} />
              <Route path="jobs/:jobId/candidates" element={<CandidatesList />} />
              <Route path="jobs/:jobId/shortlist" element={<ShortlistExport />} />
              <Route path="candidates/:candidateId" element={<CandidateReport />} />
            </Route>

            <Route path="/interview/:token" element={<InterviewLanding />} />
            <Route path="/interview/:token/setup" element={<DeviceCheck />} />
            <Route path="/interview/:token/session" element={<InterviewSession />} />
            <Route path="/interview/:token/complete" element={<InterviewComplete />} />

            <Route path="*" element={<NotFound />} />
          </Routes>
        </ToastProvider>
      </AuthProvider>
    </BrowserRouter>
  );
}
