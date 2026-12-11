import { Link, NavLink, useNavigate } from "react-router-dom";
import {
    Database,
    ChartNoAxesCombined,
    Sparkles,
    FileText,
    LogOut,
    User as UserIcon,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";

function Navbar() {
    const { user, isAuthenticated, loading, logout } = useAuth();
    const navigate = useNavigate();

    const handleLogout = () => {
        logout();
        navigate("/login", { replace: true });
    };

    return (
        <nav className="navbar">
            <Link className="brand" to={isAuthenticated ? "/workspace" : "/login"}>
                ANVAYA<span>.</span>
            </Link>

            {isAuthenticated && (
                <div className="nav-links">
                    <NavLink
                        to="/workspace"
                        className={({ isActive }) =>
                            isActive ? "nav-link active" : "nav-link"
                        }
                    >
                        <Database size={16} />
                        <span>Data Workspace</span>
                    </NavLink>

                    <NavLink
                        to="/analytics"
                        className={({ isActive }) =>
                            isActive ? "nav-link active" : "nav-link"
                        }
                    >
                        <ChartNoAxesCombined size={16} />
                        <span>Business Analytics</span>
                    </NavLink>

                    <NavLink
                        to="/ai-insights"
                        className={({ isActive }) =>
                            isActive ? "nav-link active" : "nav-link"
                        }
                    >
                        <Sparkles size={16} />
                        <span>AI Insights</span>
                    </NavLink>

                    <NavLink
                        to="/reports"
                        className={({ isActive }) =>
                            isActive ? "nav-link active" : "nav-link"
                        }
                    >
                        <FileText size={16} />
                        <span>Reports</span>
                    </NavLink>
                </div>
            )}

            <div className="nav-right">
                {isAuthenticated ? (
                    <div className="nav-user-actions">
                        {user?.name && (
                            <span className="nav-user-name" title={user.email}>
                                <UserIcon size={14} />
                                <span>{user.name}</span>
                            </span>
                        )}
                        <button
                            type="button"
                            className="nav-logout-btn"
                            onClick={handleLogout}
                        >
                            <LogOut size={14} />
                            <span>Logout</span>
                        </button>
                    </div>
                ) : !loading ? (
                    <div className="nav-auth-links">
                        <NavLink
                            to="/login"
                            className={({ isActive }) =>
                                isActive ? "nav-link active" : "nav-link"
                            }
                        >
                            Sign in
                        </NavLink>
                        <NavLink
                            to="/signup"
                            className={({ isActive }) =>
                                isActive ? "nav-link active" : "nav-link"
                            }
                        >
                            Create account
                        </NavLink>
                    </div>
                ) : (
                    <>
                        <span className="live-dot" />
                        INTELLIGENCE, MADE CLEAR.
                    </>
                )}
            </div>
        </nav>
    );
}

export default Navbar;
