import { useCallback, useEffect, useState } from "react";
import {
    Upload,
    Database,
    FileSpreadsheet,
    Activity,
    AlertCircle,
    CheckCircle2,
    ArrowLeft,
    Sparkles,
    Trash2,
} from "lucide-react";
import {
    ResponsiveContainer,
    BarChart,
    Bar,
    XAxis,
    YAxis,
    Tooltip,
    CartesianGrid,
} from "recharts";
import api, {
    extractErrorMessage,
    getSelectedDatasetId,
    setSelectedDatasetId,
} from "../api";
import "../App.css";

function WorkspacePage() {
    const [data, setData] = useState(null);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState("");
    const [feedback, setFeedback] = useState("");
    const [selectedFile, setSelectedFile] = useState(null);
    const [cleaning, setCleaning] = useState(false);
    const [cleanReport, setCleanReport] = useState(null);

    const [savedDatasets, setSavedDatasets] = useState([]);
    const [loadingDatasets, setLoadingDatasets] = useState(true);
    const [deletingId, setDeletingId] = useState(null);
    const [activeDatasetId, setActiveDatasetId] = useState(() =>
        getSelectedDatasetId()
    );

    const loadSavedDatasets = useCallback(async () => {
        setLoadingDatasets(true);
        try {
            const response = await api.get("/api/datasets");
            const list = Array.isArray(response.data)
                ? response.data
                : response.data.datasets || [];
            setSavedDatasets(list);

            const currentSelected = getSelectedDatasetId();
            if (
                currentSelected &&
                !list.some((item) => String(item.id) === String(currentSelected))
            ) {
                setSelectedDatasetId("");
                setActiveDatasetId("");
            }
        } catch (err) {
            setError(
                extractErrorMessage(err, "Unable to load your saved datasets.")
            );
        } finally {
            setLoadingDatasets(false);
        }
    }, []);

    useEffect(() => {
        loadSavedDatasets();
    }, [loadSavedDatasets]);

    const MAX_FILE_BYTES = 10 * 1024 * 1024;

    const handleUpload = async (event) => {
        const file = event.target.files[0];
        if (!file || loading) return;

        if (!file.name.toLowerCase().endsWith(".csv")) {
            setError("Upload a CSV file.");
            event.target.value = "";
            return;
        }
        if (file.size === 0) {
            setError("Dataset is empty.");
            event.target.value = "";
            return;
        }
        if (file.size > MAX_FILE_BYTES) {
            setError("Maximum file size is 10 MB.");
            event.target.value = "";
            return;
        }

        setSelectedFile(file);
        setCleanReport(null);
        setLoading(true);
        setError("");
        setFeedback("");
        setData(null);

        const formData = new FormData();
        formData.append("file", file);

        try {
            const response = await api.post("/api/upload", formData);
            setData(response.data);
            if (response.data?.dataset_id) {
                const idStr = String(response.data.dataset_id);
                setSelectedDatasetId(idStr);
                setActiveDatasetId(idStr);
            }
            setFeedback(`Uploaded "${file.name}" successfully.`);
            await loadSavedDatasets();
        } catch (err) {
            setError(
                extractErrorMessage(err, "Unable to process this file.")
            );
        } finally {
            setLoading(false);
            event.target.value = "";
        }
    };

    const handleClean = async () => {
        if (!selectedFile || cleaning) return;

        setCleaning(true);
        setError("");
        setFeedback("");

        const formData = new FormData();
        formData.append("file", selectedFile);

        try {
            const response = await api.post("/api/clean", formData);
            setCleanReport(response.data);
        } catch (err) {
            setError(extractErrorMessage(err, "Cleaning failed."));
        } finally {
            setCleaning(false);
        }
    };


    const handleDownloadCleaned = async () => {
        if (!selectedFile || !cleanReport) return;

        setError("");
        setFeedback("");

        try {
            const formData = new FormData();
            formData.append("file", selectedFile);

            const response = await api.post(
                "/api/clean/download",
                formData,
                { responseType: "blob" }
            );

            const blob = new Blob([response.data], {
                type: "text/csv;charset=utf-8;"
            });

            const downloadUrl = window.URL.createObjectURL(blob);
            const link = document.createElement("a");

            link.href = downloadUrl;
            link.download = `${selectedFile.name.replace(/\.csv$/i, "")}_cleaned.csv`;

            document.body.appendChild(link);
            link.click();
            link.remove();

            window.URL.revokeObjectURL(downloadUrl);

            setFeedback("Cleaned dataset downloaded successfully.");
        } catch (err) {
            setError("Unable to download the cleaned dataset. Please try again.");
        }
    };


    const handleSelectSavedDataset = (dataset) => {
        const idStr = String(dataset.id);
        setSelectedDatasetId(idStr);
        setActiveDatasetId(idStr);
        setError("");
        setFeedback(
            `Selected "${dataset.filename}" for Analytics, AI Insights and Reports.`
        );
    };

    const handleDeleteDataset = async (dataset) => {
        if (deletingId !== null) return;

        setDeletingId(dataset.id);
        setError("");
        setFeedback("");

        try {
            await api.delete(`/api/datasets/${dataset.id}`);
            setSavedDatasets((prev) =>
                prev.filter((item) => item.id !== dataset.id)
            );
            if (String(activeDatasetId) === String(dataset.id)) {
                setSelectedDatasetId("");
                setActiveDatasetId("");
            }
            if (data?.dataset_id === dataset.id) {
                setData(null);
                setSelectedFile(null);
                setCleanReport(null);
            }
            setFeedback(`Deleted "${dataset.filename}".`);
        } catch (err) {
            setError(
                extractErrorMessage(err, "Could not delete the selected dataset.")
            );
        } finally {
            setDeletingId(null);
        }
    };

    const formatNumber = (value) =>
        Number(value ?? 0).toLocaleString("en-IN");

    return (
        <section className="workspace">
            <div className="workspace-heading">
                <div>
                    <p className="eyebrow">YOUR DATA, UNDERSTOOD</p>
                    <h1>Data workspace<span>.</span></h1>
                    <p className="subheading">
                        Bring your business data. We'll uncover what matters.
                    </p>
                </div>
                <div className="workspace-label">
                    <Database size={17} /> ANALYTICS ENGINE
                </div>
            </div>

            {feedback && (
                <div className="workspace-feedback success" role="status">
                    <CheckCircle2 size={16} />
                    <span>{feedback}</span>
                </div>
            )}

            {error && data && (
                <div className="workspace-feedback error" role="alert">
                    <AlertCircle size={16} />
                    <span>{error}</span>
                </div>
            )}

            {!data && (
                <section className="upload-section">
                    <div className="upload-icon">
                        <Upload size={25} />
                    </div>
                    <h2>Start with your data.</h2>
                    <p>
                        Upload a CSV file to inspect, clean and understand
                        your business dataset.
                    </p>

                    <label className="upload-button">
                        <Upload size={16} />
                        {loading ? "Analysing dataset..." : "Choose CSV file"}
                        <input
                            type="file"
                            accept=".csv,text/csv"
                            onChange={handleUpload}
                            disabled={loading}
                            hidden
                        />
                    </label>

                    <span className="file-hint">
                        CSV FORMAT · MAXIMUM 10 MB
                    </span>

                    {loading && <p className="loading">Processing your dataset...</p>}

                    {error && (
                        <p className="error" role="alert">
                            <AlertCircle size={16} /> {error}
                        </p>
                    )}
                </section>
            )}

            {data && (
                <section className="results">
                    <div className="dataset-title">
                        <div>
                            <p className="eyebrow">DATASET OVERVIEW</p>
                            <h2><FileSpreadsheet size={22} /> {data.filename}</h2>
                        </div>
                        <label className="replace-button">
                            {loading ? "Uploading..." : "Replace dataset"}
                            <input
                                type="file"
                                accept=".csv,text/csv"
                                onChange={handleUpload}
                                disabled={loading}
                                hidden
                            />
                        </label>
                    </div>

                    <div className="metric-grid">
                        <Metric icon={<Database />} label="Total records" value={formatNumber(data.rows)} />
                        <Metric icon={<Activity />} label="Total columns" value={formatNumber(data.columns_count)} />
                        <Metric icon={<AlertCircle />} label="Missing values" value={formatNumber(data.missing_values)} />
                        <Metric icon={<CheckCircle2 />} label="Duplicate rows" value={formatNumber(data.duplicate_rows)} />
                    </div>

                    <div className="analytics-grid">
                        <div className="data-panel chart-panel">
                            <div className="panel-heading">
                                <div>
                                    <p className="eyebrow">04 / GEOGRAPHY</p>
                                    <h3>Revenue by region</h3>
                                </div>
                            </div>
                            {data.revenue_by_region.length > 0 ? (
                                <ResponsiveContainer width="100%" height={260}>
                                    <BarChart data={data.revenue_by_region}>
                                        <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#ded8cc" />
                                        <XAxis dataKey="name" tick={{ fill: "#77766f", fontSize: 11 }} />
                                        <YAxis tick={{ fill: "#77766f", fontSize: 10 }} />
                                        <Tooltip />
                                        <Bar dataKey="revenue" fill="#b96d4c" radius={[4, 4, 0, 0]} />
                                    </BarChart>
                                </ResponsiveContainer>
                            ) : <p>No Region and Revenue columns found.</p>}
                        </div>

                        <div className="data-panel chart-panel">
                            <div className="panel-heading">
                                <div>
                                    <p className="eyebrow">05 / PRODUCT MIX</p>
                                    <h3>Revenue by category</h3>
                                </div>
                            </div>
                            {data.revenue_by_category.length > 0 ? (
                                <ResponsiveContainer width="100%" height={260}>
                                    <BarChart data={data.revenue_by_category}>
                                        <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#ded8cc" />
                                        <XAxis dataKey="name" tick={{ fill: "#77766f", fontSize: 11 }} />
                                        <YAxis tick={{ fill: "#77766f", fontSize: 10 }} />
                                        <Tooltip />
                                        <Bar dataKey="revenue" fill="#18232d" radius={[4, 4, 0, 0]} />
                                    </BarChart>
                                </ResponsiveContainer>
                            ) : <p>No Category and Revenue columns found.</p>}
                        </div>
                    </div>

                    <div className="data-panel cleaning-panel">
                        <div className="panel-heading">
                            <div>
                                <p className="eyebrow">06 / DATA QUALITY</p>
                                <h3>Clean your dataset</h3>
                            </div>
                            <Sparkles color="#b96d4c" />
                        </div>

                        <p className="clean-description">
                            Remove duplicate rows and intelligently handle missing values
                            using statistical imputation.
                        </p>

                        <button
                            type="button"
                            className="clean-button"
                            onClick={handleClean}
                            disabled={cleaning || !selectedFile}
                        >
                            <Sparkles size={16} />
                            {cleaning ? "Cleaning dataset..." : "Run data cleaning"}
                        </button>

                        {cleanReport && (
                            <div className="clean-report">
                                <h4>Cleaning report</h4>
                                <div className="clean-stats">
                                    <div>
                                        <strong>{cleanReport.rows_removed}</strong>
                                        <span>Rows removed</span>
                                    </div>
                                    <div>
                                        <strong>{cleanReport.duplicates_removed}</strong>
                                        <span>Duplicates removed</span>
                                    </div>
                                    <div>
                                        <strong>{cleanReport.missing_values_before}</strong>
                                        <span>Missing before</span>
                                    </div>
                                    <div>
                                        <strong>{cleanReport.missing_values_after}</strong>
                                        <span>Missing after</span>
                                    </div>
                                </div>
                                <p className="success-message">
                                    <CheckCircle2 size={16} />
                                    Cleaning completed. Review the report above.
                                </p>
                                <button
                                    type="button"
                                    className="clean-button"
                                    onClick={handleDownloadCleaned}
                                >
                                    <FileSpreadsheet size={16} />
                                    Download Cleaned CSV
                                </button>
                            </div>
                        )}
                    </div>

                    <div className="data-panel">
                        <div className="panel-heading">
                            <div>
                                <p className="eyebrow">01 / STRUCTURE</p>
                                <h3>Column overview</h3>
                            </div>
                            <span>{data.columns_count} FIELDS</span>
                        </div>
                        <div className="column-list">
                            {data.column_names.map((column) => (
                                <span className="column-chip" key={column}>{column}</span>
                            ))}
                        </div>
                    </div>

                    <div className="data-panel">
                        <div className="panel-heading">
                            <div>
                                <p className="eyebrow">02 / EXPLORATION</p>
                                <h3>Dataset preview</h3>
                            </div>
                            <span>FIRST 10 ROWS</span>
                        </div>
                        <div className="table-wrap">
                            <table>
                                <thead>
                                    <tr>
                                        {data.column_names.map((column) => (
                                            <th key={column}>{column}</th>
                                        ))}
                                    </tr>
                                </thead>
                                <tbody>
                                    {data.preview.map((row, index) => (
                                        <tr key={index}>
                                            {data.column_names.map((column) => (
                                                <td key={column}>
                                                    {row[column] === null ? "—" : String(row[column])}
                                                </td>
                                            ))}
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                        </div>
                    </div>

                    {Object.keys(data.numeric_summary).length > 0 && (
                        <div className="data-panel">
                            <div className="panel-heading">
                                <div>
                                    <p className="eyebrow">03 / STATISTICS</p>
                                    <h3>Numerical summary</h3>
                                </div>
                                <span>NUMERIC FEATURES</span>
                            </div>
                            <div className="table-wrap">
                                <table>
                                    <thead>
                                        <tr>
                                            <th>Metric</th>
                                            {Object.keys(data.numeric_summary).map((column) => (
                                                <th key={column}>{column}</th>
                                            ))}
                                        </tr>
                                    </thead>
                                    <tbody>
                                        {["count", "mean", "std", "min", "25%", "50%", "75%", "max"].map((metric) => (
                                            <tr key={metric}>
                                                <td><strong>{metric}</strong></td>
                                                {Object.keys(data.numeric_summary).map((column) => (
                                                    <td key={column}>
                                                        {data.numeric_summary[column][metric] ?? "—"}
                                                    </td>
                                                ))}
                                            </tr>
                                        ))}
                                    </tbody>
                                </table>
                            </div>
                        </div>
                    )}

                    <button
                        type="button"
                        className="back-button"
                        onClick={() => setData(null)}
                    >
                        <ArrowLeft size={16} /> Upload another dataset
                    </button>
                </section>
            )}

            <section className="data-panel saved-datasets-panel">
                <div className="panel-heading">
                    <div>
                        <p className="eyebrow">YOUR DATASETS</p>
                        <h3>Saved datasets</h3>
                    </div>
                    <span>{savedDatasets.length} SAVED</span>
                </div>

                {loadingDatasets ? (
                    <p className="subheading">Loading your datasets...</p>
                ) : savedDatasets.length === 0 ? (
                    <p className="subheading">
                        No datasets uploaded yet. Upload a CSV above to begin.
                    </p>
                ) : (
                    <div className="saved-datasets-list">
                        {savedDatasets.map((dataset) => {
                            const isSelected =
                                String(activeDatasetId) === String(dataset.id);
                            const isReady =
                                dataset.status?.toLowerCase() === "ready";
                            const rowCount =
                                dataset.rows ?? dataset.row_count ?? 0;
                            const colCount =
                                dataset.columns ?? dataset.column_count ?? 0;

                            return (
                                <div
                                    key={dataset.id}
                                    className={`saved-dataset-row ${isSelected ? "selected" : ""}`}
                                >
                                    <div className="saved-dataset-meta">
                                        <strong>{dataset.filename}</strong>
                                        <span>
                                            {formatNumber(rowCount)} rows · {formatNumber(colCount)} columns · Status: {dataset.status || "unknown"}
                                        </span>
                                    </div>

                                    <div className="saved-dataset-actions">
                                        <button
                                            type="button"
                                            className={`dataset-select-btn ${isSelected ? "active" : ""}`}
                                            onClick={() => handleSelectSavedDataset(dataset)}
                                            disabled={!isReady || deletingId === dataset.id}
                                        >
                                            {isSelected
                                                ? "Active dataset"
                                                : isReady
                                                    ? "Use dataset"
                                                    : "Processing..."}
                                        </button>
                                        <button
                                            type="button"
                                            className="dataset-delete-btn"
                                            onClick={() => handleDeleteDataset(dataset)}
                                            disabled={deletingId === dataset.id}
                                            aria-label={`Delete ${dataset.filename}`}
                                        >
                                            <Trash2 size={14} />
                                            {deletingId === dataset.id
                                                ? "Deleting..."
                                                : "Delete"}
                                        </button>
                                    </div>
                                </div>
                            );
                        })}
                    </div>
                )}
            </section>
        </section>
    );
}

function Metric({ icon, label, value }) {
    return (
        <div className="metric">
            <div className="metric-icon">{icon}</div>
            <p>{label}</p>
            <strong>{value}</strong>
        </div>
    );
}

export default WorkspacePage;
