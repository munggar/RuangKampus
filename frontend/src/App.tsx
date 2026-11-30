import { Navigate, Route, Routes, useLocation } from "react-router";
import { useEffect, type ReactNode } from "react";
import { MotionConfig } from "motion/react";
import { useAuth } from "./auth";
import { AppShell } from "./layout";
import { BrandLogo, ToastProvider } from "./ui";
import {
  AdminDashboardPage, AdminRequestsPage, AdminRoomsPage, AdminRoomEditorPage, AdminSchedulesPage,
  ForgotPasswordPage, LoginPage, RegisterPage, NotificationsPage, ProfilePage,
  ReservationDetailPage, RoomDirectoryPage, RoomDetailPage, StudentDashboardPage,
  StudentReservationsPage, BookingPage, NotFoundPage, StudentRoomAvailabilityPage,
  AlternativeSlotsPage, RoomAssistantPage, AdminDataImportsPage,
} from "./pages";

function FullScreenLoading() {
  const english = document.documentElement.lang === "en";
  return <main className="loading-screen loading-screen--branded" role="status" aria-live="polite" aria-busy="true" aria-atomic="true">
    <div className="loading-screen__content">
      <div className="loading-screen__brand"><BrandLogo variant="loading" /></div>
      <span className="spinner" aria-hidden="true" />
      <strong>{english ? "Getting RuangKampus ready" : "Menyiapkan RuangKampus"}</strong>
      <span className="loading-screen__message">{english ? "Restoring your session and loading your workspace…" : "Menghubungkan sesi dan memuat aplikasi…"}</span>
    </div>
  </main>;
}
function RequireRole({ role, children }: { role: "Student" | "Staff Sekretariat"; children: ReactNode }) {
  const { user, loading } = useAuth();
  const location = useLocation();
  if (loading) return <FullScreenLoading />;
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  if (user.role !== role) return <Navigate to={user.role === "Student" ? "/student/dashboard" : "/admin/dashboard"} replace />;
  return <>{children}</>;
}

function HomeRedirect() {
  const { user, loading } = useAuth();
  if (loading) return <FullScreenLoading />;
  if (!user) return <Navigate to="/login" replace />;
  return <Navigate to={user.role === "Student" ? "/student/dashboard" : "/admin/dashboard"} replace />;
}

export function App() {
  const { loading } = useAuth();
  useEffect(() => {
    if (loading) return;
    const splash = document.getElementById("boot-splash");
    if (!splash) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      splash.remove();
      return;
    }
    splash.classList.add("is-leaving");
    const timeout = window.setTimeout(() => splash.remove(), 180);
    return () => window.clearTimeout(timeout);
  }, [loading]);

  if (loading) return <FullScreenLoading />;

  return (
    <MotionConfig reducedMotion="user"><ToastProvider><Routes>
      <Route path="/" element={<HomeRedirect />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password" element={<ForgotPasswordPage />} />

      <Route path="/student" element={<RequireRole role="Student"><AppShell role="Student" /></RequireRole>}>
        <Route index element={<Navigate to="dashboard" replace />} />
        <Route path="dashboard" element={<StudentDashboardPage />} />
        <Route path="rooms" element={<RoomDirectoryPage role="Student" />} />
        <Route path="availability" element={<StudentRoomAvailabilityPage />} />
        <Route path="alternatives" element={<AlternativeSlotsPage />} />
        <Route path="rooms/:roomId" element={<RoomDetailPage role="Student" />} />
        <Route path="rooms/:roomId/book" element={<BookingPage />} />
        <Route path="reservations" element={<StudentReservationsPage />} />
        <Route path="reservations/:reservationId" element={<ReservationDetailPage role="Student" />} />
        <Route path="notifications" element={<NotificationsPage role="Student" />} />
        <Route path="profile" element={<ProfilePage role="Student" />} />
        <Route path="assistant" element={<RoomAssistantPage />} />
      </Route>

      <Route path="/admin" element={<RequireRole role="Staff Sekretariat"><AppShell role="Staff Sekretariat" /></RequireRole>}>
        <Route index element={<Navigate to="dashboard" replace />} />
        <Route path="dashboard" element={<AdminDashboardPage />} />
        <Route path="reservations" element={<AdminRequestsPage />} />
        <Route path="reservations/:reservationId" element={<ReservationDetailPage role="Staff Sekretariat" />} />
        <Route path="rooms" element={<AdminRoomsPage />} />
        <Route path="data-imports" element={<AdminDataImportsPage />} />
        <Route path="rooms/new" element={<AdminRoomEditorPage />} />
        <Route path="rooms/:roomId/edit" element={<AdminRoomEditorPage />} />
        <Route path="schedules" element={<AdminSchedulesPage />} />
        <Route path="notifications" element={<NotificationsPage role="Staff Sekretariat" />} />
        <Route path="profile" element={<ProfilePage role="Staff Sekretariat" />} />
      </Route>

      <Route path="*" element={<NotFoundPage />} />
    </Routes></ToastProvider></MotionConfig>
  );
}