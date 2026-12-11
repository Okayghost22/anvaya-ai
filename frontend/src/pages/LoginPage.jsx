import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { AlertCircle, LogIn } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { extractErrorMessage } from "../api";
import "./AuthPages.css";

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function LoginPage() {
    const { login } = useAuth();
    const navigate = useNavigate();
    const location = useLocation();

    const [email, setEmail] = useState("");
    const [password, setPassword] = useState("");
    const [submitting, setSubmitting] = useState(false);
    const [error, setError] = useState("");

    const destination = location.state?.from?.pathname || "/workspace";

    const handleSubmit = async (event) => {
        event.preventDefault();
        if (submitting) return;

        const trimmedEmail = email.trim();
        if (!trimmedEmail || !EMAIL_PATTERN.test(trimmedEmail)) {
            setError("Please enter a valid email address.");
            return;
        }
        if (!password) {
            setError("Please enter your password.");
            return;
        }

        setSubmitting(true);
        setError("");

        try {
            await login({ email: trimmedEmail, password });
            navigate(destination, { replace: true });
        } catch (err) {
            setError(
                extractErrorMessage(
                    err,
                    "Unable to sign in. Please check your credentials."
                )
            );
        } finally {
            setSubmitting(false);
        }
    };

    return (
        <section className="auth-shell">
            <div className="auth-card">
                <div className="auth-header">
                    <p className="eyebrow">WELCOME BACK</p>
                    <h1>Sign in<span>.</span></h1>
                    <p className="auth-subtitle">
                        Access your datasets, forecasts, AI insights and reports.
                    </p>
                </div>

                <form className="auth-form" onSubmit={handleSubmit} noValidate>
                    {error && (
                        <div className="auth-error" role="alert">
                            <AlertCircle size={16} />
                            <span>{error}</span>
                        </div>
                    )}

                    <div className="auth-field">
                        <label htmlFor="login-email">Email</label>
                        <input
                            id="login-email"
                            type="email"
                            autoComplete="email"
                            placeholder="name@company.com"
                            value={email}
                            onChange={(e) => setEmail(e.target.value)}
                            disabled={submitting}
                            required
                        />
                    </div>

                    <div className="auth-field">
                        <label htmlFor="login-password">Password</label>
                        <input
                            id="login-password"
                            type="password"
                            autoComplete="current-password"
                            placeholder="Enter your password"
                            value={password}
                            onChange={(e) => setPassword(e.target.value)}
                            disabled={submitting}
                            required
                        />
                    </div>

                    <button
                        type="submit"
                        className="auth-submit"
                        disabled={submitting}
                    >
                        <LogIn size={16} />
                        {submitting ? "Signing in..." : "Sign in"}
                    </button>
                </form>

                <p className="auth-footer">
                    New to ANVAYA?{" "}
                    <Link to="/signup">Create an account</Link>
                </p>
            </div>
        </section>
    );
}

export default LoginPage;
