import { useCallback, useEffect, useState } from "react";
import {
    LineChart,
    Line,
    XAxis,
    YAxis,
    CartesianGrid,
    Tooltip,
    ResponsiveContainer,
    BarChart,
    Bar,
} from "recharts";
import api, {
    extractErrorMessage,
    getSelectedDatasetId,
    setSelectedDatasetId,
} from "../api";

import "./AnalyticsDashboard.css";

export default function AnalyticsDashboard() {
    const [history, setHistory] = useState([]);
    const [cacheStatus, setCacheStatus] = useState({});
    const [datasets, setDatasets] = useState([]);
    const [processingCount, setProcessingCount] = useState(0);
    const [selectedId, setSelectedId] = useState(() => getSelectedDatasetId());

    const [forecast, setForecast] = useState([]);
    const [segments, setSegments] = useState([]);
    const [anomalies, setAnomalies] = useState([]);
    const [anomalyCount, setAnomalyCount] = useState(0);

    const [availability, setAvailability] = useState({});
    const [loadingDatasets, setLoadingDatasets] = useState(true);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState("");

    const clearAnalytics = useCallback(() => {
        setForecast([]);
        setSegments([]);
        setAnomalies([]);
        setAnomalyCount(0);
        setAvailability({});
        setHistory([]);
    }, []);

    const loadDatasets = useCallback(async () => {
        setLoadingDatasets(true);
        setError("");

        try {
            const response = await api.get("/api/datasets");

            const allDatasets = Array.isArray(response.data)
                ? response.data
                : response.data.datasets || [];

            const readyDatasets = allDatasets.filter(
                (item) => item.status?.toLowerCase() === "ready"
            );

            setDatasets(readyDatasets);
            setProcessingCount(allDatasets.length - readyDatasets.length);

            setSelectedId((prev) => {
                if (
                    prev &&
                    readyDatasets.some(
                        (item) => String(item.id) === String(prev)
                    )
                ) {
                    return prev;
                }
                setSelectedDatasetId("");
                clearAnalytics();
                return "";
            });
        } catch (err) {
            setError(
                extractErrorMessage(
                    err,
                    "Unable to fetch datasets. Check backend connection."
                )
            );
        } finally {
            setLoadingDatasets(false);
        }
    }, [clearAnalytics]);

    const loadAnalytics = useCallback(
        async (datasetId, refresh = false) => {
            if (!datasetId) return;

            setLoading(true);
            setError("");

            try {
                const options = { params: refresh ? { refresh: true } : {} };

                const [forecastRes, segmentRes, anomalyRes] =
                    await Promise.all([
                        api.get(
                            `/api/analytics/datasets/${datasetId}/forecast?days=7`,
                            options
                        ),
                        api.get(
                            `/api/analytics/datasets/${datasetId}/segments`,
                            options
                        ),
                        api.get(
                            `/api/analytics/datasets/${datasetId}/anomalies?limit=10`,
                            options
                        ),
                    ]);

                const forecastData = forecastRes.data;
                const segmentData = segmentRes.data;
                const anomalyData = anomalyRes.data;

                setAvailability({
                    forecast: forecastData.available,
                    segments: segmentData.available,
                    anomalies: anomalyData.available,
                });

                setForecast(forecastData.forecast || []);
                setSegments(segmentData.segments || []);
                setAnomalies(anomalyData.anomalies || []);
                setAnomalyCount(anomalyData.anomalies_detected || 0);

                setCacheStatus({
                    forecast: forecastData.cached,
                    segments: segmentData.cached,
                    anomalies: anomalyData.cached,
                });

                const historyRes = await api.get(
                    `/api/analytics/datasets/${datasetId}/history`
                );

                setHistory(historyRes.data.history || []);
            } catch (err) {
                if (err.response?.status === 404) {
                    setSelectedDatasetId("");
                    setSelectedId("");
                    clearAnalytics();
                    await loadDatasets();
                }
                setError(
                    extractErrorMessage(
                        err,
                        "Unable to load analytics for this dataset."
                    )
                );
            } finally {
                setLoading(false);
            }
        },
        [clearAnalytics, loadDatasets]
    );

    useEffect(() => {
        void loadDatasets();
    }, [loadDatasets]);

    useEffect(() => {
        if (selectedId) {
            void loadAnalytics(selectedId);
        }
    }, [selectedId, loadAnalytics]);

    const handleSelectDataset = (nextId) => {
        setSelectedId(nextId);
        setSelectedDatasetId(nextId);
        if (!nextId) {
            clearAnalytics();
        }
    };

    const money = (value) =>
        new Intl.NumberFormat("en-IN", {
            style: "currency",
            currency: "INR",
            maximumFractionDigits: 0,
        }).format(value || 0);

    const formatCell = (value) => {
        if (value === null || value === undefined) return "—";
        if (typeof value === "object") return JSON.stringify(value);
        return String(value);
    };

    const anomalyColumns = anomalies.length
        ? Object.keys(anomalies[0])
              .filter((key) => !["Anomaly_Score", "Anomaly"].includes(key))
              .slice(0, 5)
        : [];

    const totalForecast = forecast.reduce(
        (sum, item) => sum + Number(item.predicted_revenue || 0),
        0
    );

    if (loadingDatasets) {
        return (
            <div className="anv-state">
                Loading available datasets...
            </div>
        );
    }

    if (error && datasets.length === 0) {
        return (
            <div className="anv-state">
                <p>{error}</p>
                <button type="button" onClick={loadDatasets}>
                    Retry
                </button>
            </div>
        );
    }

    return (
        <section className="anv-dashboard">
            <div className="anv-heading">
                <div>
                    <p className="anv-eyebrow">INTELLIGENCE CENTER</p>
                    <h2>Business Analytics</h2>
                    <p>Insights generated from your selected business dataset.</p>
                </div>

                <button
                    type="button"
                    onClick={() => {
                        if (selectedId) void loadAnalytics(selectedId, true);
                        else void loadDatasets();
                    }}
                    disabled={loading}
                >
                    {loading ? "Analyzing..." : "Regenerate insights ↻"}
                </button>
            </div>

            <div className="anv-card anv-dataset-selector">
                <label htmlFor="dataset-select">SELECT DATASET</label>

                <select
                    id="dataset-select"
                    value={selectedId}
                    onChange={(e) => handleSelectDataset(e.target.value)}
                    disabled={loading || datasets.length === 0}
                >
                    <option value="">
                        {datasets.length === 0
                            ? "No ready datasets available"
                            : "Choose an uploaded dataset..."}
                    </option>

                    {datasets.map((dataset) => (
                        <option key={dataset.id} value={dataset.id}>
                            {dataset.filename} ({dataset.rows ?? dataset.row_count ?? 0} rows)
                        </option>
                    ))}
                </select>

                {selectedId && <span>Dataset ID: {selectedId}</span>}
            </div>

            {datasets.length === 0 && (
                <div className="anv-state">
                    <h3>
                        {processingCount > 0
                            ? "Datasets are still processing"
                            : "No datasets available"}
                    </h3>
                    <p>
                        {processingCount > 0
                            ? "One or more uploaded datasets are still being prepared. Refresh shortly."
                            : "Upload a CSV file in Data Workspace before generating business analytics."}
                    </p>
                    <button type="button" onClick={loadDatasets}>
                        Refresh datasets
                    </button>
                </div>
            )}

            {datasets.length > 0 && !selectedId && (
                <div className="anv-state">
                    <h3>Select a dataset to begin</h3>
                    <p>
                        Choose an uploaded dataset above to generate
                        forecasting, segmentation and anomaly insights.
                    </p>
                </div>
            )}

            {selectedId && loading && (
                <div className="anv-state">
                    Generating insights for your selected dataset...
                </div>
            )}

            {selectedId && error && !loading && (
                <div className="anv-state">
                    <p>{error}</p>
                    <button
                        type="button"
                        onClick={() => loadAnalytics(selectedId)}
                    >
                        Retry
                    </button>
                </div>
            )}

            {selectedId && !loading && !error && (
                <>
                    <div className="anv-grid">
                        <article className="anv-card">
                            <p>7-DAY FORECAST</p>
                            <h3>
                                {availability.forecast
                                    ? money(totalForecast)
                                    : "Unavailable"}
                            </h3>
                            <span>Projected revenue</span>
                        </article>

                        <article className="anv-card">
                            <p>CUSTOMER SEGMENTS</p>
                            <h3>
                                {availability.segments
                                    ? segments.length
                                    : "Unavailable"}
                            </h3>
                            <span>Identified groups</span>
                        </article>

                        <article className="anv-card">
                            <p>DETECTED ANOMALIES</p>
                            <h3>
                                {availability.anomalies
                                    ? anomalyCount
                                    : "Unavailable"}
                            </h3>
                            <span>Flagged transactions</span>
                        </article>
                    </div>

                    <div className="anv-card anv-chart">
                        <h3>Sales Forecast</h3>
                        <span className="anv-cache-label">
                            {cacheStatus.forecast
                                ? "Cached result"
                                : "Freshly generated"}
                        </span>
                        <p>Predicted daily revenue for the next seven days.</p>

                        {availability.forecast && forecast.length > 0 ? (
                            <ResponsiveContainer width="100%" height={280}>
                                <LineChart data={forecast}>
                                    <CartesianGrid strokeDasharray="3 3" />
                                    <XAxis dataKey="date" />
                                    <YAxis />
                                    <Tooltip formatter={(value) => money(value)} />
                                    <Line
                                        type="monotone"
                                        dataKey="predicted_revenue"
                                        stroke="#B96D4C"
                                        strokeWidth={3}
                                        dot={{ r: 4 }}
                                    />
                                </LineChart>
                            </ResponsiveContainer>
                        ) : (
                            <p>
                                {availability.forecast === false
                                    ? "Forecasting is unavailable for this dataset. Check its date and revenue columns and history."
                                    : "No forecast data available."}
                            </p>
                        )}
                    </div>

                    <div className="anv-card anv-chart">
                        <h3>Customer Segmentation</h3>

                        <span className="anv-cache-label">
                            {cacheStatus.segments
                                ? "Cached result"
                                : "Freshly generated"}
                        </span>

                        <p>Revenue distribution across identified segments.</p>
                        {availability.segments && segments.length > 0 ? (
                            <>
                                <ResponsiveContainer width="100%" height={260}>
                                    <BarChart data={segments}>
                                        <CartesianGrid strokeDasharray="3 3" />
                                        <XAxis dataKey="segment" />
                                        <YAxis />
                                        <Tooltip formatter={(value) => money(value)} />
                                        <Bar
                                            dataKey="average_revenue"
                                            fill="#B96D4C"
                                        />
                                    </BarChart>
                                </ResponsiveContainer>

                                <div className="anv-segments">
                                    {segments.map((segment) => (
                                        <div key={segment.segment}>
                                            <strong>
                                                Segment {segment.segment}
                                            </strong>
                                            <span>
                                                {segment.customer_count} customers
                                            </span>
                                            <span>
                                                {segment.average_profit !== null &&
                                                segment.average_profit !== undefined
                                                    ? `${money(segment.average_profit)} avg. profit`
                                                    : "Profit data unavailable"}
                                            </span>
                                        </div>
                                    ))}
                                </div>
                            </>
                        ) : (
                            <p>
                                {availability.segments === false
                                    ? "Segmentation is unavailable. This dataset needs customer identifiers and revenue data."
                                    : "No segmentation data available."}
                            </p>
                        )}
                    </div>

                    <div className="anv-card anv-chart">
                        <h3>Analysis History</h3>
                        <p>Previously generated insights for this dataset.</p>

                        {history.length === 0 ? (
                            <p>No saved analyses yet.</p>
                        ) : (
                            <div className="anv-history">
                                {history.map((item) => (
                                    <div className="anv-history-item" key={item.id}>
                                        <div>
                                            <strong>
                                                {item.analysis_type
                                                    .replaceAll("_", " ")
                                                    .toUpperCase()}
                                            </strong>
                                            <span>
                                                {new Date(
                                                    item.created_at
                                                ).toLocaleString("en-IN")}
                                            </span>
                                        </div>

                                        <span className="anv-history-status">
                                            Saved
                                        </span>
                                    </div>
                                ))}
                            </div>
                        )}
                    </div>

                    <div className="anv-card anv-chart">
                        <h3>Anomaly Detection</h3>
                        <span className="anv-cache-label">
                            {cacheStatus.anomalies
                                ? "Cached result"
                                : "Freshly generated"}
                        </span>
                        <p>
                            Transactions flagged as unusual by Isolation Forest.
                        </p>

                        {availability.anomalies && anomalies.length > 0 ? (
                            <div className="anv-table-wrap">
                                <table className="anv-table">
                                    <thead>
                                        <tr>
                                            {anomalyColumns.map((column) => (
                                                <th key={column}>{column}</th>
                                            ))}
                                            <th>Status</th>
                                        </tr>
                                    </thead>

                                    <tbody>
                                        {anomalies.map((item, index) => (
                                            <tr key={index}>
                                                {anomalyColumns.map((column) => (
                                                    <td key={column}>
                                                        {formatCell(item[column])}
                                                    </td>
                                                ))}
                                                <td>
                                                    <span className="anv-alert">
                                                        Anomaly
                                                    </span>
                                                </td>
                                            </tr>
                                        ))}
                                    </tbody>
                                </table>
                            </div>
                        ) : (
                            <p>
                                {availability.anomalies === false
                                    ? "Anomaly detection is unavailable. This dataset needs at least 20 rows and 2 numeric columns."
                                    : "No anomalies were returned."}
                            </p>
                        )}
                    </div>
                </>
            )}
        </section>
    );
}
