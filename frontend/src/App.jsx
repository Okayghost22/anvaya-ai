import { BrowserRouter, Routes, Route } from "react-router-dom";
import { AuthProvider } from "./context/AuthContext";
import {
    ProtectedRoute,
    PublicOnlyRoute,
    RootRedirect,
} from "./components/ProtectedRoute";
import Navbar from "./components/Navbar";
import LoginPage from "./pages/LoginPage";
import SignupPage from "./pages/SignupPage";
import WorkspacePage from "./pages/WorkspacePage";
import AnalyticsPage from "./pages/AnalyticsPage";
import AIInsightsPage from "./pages/AIInsightsPage";
import ReportsPage from "./pages/ReportsPage";

import "./App.css";

function App() {
    return (
        <BrowserRouter>
            <AuthProvider>
                <main className="app">
                    <Navbar />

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

                    <footer>
                        <span>ANVAYA © 2026</span>
                        <span>DATA · INTELLIGENCE · DECISIONS</span>
                    </footer>
                </main>
            </AuthProvider>
        </BrowserRouter>
    );
}

export default App;
