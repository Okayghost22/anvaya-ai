import {
    createContext,
    useCallback,
    useContext,
    useEffect,
    useState,
} from "react";
import api, {
    UNAUTHORIZED_EVENT,
    clearSessionStorage,
    getStoredToken,
    setStoredToken,
} from "../api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
    const [user, setUser] = useState(null);
    const [loading, setLoading] = useState(() => Boolean(getStoredToken()));

    useEffect(() => {
        const handleUnauthorized = () => {
            clearSessionStorage();
            setUser(null);
            setLoading(false);
        };

        window.addEventListener(UNAUTHORIZED_EVENT, handleUnauthorized);
        return () => {
            window.removeEventListener(UNAUTHORIZED_EVENT, handleUnauthorized);
        };
    }, []);

    useEffect(() => {
        const token = getStoredToken();
        if (!token) {
            return;
        }

        let cancelled = false;

        const verifySession = async () => {
            try {
                const response = await api.get("/api/auth/me");
                if (!cancelled) {
                    setUser(response.data);
                }
            } catch {
                if (!cancelled) {
                    clearSessionStorage();
                    setUser(null);
                }
            } finally {
                if (!cancelled) {
                    setLoading(false);
                }
            }
        };

        verifySession();

        return () => {
            cancelled = true;
        };
    }, []);

    const login = useCallback(async ({ email, password }) => {
        const response = await api.post("/api/auth/login", {
            email,
            password,
        });
        setStoredToken(response.data.access_token);
        setUser(response.data.user);
        setLoading(false);
        return response.data.user;
    }, []);

    const signup = useCallback(async ({ name, email, password }) => {
        const response = await api.post("/api/auth/signup", {
            name,
            email,
            password,
        });
        setStoredToken(response.data.access_token);
        setUser(response.data.user);
        setLoading(false);
        return response.data.user;
    }, []);

    const logout = useCallback(() => {
        clearSessionStorage();
        setUser(null);
        setLoading(false);
    }, []);

    return (
        <AuthContext.Provider
            value={{
                user,
                isAuthenticated: Boolean(user),
                loading,
                login,
                signup,
                logout,
            }}
        >
            {children}
        </AuthContext.Provider>
    );
}

export function useAuth() {
    const context = useContext(AuthContext);
    if (!context) {
        throw new Error("useAuth must be used within an AuthProvider");
    }
    return context;
}
