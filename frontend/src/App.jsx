
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import AIInsightsPage from "./pages/AIInsightsPage";
import ReportsPage from "./pages/ReportsPage";
import WorkspacePage from "./pages/WorkspacePage";
import AnalyticsPage from "./pages/AnalyticsPage";
import Navbar from "./components/Navbar";

import "./App.css";

function App() {
  return (
    <BrowserRouter>
      <main className="app">
        <Navbar />

        <Routes>
          <Route path="/" element={<Navigate to="/workspace" replace />} />
          <Route path="/ai-insights" element={<AIInsightsPage />} />
          <Route path="/reports" element={<ReportsPage />} />
          <Route path="/workspace" element={<WorkspacePage />} />
          <Route path="/analytics" element={<AnalyticsPage />} />
          <Route path="*" element={<Navigate to="/workspace" replace />} />
        </Routes>

        <footer>
          <span>ANVAYA © 2026</span>
          <span>DATA · INTELLIGENCE · DECISIONS</span>
        </footer>
      </main>
    </BrowserRouter>
  );
}

export default App;
