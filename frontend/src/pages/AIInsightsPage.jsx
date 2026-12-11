import { useCallback, useEffect, useState } from "react";
import { Sparkles, Brain, RefreshCw } from "lucide-react";
import SafeMarkdown from "../components/SafeMarkdown";
import api, {
    extractErrorMessage,
    getSelectedDatasetId,
    setSelectedDatasetId,
} from "../api";
import "./AIInsightsPage.css";

export default function AIInsightsPage() {
    const [history, setHistory] = useState([]);
    const [selectedHistoryId, setSelectedHistoryId] = useState(null);
    const [datasets, setDatasets] = useState([]);
    const [selectedId, setSelectedId] = useState("");
    const [insights, setInsights] = useState("");
    const [loadingDatasets, setLoadingDatasets] = useState(true);
    const [generating, setGenerating] = useState(false);
    const [error, setError] = useState("");

    const loadAIHistory = useCallback(async (datasetId) => {
        if (!datasetId) {
            setHistory([]);
            return;
        }
        try {
            const response = await api.get(
                `/api/ai/datasets/${datasetId}/history`
            );
            setHistory(response.data.history || []);
        } catch (err) {
            setHistory([]);
            if (err.response?.status === 404) {
                setSelectedDatasetId("");
                setSelectedId("");
                setError("The selected dataset is no longer available.");
            }
        }
    }, []);

    useEffect(() => {
        let cancelled = false;

        const loadDatasets = async () => {
            try {
                const response = await api.get("/api/datasets");
                const data = Array.isArray(response.data)
                    ? response.data
                    : response.data.datasets || [];

                const ready = data.filter(
                    (item) => item.status?.toLowerCase() === "ready"
                );
                if (cancelled) return;

                setDatasets(ready);

                if (ready.length > 0) {
                    const stored = getSelectedDatasetId();
                    const match = ready.find(
                        (item) => String(item.id) === String(stored)
                    );
                    const nextId = match
                        ? String(match.id)
                        : String(ready[0].id);
                    setSelectedId(nextId);
                    setSelectedDatasetId(nextId);
                } else {
                    setSelectedId("");
                    setSelectedDatasetId("");
                }
            } catch (err) {
                if (!cancelled) {
                    setError(
                        extractErrorMessage(err, "Could not load your datasets.")
                    );
                }
            } finally {
                if (!cancelled) {
                    setLoadingDatasets(false);
                }
            }
        };

        void loadDatasets();
        return () => {
            cancelled = true;
        };
    }, []);

    useEffect(() => {
        if (selectedId) {
            void loadAIHistory(selectedId);
        }
    }, [selectedId, loadAIHistory]);

    const handleDatasetChange = (nextId) => {
        setSelectedId(nextId);
        setSelectedDatasetId(nextId);
        setInsights("");
        setSelectedHistoryId(null);
        setError("");
    };

    const generateInsights = async () => {
        if (!selectedId || generating) return;

        setGenerating(true);
        setError("");
        setInsights("");

        try {
            const response = await api.post(
                `/api/ai/datasets/${selectedId}/insights`
            );

            setInsights(response.data.insights);
            setSelectedHistoryId(null);
            await loadAIHistory(selectedId);
        } catch (err) {
            setError(
                extractErrorMessage(
                    err,
                    "Unable to generate AI insights. Please try again."
                )
            );
        } finally {
            setGenerating(false);
        }
    };

    return (
        <section className="ai-page">
            <div className="ai-header">
                <div>
                    <span className="ai-eyebrow">ANVAYA INTELLIGENCE</span>
                    <h1>AI Business Insights</h1>
                    <p>
                        Turn business analytics into meaningful decisions
                        with AI-powered explanations and recommendations.
                    </p>
                </div>

                <div className="ai-icon">
                    <Sparkles size={30} />
                </div>
            </div>

            <div className="ai-control-card">
                <div>
                    <label htmlFor="ai-dataset-select">Select Dataset</label>
                    <select
                        id="ai-dataset-select"
                        value={selectedId}
                        onChange={(e) => handleDatasetChange(e.target.value)}
                        disabled={
                            loadingDatasets ||
                            datasets.length === 0 ||
                            generating
                        }
                    >
                        {datasets.length === 0 && (
                            <option value="">
                                {loadingDatasets
                                    ? "Loading datasets..."
                                    : "No datasets available"}
                            </option>
                        )}

                        {datasets.map((dataset) => (
                            <option key={dataset.id} value={dataset.id}>
                                {dataset.filename}
                            </option>
                        ))}
                    </select>
                </div>

                <button
                    type="button"
                    className="ai-generate-btn"
                    onClick={generateInsights}
                    disabled={!selectedId || generating}
                >
                    {generating ? (
                        <>
                            <RefreshCw size={16} className="ai-spin" />
                            Generating...
                        </>
                    ) : (
                        <>
                            <Sparkles size={16} />
                            Generate AI Insights
                        </>
                    )}
                </button>
            </div>

            {error && (
                <div className="ai-error" role="alert">
                    {error}
                </div>
            )}

            <div className="ai-result-card">
                {!insights && !generating && (
                    <div className="ai-empty">
                        <Brain size={42} />
                        <h2>
                            {datasets.length === 0 && !loadingDatasets
                                ? "No ready datasets available"
                                : "Ready to understand your business?"}
                        </h2>
                        <p>
                            {datasets.length === 0 && !loadingDatasets
                                ? "Upload a CSV file in Data Workspace and run Business Analytics before generating AI insights."
                                : "Select a dataset and generate AI insights to discover findings, potential risks and actionable business recommendations."}
                        </p>
                    </div>
                )}

                <div className="ai-history-card">
                    <div className="ai-history-header">
                        <div>
                            <h2>Previous AI Insights</h2>
                            <p>
                                Revisit previously generated business
                                recommendations.
                            </p>
                        </div>
                        <span>{history.length} saved</span>
                    </div>

                    {history.length === 0 ? (
                        <p className="ai-history-empty">
                            No saved AI insights for this dataset yet.
                        </p>
                    ) : (
                        <div className="ai-history-list">
                            {history.map((item) => (
                                <button
                                    type="button"
                                    key={item.id}
                                    className={`ai-history-item ${
                                        selectedHistoryId === item.id
                                            ? "active"
                                            : ""
                                    }`}
                                    onClick={() => {
                                        setInsights(item.insights);
                                        setSelectedHistoryId(item.id);
                                        setError("");
                                    }}
                                >
                                    <span>
                                        Insight #{item.id}
                                        <small>
                                            {new Date(
                                                item.created_at
                                            ).toLocaleString("en-IN")}
                                        </small>
                                    </span>
                                    <span>View →</span>
                                </button>
                            ))}
                        </div>
                    )}
                </div>

                {generating && (
                    <div className="ai-empty">
                        <RefreshCw size={36} className="ai-spin" />
                        <h2>Analyzing your business data...</h2>
                        <p>Groq is interpreting your computed analytics.</p>
                    </div>
                )}

                {insights && !generating && (
                    <div className="ai-output">
                        <div className="ai-output-heading">
                            <Sparkles size={20} />
                            <h2>Generated Business Intelligence</h2>
                        </div>

                        <div className="ai-output-content">
                            <SafeMarkdown>{insights}</SafeMarkdown>
                        </div>
                    </div>
                )}
            </div>
        </section>
    );
}
