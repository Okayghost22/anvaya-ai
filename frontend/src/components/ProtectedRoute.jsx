import { Navigate, useLocation } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

function SessionLoader() {
    return (
        <section className="auth-loading" role="status" aria-live="polite">
            <p className="eyebrow">ANVAYA</p>
            <p>Verifying your session...</p>
        </section>
    );
}

export function ProtectedRoute({ children }) {
    const { isAuthenticated, loading } = useAuth();
    const location = useLocation();

    if (loading) {
        return <SessionLoader />;
    }

    if (!isAuthenticated) {
        return (
            <Navigate
                to="/login"
                replace
                state={{ from: location }}
            />
        );
    }

    return children;
}

export function PublicOnlyRoute({ children }) {
    const { isAuthenticated, loading } = useAuth();

    if (loading) {
        return <SessionLoader />;
    }

    if (isAuthenticated) {
        return <Navigate to="/workspace" replace />;
    }

    return children;
}

export function RootRedirect() {
    const { isAuthenticated, loading } = useAuth();

    if (loading) {
        return <SessionLoader />;
    }

    return (
        <Navigate
            to={isAuthenticated ? "/workspace" : "/login"}
            replace
        />
    );
}

export default ProtectedRoute;
