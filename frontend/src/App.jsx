import { Suspense, lazy, useEffect, useState } from "react";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import api from "./api";
import { AuthProvider } from "./context/AuthContext";
import {
    ProtectedRoute,
    PublicOnlyRoute,
    RootRedirect,
} from "./components/ProtectedRoute";
import Navbar from "./components/Navbar";

import "./App.css";

const LoginPage = lazy(() => import("./pages/LoginPage"));
const SignupPage = lazy(() => import("./pages/SignupPage"));
const WorkspacePage = lazy(() => import("./pages/WorkspacePage"));
const AnalyticsPage = lazy(() => import("./pages/AnalyticsPage"));
const AIInsightsPage = lazy(() => import("./pages/AIInsightsPage"));
const ReportsPage = lazy(() => import("./pages/ReportsPage"));

function PageLoader() {
    return (
        <section className="auth-loading" role="status" aria-live="polite">
            <p className="eyebrow">ANVAYA</p>
            <p>Loading view...</p>
        </section>
    );
}

function App() {
    const [apiStatus, setApiStatus] = useState("checking");

    useEffect(() => {
        let cancelled = false;
        api.get("/api/health")
            .then((res) => {
                if (!cancelled) {
                    setApiStatus(
                        res.data?.status === "healthy" ? "online" : "offline"
                    );
                }
            })
            .catch(() => {
                if (!cancelled) {
                    setApiStatus("offline");
                }
            });
        return () => {
            cancelled = true;
        };
    }, []);

    return (
        <BrowserRouter>
            <AuthProvider>
                <main className="app">
                    <Navbar />

                    <Suspense fallback={<PageLoader />}>
                        <Routes>
                            <Route path="/" element={<RootRedirect />} />

                            <Route
                                path="/login"
                                element={
                                    <PublicOnlyRoute>
                                        <LoginPage />
                                    </PublicOnlyRoute>
                                }
                            />
                            <Route
                                path="/signup"
                                element={
                                    <PublicOnlyRoute>
                                        <SignupPage />
                                    </PublicOnlyRoute>
                                }
                            />

                            <Route
                                path="/workspace"
                                element={
                                    <ProtectedRoute>
                                        <WorkspacePage />
                                    </ProtectedRoute>
                                }
                            />
                            <Route
                                path="/analytics"
                                element={
                                    <ProtectedRoute>
                                        <AnalyticsPage />
                                    </ProtectedRoute>
                                }
                            />
                            <Route
                                path="/ai-insights"
                                element={
                                    <ProtectedRoute>
                                        <AIInsightsPage />
                                    </ProtectedRoute>
                                }
                            />
                            <Route
                                path="/reports"
                                element={
                                    <ProtectedRoute>
                                        <ReportsPage />
                                    </ProtectedRoute>
                                }
                            />

                            <Route path="*" element={<RootRedirect />} />
                        </Routes>
                    </Suspense>

                    <footer>
                        <span>ANVAYA © 2026</span>
                        <span className="footer-status" role="status">
                            <span
                                className={`status-dot ${apiStatus}`}
                                aria-hidden="true"
                            />
                            {apiStatus === "online"
                                ? "API CONNECTED"
                                : apiStatus === "offline"
                                    ? "API UNREACHABLE"
                                    : "CHECKING API"}
                        </span>
                        <span>DATA · INTELLIGENCE · DECISIONS</span>
                    </footer>
                </main>
            </AuthProvider>
        </BrowserRouter>
    );
}

export default App;
