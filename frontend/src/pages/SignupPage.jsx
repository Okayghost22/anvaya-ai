import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { AlertCircle, UserPlus } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { extractErrorMessage } from "../api";
import "./AuthPages.css";

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function SignupPage() {
    const { signup } = useAuth();
    const navigate = useNavigate();

    const [name, setName] = useState("");
    const [email, setEmail] = useState("");
    const [password, setPassword] = useState("");
    const [submitting, setSubmitting] = useState(false);
    const [error, setError] = useState("");

    const handleSubmit = async (event) => {
        event.preventDefault();
        if (submitting) return;

        const trimmedName = name.trim();
        const trimmedEmail = email.trim();

        if (trimmedName.length < 2) {
            setError("Full name must be at least 2 characters.");
            return;
        }
        if (!trimmedEmail || !EMAIL_PATTERN.test(trimmedEmail)) {
            setError("Please enter a valid email address.");
            return;
        }
        if (password.length < 8) {
            setError("Password must be at least 8 characters.");
            return;
        }
        if (password.length > 128) {
            setError("Password must be 128 characters or fewer.");
            return;
        }

        setSubmitting(true);
        setError("");

        try {
            await signup({
                name: trimmedName,
                email: trimmedEmail,
                password,
            });
            navigate("/workspace", { replace: true });
        } catch (err) {
            setError(
                extractErrorMessage(
                    err,
                    "Unable to create your account. Please try again."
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
                    <p className="eyebrow">GET STARTED</p>
                    <h1>Create account<span>.</span></h1>
                    <p className="auth-subtitle">
                        Start analyzing your business data with ANVAYA.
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
                        <label htmlFor="signup-name">Full name</label>
                        <input
                            id="signup-name"
                            type="text"
                            autoComplete="name"
                            placeholder="Aarav Sharma"
                            value={name}
                            onChange={(e) => setName(e.target.value)}
                            disabled={submitting}
                            required
                        />
                    </div>

                    <div className="auth-field">
                        <label htmlFor="signup-email">Email</label>
                        <input
                            id="signup-email"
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
                        <label htmlFor="signup-password">Password</label>
                        <input
                            id="signup-password"
                            type="password"
                            autoComplete="new-password"
                            placeholder="At least 8 characters"
                            value={password}
                            onChange={(e) => setPassword(e.target.value)}
                            disabled={submitting}
                            minLength={8}
                            required
                        />
                        <span className="auth-hint">
                            Minimum 8 characters.
                        </span>
                    </div>

                    <button
                        type="submit"
                        className="auth-submit"
                        disabled={submitting}
                    >
                        <UserPlus size={16} />
                        {submitting ? "Creating account..." : "Create account"}
                    </button>
                </form>

                <p className="auth-footer">
                    Already have an account?{" "}
                    <Link to="/login">Sign in</Link>
                </p>
            </div>
        </section>
    );
}

export default SignupPage;
