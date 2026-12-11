import axios from "axios";

export const API_BASE_URL =
    import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000";

const TOKEN_STORAGE_KEY = "anvaya_access_token";
const SELECTED_DATASET_KEY = "anvaya_selected_dataset_id";

export const UNAUTHORIZED_EVENT = "anvaya:unauthorized";

export function getStoredToken() {
    try {
        return sessionStorage.getItem(TOKEN_STORAGE_KEY);
    } catch {
        return null;
    }
}

export function setStoredToken(token) {
    try {
        if (token) {
            sessionStorage.setItem(TOKEN_STORAGE_KEY, token);
        } else {
            sessionStorage.removeItem(TOKEN_STORAGE_KEY);
        }
    } catch {
        // Ignore storage errors in restricted environments
    }
}

export function clearStoredToken() {
    try {
        sessionStorage.removeItem(TOKEN_STORAGE_KEY);
    } catch {
        // Ignore storage errors
    }
}

export function getSelectedDatasetId() {
    try {
        return sessionStorage.getItem(SELECTED_DATASET_KEY) || "";
    } catch {
        return "";
    }
}

export function setSelectedDatasetId(datasetId) {
    try {
        if (datasetId !== undefined && datasetId !== null && datasetId !== "") {
            sessionStorage.setItem(SELECTED_DATASET_KEY, String(datasetId));
        } else {
            sessionStorage.removeItem(SELECTED_DATASET_KEY);
        }
    } catch {
        // Ignore storage errors
    }
}

export function clearSessionStorage() {
    clearStoredToken();
    setSelectedDatasetId("");
}

export function extractErrorMessage(
    error,
    fallback = "Something went wrong. Please try again."
) {
    if (!error) return fallback;

    if (!error.response) {
        return "Unable to connect to the ANVAYA backend. Please check your connection.";
    }

    const { status, data } = error.response;
    const detail = data?.detail;

    if (typeof detail === "string" && detail.trim()) {
        return detail;
    }

    if (Array.isArray(detail) && detail.length > 0) {
        const messages = detail
            .map((item) => item?.msg)
            .filter(Boolean);
        if (messages.length > 0) {
            return messages.join(" ");
        }
    }

    if (status === 401) {
        return "Your session has expired. Please sign in again.";
    }
    if (status === 403) {
        return "You do not have permission to perform this action.";
    }
    if (status === 404) {
        return "The requested resource could not be found.";
    }
    if (status === 409) {
        return "A conflict occurred with an existing record.";
    }
    if (status === 429) {
        return "Rate limit reached. Please wait a moment and try again.";
    }
    if (status >= 500) {
        return "The server encountered an error. Please try again shortly.";
    }

    return fallback;
}

const api = axios.create({
    baseURL: API_BASE_URL,
});

api.interceptors.request.use(
    (config) => {
        const token = getStoredToken();
        if (token && !config.headers?.Authorization) {
            config.headers = config.headers || {};
            config.headers.Authorization = `Bearer ${token}`;
        }
        return config;
    },
    (error) => Promise.reject(error)
);

api.interceptors.response.use(
    (response) => response,
    (error) => {
        const status = error.response?.status;
        const requestUrl = error.config?.url || "";
        const isAuthCredentialRequest =
            requestUrl.includes("/api/auth/login") ||
            requestUrl.includes("/api/auth/signup");

        if (status === 401 && !isAuthCredentialRequest) {
            clearSessionStorage();
            window.dispatchEvent(new CustomEvent(UNAUTHORIZED_EVENT));
        }

        return Promise.reject(error);
    }
);

export default api;
