
import { useEffect, useState } from "react";
import axios from "axios";
import ReactMarkdown from "react-markdown";
import {
    FileText, Download, RefreshCw, FilePlus2,
    Clock, AlertCircle, CheckCircle2
} from "lucide-react";
import "./ReportsPage.css";

const API = "http://127.0.0.1:8000/api";

function ReportsPage() {
    const [datasets, setDatasets] = useState([]);
    const [selectedId, setSelectedId] = useState("");
    const [reports, setReports] = useState([]);
    const [selectedReport, setSelectedReport] = useState(null);
    const [loading, setLoading] = useState(false);
    const [generating, setGenerating] = useState(false);
    const [error, setError] = useState("");
    const [message, setMessage] = useState("");

    useEffect(() => {
        loadDatasets();
    }, []);

    useEffect(() => {
        if (selectedId) {
            loadReports(selectedId);
        }
    }, [selectedId]);

    const loadDatasets = async () => {
        try {
            setLoading(true);
            const response = await axios.get(`${API}/datasets`);

            const data = Array.isArray(response.data)
                ? response.data
                : response.data.datasets || [];

            const ready = data.filter(
                dataset => dataset.status?.toLowerCase() === "ready"
            );

            setDatasets(ready);

            if (ready.length > 0) {
                setSelectedId(String(ready[0].id));
            }
        } catch (err) {
            setError("Could not load datasets. Check the backend connection.");
        } finally {
            setLoading(false);
        }
    };

    const loadReports = async (datasetId) => {
        try {
            setError("");
            setSelectedReport(null);

            const response = await axios.get(
                `${API}/reports/datasets/${datasetId}`
            );

            const history = response.data.reports || [];
            setReports(history);

            if (history.length > 0) {
                await viewReport(history[0].id);
            }
        } catch (err) {
            setReports([]);
            setError(
                err.response?.data?.detail || "Could not load report history."
            );
        }
    };

    const viewReport = async (reportId) => {
        try {
            setError("");
            const response = await axios.get(`${API}/reports/${reportId}`);
            setSelectedReport(response.data);
        } catch (err) {
            setError(
                err.response?.data?.detail || "Could not open this report."
            );
        }
    };

    const generateReport = async () => {
        if (!selectedId) return;

        try {
            setGenerating(true);
            setError("");
            setMessage("");

            const response = await axios.post(
                `${API}/reports/datasets/${selectedId}`
            );

            setMessage("Business report generated successfully.");

            await loadReports(selectedId);
            await viewReport(response.data.report_id);
        } catch (err) {
            setError(
                err.response?.data?.detail || "Report generation failed."
            );
        } finally {
            setGenerating(false);
        }
    };

    const downloadReport = () => {
        if (!selectedReport) return;

        window.open(
            `${API}/reports/${selectedReport.id}/download`,
            "_blank"
        );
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
                        onChange={e => setSelectedId(e.target.value)}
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
                <div className="report-alert error">
                    <AlertCircle size={17} />
                    {error}
                </div>
            )}

            {message && (
                <div className="report-alert success">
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
                            <span className="report-count">{reports.length}</span>
                        </div>

                        {reports.length === 0 ? (
                            <div className="history-empty">
                                No reports generated for this dataset yet.
                            </div>
                        ) : (
                            reports.map(report => (
                                <button
                                    key={report.id}
                                    className={`report-history-item ${selectedReport?.id === report.id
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
                                        className="download-report-btn"
                                        onClick={downloadReport}
                                    >
                                        <Download size={16} />
                                        Download
                                    </button>
                                </div>

                                <div className="report-markdown">
                                    <ReactMarkdown>
                                        {selectedReport.content}
                                    </ReactMarkdown>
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
