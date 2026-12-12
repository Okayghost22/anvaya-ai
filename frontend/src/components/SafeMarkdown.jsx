import { Children, cloneElement, isValidElement, useMemo, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

const SAFE_PROTOCOLS = new Set(["http:", "https:", "mailto:"]);

function safeUrlTransform(url) {
    if (!url) return "";
    const trimmed = String(url).trim();
    if (trimmed.startsWith("/") || trimmed.startsWith("#")) {
        return trimmed;
    }
    try {
        const parsed = new URL(trimmed, "https://anvaya.local");
        if (SAFE_PROTOCOLS.has(parsed.protocol)) {
            return trimmed;
        }
    } catch {
        return "";
    }
    return "";
}

function MarkdownTable({ children, paginateTables = false, pageSize = 10, ...props }) {
    const [page, setPage] = useState(0);
    const [showAll, setShowAll] = useState(false);

    const childNodes = Children.toArray(children);
    const thead = childNodes.find((child) => isValidElement(child) && child.type === "thead") || null;
    const tbody = childNodes.find((child) => isValidElement(child) && child.type === "tbody") || null;
    const otherChildren = childNodes.filter(
        (child) => !isValidElement(child) || (child.type !== "thead" && child.type !== "tbody"),
    );

    const bodyRows = isValidElement(tbody) ? Children.toArray(tbody.props?.children) : [];
    const totalRows = bodyRows.length;
    const shouldPaginate = paginateTables && totalRows > pageSize;
    const totalPages = Math.max(1, Math.ceil(totalRows / pageSize));
    const safePage = Math.min(page, totalPages - 1);
    const startIdx = shouldPaginate && !showAll ? safePage * pageSize : 0;
    const endIdx = shouldPaginate && !showAll ? Math.min(totalRows, startIdx + pageSize) : totalRows;
    const visibleRows = shouldPaginate && !showAll ? bodyRows.slice(startIdx, endIdx) : bodyRows;

    return (
        <div className="md-table-block">
            <div className="md-table-wrap">
                <table {...props}>
                    {thead}
                    {tbody ? cloneElement(tbody, {}, visibleRows) : null}
                    {otherChildren}
                </table>
            </div>
            {shouldPaginate && (
                <div className="md-table-pagination" role="navigation" aria-label="Table pagination">
                    <span className="md-table-count">
                        {showAll
                            ? `Showing all ${totalRows} rows`
                            : `Showing ${startIdx + 1}–${endIdx} of ${totalRows} rows`}
                    </span>
                    <div className="md-table-controls">
                        {!showAll && totalPages > 1 && (
                            <>
                                <button
                                    type="button"
                                    className="md-page-btn"
                                    onClick={() => setPage((p) => Math.max(0, Math.min(p, totalPages - 1) - 1))}
                                    disabled={safePage === 0}
                                >
                                    Previous
                                </button>
                                <span className="md-page-indicator">
                                    Page {safePage + 1} of {totalPages}
                                </span>
                                <button
                                    type="button"
                                    className="md-page-btn"
                                    onClick={() => setPage((p) => Math.min(totalPages - 1, p + 1))}
                                    disabled={safePage >= totalPages - 1}
                                >
                                    Next
                                </button>
                            </>
                        )}
                        <button
                            type="button"
                            className="md-page-btn md-page-toggle"
                            onClick={() => {
                                if (showAll) {
                                    setPage(0);
                                }
                                setShowAll((prev) => !prev);
                            }}
                        >
                            {showAll ? `Paginate (${pageSize}/page)` : `Show all (${totalRows})`}
                        </button>
                    </div>
                </div>
            )}
        </div>
    );
}

const SAFE_LINK = ({ node: _node, href, children, ...props }) => {
    const safeHref = safeUrlTransform(href);
    if (!safeHref) {
        return <span>{children}</span>;
    }
    return (
        <a
            {...props}
            href={safeHref}
            target="_blank"
            rel="noopener noreferrer"
        >
            {children}
        </a>
    );
};

export default function SafeMarkdown({ children, paginateTables = false, pageSize = 10 }) {
    const components = useMemo(
        () => ({
            a: SAFE_LINK,
            table: ({ node: _node, children: tableChildren, ...props }) => (
                <MarkdownTable paginateTables={paginateTables} pageSize={pageSize} {...props}>
                    {tableChildren}
                </MarkdownTable>
            ),
        }),
        [paginateTables, pageSize],
    );

    return (
        <ReactMarkdown
            remarkPlugins={[remarkGfm]}
            urlTransform={safeUrlTransform}
            components={components}
        >
            {children || ""}
        </ReactMarkdown>
    );
}
