import { Component, lazy, Suspense, useEffect, type ReactNode } from 'react';
import { Navigate, Route, Routes, useLocation, useNavigationType } from 'react-router-dom';
import RequireSession from './components/RequireSession';
import HomePage from './pages/HomePage';

const EventDetailPage = lazy(() => import('./pages/EventDetailPage'));
const EventNewPage = lazy(() => import('./pages/EventNewPage'));
const EventsPage = lazy(() => import('./pages/EventsPage'));
const DiffPage = lazy(() => import('./pages/DiffPage'));
const ExperienceCardPage = lazy(() => import('./pages/ExperienceCardPage'));
const InsightsPage = lazy(() => import('./pages/InsightsPage'));
const InviteLandingPage = lazy(() => import('./pages/InviteLandingPage'));
const InvitePage = lazy(() => import('./pages/InvitePage'));
const RehearsePage = lazy(() => import('./pages/RehearsePage'));
const ReviewPage = lazy(() => import('./pages/ReviewPage'));
const TogetherPage = lazy(() => import('./pages/TogetherPage'));
const WorldsPage = lazy(() => import('./pages/WorldsPage'));
const ZhihuPage = lazy(() => import('./pages/ZhihuPage'));

class PageLoadBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    return this.state.failed ? (
      <div className="page-loading">
        <p>暂时无法打开页面。</p>
        <button type="button" onClick={() => window.location.reload()}>重新加载</button>
      </div>
    ) : this.props.children;
  }
}

export default function App() {
  const { pathname } = useLocation();
  const navigation = useNavigationType();
  useEffect(() => {
    if (navigation !== 'POP') window.scrollTo({ top: 0, behavior: 'instant' });
  }, [pathname, navigation]);

  return (
    <PageLoadBoundary>
      <Suspense fallback={<div className="page-loading" role="status">正在打开页面…</div>}>
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route
            path="/events"
            element={
              <RequireSession>
                <EventsPage />
              </RequireSession>
            }
          />
          <Route
            path="/events/new"
            element={
              <RequireSession>
                <EventNewPage />
              </RequireSession>
            }
          />
          <Route
            path="/events/:eventId/review"
            element={
              <RequireSession>
                <ReviewPage />
              </RequireSession>
            }
          />
          <Route
            path="/events/:eventId/worlds"
            element={
              <RequireSession>
                <WorldsPage />
              </RequireSession>
            }
          />
          <Route
            path="/events/:eventId/rehearse"
            element={
              <RequireSession>
                <RehearsePage />
              </RequireSession>
            }
          />
          <Route
            path="/events/:eventId/zhihu"
            element={
              <RequireSession>
                <ZhihuPage />
              </RequireSession>
            }
          />
          <Route
            path="/events/:eventId/invite"
            element={
              <RequireSession>
                <InvitePage />
              </RequireSession>
            }
          />
          <Route
            path="/events/:eventId/together"
            element={
              <RequireSession>
                <TogetherPage />
              </RequireSession>
            }
          />
          <Route
            path="/invite"
            element={
              <RequireSession>
                <InviteLandingPage />
              </RequireSession>
            }
          />
          <Route
            path="/events/:eventId/diff"
            element={
              <RequireSession>
                <DiffPage />
              </RequireSession>
            }
          />
          <Route
            path="/events/:eventId/card"
            element={
              <RequireSession>
                <ExperienceCardPage />
              </RequireSession>
            }
          />
          <Route
            path="/insights"
            element={
              <RequireSession>
                <InsightsPage />
              </RequireSession>
            }
          />
          <Route
            path="/events/:eventId"
            element={
              <RequireSession>
                <EventDetailPage />
              </RequireSession>
            }
          />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Suspense>
    </PageLoadBoundary>
  );
}
