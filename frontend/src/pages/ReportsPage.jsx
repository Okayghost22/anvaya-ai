import { useCallback, useEffect, useState } from "react";
import {
    FileText,
    Download,
    RefreshCw,
    FilePlus2,
    Clock,
    AlertCircle,
    CheckCircle2,
} from "lucide-react";
import SafeMarkdown from "../components/SafeMarkdown";
import api, {
    extractErrorMessage,
    getSelectedDatasetId,
    setSelectedDatasetId,
} from "../api";
import "./ReportsPage.css";

function ReportsPage() {
    const [datasets, setDatasets] = useState([]);
    const [selectedId, setSelectedId] = useState("");
    const [reports, setReports] = useState([]);
    const [selectedReport, setSelectedReport] = useState(null);
    const [loading, setLoading] = useState(true);
    const [generating, setGenerating] = useState(false);
    const [downloading, setDownloading] = useState(false);
    const [error, setError] = useState("");
    const [message, setMessage] = useState("");

    const viewReport = useCallback(async (reportId) => {
        try {
            setError("");
            const response = await api.get(`/api/reports/${reportId}`);
            setSelectedReport(response.data);
        } catch (err) {
            setError(
                extractErrorMessage(err, "Could not open this report.")
            );
        }
    }, []);

    const loadReports = useCallback(
        async (datasetId) => {
            if (!datasetId) {
                setReports([]);
                setSelectedReport(null);
                return;
            }
            try {
                setError("");
                setSelectedReport(null);

                const response = await api.get(
                    `/api/reports/datasets/${datasetId}`
                );

                const history = response.data.reports || [];
                setReports(history);

                if (history.length > 0) {
                    await viewReport(history[0].id);
                }
            } catch (err) {
                setReports([]);
                setError(
                    extractErrorMessage(err, "Could not load report history.")
                );
            }
        },
        [viewReport]
    );

    const loadDatasets = useCallback(async () => {
        try {
            setLoading(true);
            setError("");
            const response = await api.get("/api/datasets");

            const data = Array.isArray(response.data)
                ? response.data
                : response.data.datasets || [];

            const ready = data.filter(
                (dataset) => dataset.status?.toLowerCase() === "ready"
            );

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
            setError(
                extractErrorMessage(
                    err,
                    "Could not load datasets. Check the backend connection."
                )
            );
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => {
        void loadDatasets();
    }, [loadDatasets]);

    useEffect(() => {
        if (selectedId) {
            void loadReports(selectedId);
        }
    }, [selectedId, loadReports]);

    const handleDatasetChange = (nextId) => {
        setSelectedId(nextId);
        setSelectedDatasetId(nextId);
        setMessage("");
        setError("");
    };

    const generateReport = async () => {
        if (!selectedId || generating) return;

        try {
            setGenerating(true);
            setError("");
            setMessage("");

            const response = await api.post(
                `/api/reports/datasets/${selectedId}`
            );

            setMessage("Business report generated successfully.");

            await loadReports(selectedId);
            await viewReport(response.data.report_id);
        } catch (err) {
            setError(
                extractErrorMessage(err, "Report generation failed.")
            );
        } finally {
            setGenerating(false);
        }
    };

    const downloadReport = async () => {
        if (!selectedReport || downloading) return;

        try {
            setDownloading(true);
            setError("");

            const response = await api.get(
                `/api/reports/${selectedReport.id}/download`,
                { responseType: "blob" }
            );

            const disposition =
                response.headers?.["content-disposition"] || "";
            const match = disposition.match(/filename="?([^"]+)"?/i);
            const filename =
                match?.[1] || `anvaya_report_${selectedReport.id}.md`;

            const blobUrl = URL.createObjectURL(
                new Blob([response.data], {
                    type: "text/markdown;charset=utf-8",
                })
            );
            const link = document.createElement("a");
            link.href = blobUrl;
            link.setAttribute("download", filename);
            document.body.appendChild(link);
            link.click();
            link.remove();
            URL.revokeObjectURL(blobUrl);
        } catch (err) {
            setError(
                extractErrorMessage(err, "Could not download this report.")
            );
        } finally {
            setDownloading(false);
        }
    };

    return (
        <div className="reports-page">
            <section className="reports-header">
                <div>
                    <span className="reports-eyebrow">
                        BUSINESS INTELLIGENCE / REPORTING
                    </span>
                    <h1>Business <span>Reports.</span></h1>
                    <p>
                        Turn your analytics into structured business
                        intelligence reports.
                    </p>
                </div>

                <div className="reports-header-icon">
                    <FileText size={30} />
                </div>
            </section>

            <section className="reports-toolbar">
                <div className="reports-selector">
                    <label htmlFor="report-dataset">SELECT DATASET</label>
                    <select
                        id="report-dataset"
                        value={selectedId}
                        onChange={(e) => handleDatasetChange(e.target.value)}
                        disabled={loading || datasets.length === 0 || generating}
                    >
                        {datasets.length === 0 && (
                            <option value="">No datasets available</option>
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
                    className="generate-report-btn"
                    onClick={generateReport}
                    disabled={!selectedId || generating}
                >
                    {generating ? (
                        <RefreshCw size={16} className="spin" />
                    ) : (
                        <FilePlus2 size={16} />
                    )}
                    {generating ? "Generating..." : "Generate Report"}
                </button>
            </section>

            {error && (
                <div className="report-alert error" role="alert">
                    <AlertCircle size={17} />
                    {error}
                </div>
            )}

            {message && (
                <div className="report-alert success" role="status">
                    <CheckCircle2 size={17} />
                    {message}
                </div>
            )}

            {loading ? (
                <div className="reports-empty">Loading datasets...</div>
            ) : datasets.length === 0 ? (
                <div className="reports-empty">
                    <FileText size={34} />
                    <h3>No datasets available</h3>
                    <p>Upload a CSV dataset in your Data Workspace first.</p>
                </div>
            ) : (
                <div className="reports-layout">
                    <aside className="reports-history">
                        <div className="reports-section-heading">
                            <div>
                                <span>ARCHIVE</span>
                                <h2>Report History</h2>
                            </div>
                            <span className="report-count">
                                {reports.length}
                            </span>
                        </div>

                        {reports.length === 0 ? (
                            <div className="history-empty">
                                No reports generated for this dataset yet.
                            </div>
                        ) : (
                            reports.map((report) => (
                                <button
                                    type="button"
                                    key={report.id}
                                    className={`report-history-item ${
                                        selectedReport?.id === report.id
                                            ? "selected"
                                            : ""
                                    }`}
                                    onClick={() => viewReport(report.id)}
                                >
                                    <FileText size={18} />
                                    <span className="history-item-content">
                                        <strong>{report.title}</strong>
                                        <small>
                                            <Clock size={12} />
                                            {report.created_at
                                                ? new Date(
                                                      report.created_at
                                                  ).toLocaleString()
                                                : "Date unavailable"}
                                        </small>
                                    </span>
                                </button>
                            ))
                        )}
                    </aside>

                    <section className="report-preview">
                        {selectedReport ? (
                            <>
                                <div className="report-preview-toolbar">
                                    <div>
                                        <span>REPORT PREVIEW</span>
                                        <h2>{selectedReport.title}</h2>
                                    </div>

                                    <button
                                        type="button"
                                        className="download-report-btn"
                                        onClick={downloadReport}
                                        disabled={downloading}
                                    >
                                        <Download size={16} />
                                        {downloading
                                            ? "Downloading..."
                                            : "Download"}
                                    </button>
                                </div>

                                <div className="report-markdown">
                                    <SafeMarkdown key={selectedReport.id} paginateTables pageSize={10}>
                                        {selectedReport.content}
                                    </SafeMarkdown>
                                </div>
                            </>
                        ) : (
                            <div className="reports-empty preview-empty">
                                <FileText size={34} />
                                <h3>No report selected</h3>
                                <p>
                                    Generate a report or select one from
                                    your report history.
                                </p>
                            </div>
                        )}
                    </section>
                </div>
            )}
        </div>
    );
}

export default ReportsPage;
