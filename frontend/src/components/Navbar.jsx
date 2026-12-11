
import { NavLink } from "react-router-dom";
import { Database, ChartNoAxesCombined, Sparkles, FileText } from "lucide-react";


function Navbar() {
    return (
        <nav className="navbar">
            <a className="brand" href="/workspace">
                ANVAYA<span>.</span>
            </a>

            <div className="nav-links">
                <NavLink to="/ai-insights" className="nav-link">
                    <Sparkles size={16} />
                    <span>AI Insights</span>
                </NavLink>

                <NavLink to="/workspace" className={({ isActive }) =>
                    isActive ? "nav-link active" : "nav-link"
                }>
                    <Database size={16} /> Data Workspace
                </NavLink>

                <NavLink to="/analytics" className={({ isActive }) =>
                    isActive ? "nav-link active" : "nav-link"
                }>
                    <ChartNoAxesCombined size={16} /> Business Analytics
                </NavLink>
                <NavLink
                    to="/reports"
                    className={({ isActive }) =>
                        isActive ? "nav-link active" : "nav-link"
                    }
                >
                    <FileText size={16} />
                    Reports
                </NavLink>
            </div>

            <div className="nav-right">
                <span className="live-dot" />
                INTELLIGENCE, MADE CLEAR.
            </div>
        </nav>
    );
}

export default Navbar;
