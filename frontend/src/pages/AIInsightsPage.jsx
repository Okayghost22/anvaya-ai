
import { useEffect, useState } from "react";
import axios from "axios";
import { Sparkles, Brain, RefreshCw } from "lucide-react";
import "./AIInsightsPage.css";
import ReactMarkdown from "react-markdown";

const API = "http://127.0.0.1:8000/api";

export default function AIInsightsPage() {
    const [history, setHistory] = useState([]);
    const [selectedHistoryId, setSelectedHistoryId] = useState(null);
    const [datasets, setDatasets] = useState([]);
    const [selectedId, setSelectedId] = useState("");
    const [insights, setInsights] = useState("");
    const [loadingDatasets, setLoadingDatasets] = useState(true);
    const [generating, setGenerating] = useState(false);
    const [error, setError] = useState("");

    useEffect(() => {
        const loadDatasets = async () => {
            try {
                const response = await axios.get(`${API}/datasets`);
                const data = Array.isArray(response.data)
                    ? response.data
                    : response.data.datasets || [];

                const ready = data.filter(item => item.status === "ready");
                setDatasets(ready);

                if (ready.length > 0) {
                    setSelectedId(String(ready[0].id));
                }
            } catch {
                setError("Could not load your datasets.");
            } finally {
                setLoadingDatasets(false);
            }
        };

        loadDatasets();
    }, []);

    useEffect(() => {
        if (selectedId) {
            loadAIHistory(selectedId);
            setInsights("");
            setSelectedHistoryId(null);
        }
    }, [selectedId]);


    const loadAIHistory = async (datasetId) => {
        try {
            const response = await axios.get(
                `${API}/ai/datasets/${datasetId}/history`
            );

            setHistory(response.data.history || []);
        } catch (err) {
            console.error("Could not load AI history:", err);
            setHistory([]);
        }
    };


    const generateInsights = async () => {
        if (!selectedId) return;

        setGenerating(true);
        setError("");
        setInsights("");

        try {
            const response = await axios.post(
                `${API}/ai/datasets/${selectedId}/insights`
            );

            setInsights(response.data.insights);
            setSelectedHistoryId(null);
            await loadAIHistory(selectedId);
        } catch (err) {
            setError(
                err.response?.data?.detail ||
                "Unable to generate AI insights. Please try again."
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
                    <label>Select Dataset</label>
                    <select
                        value={selectedId}
                        onChange={(e) => {
                            setSelectedId(e.target.value);
                            setInsights("");
                            setError("");
                        }}
                        disabled={loadingDatasets || datasets.length === 0}
                    >
                        {datasets.length === 0 && (
                            <option value="">No datasets available</option>
                        )}

                        {datasets.map(dataset => (
                            <option key={dataset.id} value={dataset.id}>
                                {dataset.filename}
                            </option>
                        ))}
                    </select>
                </div>

                <button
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

            {error && <div className="ai-error">{error}</div>}

            <div className="ai-result-card">
                {!insights && !generating && (
                    <div className="ai-empty">
                        <Brain size={42} />
                        <h2>Ready to understand your business?</h2>
                        <p>
                            Select a dataset and generate AI insights to
                            discover findings, potential risks and
                            actionable business recommendations.
                        </p>
                    </div>

                )}

                <div className="ai-history-card">
                    <div className="ai-history-header">
                        <div>
                            <h2>Previous AI Insights</h2>
                            <p>Revisit previously generated business recommendations.</p>
                        </div>
                        <span>{history.length} saved</span>
                    </div>

                    {history.length === 0 ? (
                        <p className="ai-history-empty">
                            No saved AI insights for this dataset yet.
                        </p>
                    ) : (
                        <div className="ai-history-list">
                            {history.map(item => (
                                <button
                                    key={item.id}
                                    className={`ai-history-item ${selectedHistoryId === item.id ? "active" : ""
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
                                            {new Date(item.created_at).toLocaleString("en-IN")}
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
                            <ReactMarkdown>{insights}</ReactMarkdown>
                        </div>
                    </div>
                )}
            </div>
        </section>
    );
}
