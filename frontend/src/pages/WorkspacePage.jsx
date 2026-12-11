

import { useState } from "react";
import axios from "axios";
import {
    Upload, Database, FileSpreadsheet, Activity,
    AlertCircle, CheckCircle2, ArrowLeft, Sparkles
} from "lucide-react";
import {
    ResponsiveContainer, BarChart, Bar, XAxis, YAxis,
    Tooltip, CartesianGrid
} from "recharts";
import "../App.css";


const API = "http://localhost:8000";

function App() {
    const [data, setData] = useState(null);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState("");
    const [selectedFile, setSelectedFile] = useState(null);
    const [cleaning, setCleaning] = useState(false);
    const [cleanReport, setCleanReport] = useState(null);

    const handleUpload = async (event) => {
        const file = event.target.files[0];
        if (!file) return;
        setSelectedFile(file);
        setCleanReport(null);

        setLoading(true);
        setError("");
        setData(null);

        const formData = new FormData();
        formData.append("file", file);

        try {
            const response = await axios.post(
                `${API}/api/upload`,
                formData
            );
            setData(response.data);
        } catch (err) {
            setError(
                err.response?.data?.detail || "Unable to process this file."
            );
        } finally {
            setLoading(false);
            event.target.value = "";
        }
    };

    const handleClean = async () => {
        if (!selectedFile) return;

        setCleaning(true);
        setError("");

        const formData = new FormData();
        formData.append("file", selectedFile);

        try {
            const response = await axios.post(
                `${API}/api/clean`,
                formData
            );
            setCleanReport(response.data);
        } catch (err) {
            setError(err.response?.data?.detail || "Cleaning failed.");
        } finally {
            setCleaning(false);
        }
    };

    const formatNumber = (value) =>
        Number(value).toLocaleString("en-IN");

    return (
        <main className="app">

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
                            <p className="error">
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
                                Replace dataset
                                <input
                                    type="file"
                                    accept=".csv,text/csv"
                                    onChange={handleUpload}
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
                                className="clean-button"
                                onClick={handleClean}
                                disabled={cleaning}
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

                        <button className="back-button" onClick={() => setData(null)}>
                            <ArrowLeft size={16} /> Upload another dataset
                        </button>
                    </section>
                )}
            </section>


        </main>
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

export default App;
