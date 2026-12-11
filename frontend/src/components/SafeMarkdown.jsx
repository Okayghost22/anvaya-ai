import ReactMarkdown from "react-markdown";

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

const SAFE_COMPONENTS = {
    a: ({ node: _node, href, children, ...props }) => {
        const safeHref = safeUrlTransform(href);
        if (!safeHref) {
            return <span>{children}</span>;
        }
        return (
            <a
                href={safeHref}
                target="_blank"
                rel="noopener noreferrer"
                {...props}
            >
                {children}
            </a>
        );
    },
};

export default function SafeMarkdown({ children }) {
    return (
        <ReactMarkdown
            urlTransform={safeUrlTransform}
            components={SAFE_COMPONENTS}
        >
            {children || ""}
        </ReactMarkdown>
    );
}
