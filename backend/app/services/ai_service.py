
import os
import json
from dotenv import load_dotenv
from groq import Groq

load_dotenv()


def build_business_context(data):
    blocked_keys = {
        "customers",
        "customer_records",
        "customer_details",
        "customer_labels",
        "customer_ids",
        "transactions",
        "transaction_records",
        "anomalies",
        "anomaly_records",
        "anomaly_rows",
        "rows",
        "raw_data",
        "records"
    }

    identity_keys = {
        "customer_id",
        "customerid",
        "transaction_id",
        "transactionid",
        "row_id",
        "email",
        "phone",
        "name",
        "address"
    }

    def clean(value, key=""):
        key_lower = key.lower()

        if key_lower in blocked_keys:
            return None

        if isinstance(value, dict):
            cleaned = {}

            for child_key, child_value in value.items():
                cleaned_value = clean(child_value, child_key)

                if cleaned_value is not None:
                    cleaned[child_key] = cleaned_value

            return cleaned

        if isinstance(value, list):
            # Exclude lists of individual records if they contain identifiers.
            if any(
                isinstance(item, dict)
                and any(k.lower() in identity_keys for k in item)
                for item in value
            ):
                return None

            return [clean(item, key) for item in value[:30]]

        if isinstance(value, (str, int, float, bool)) or value is None:
            return value

        return str(value)

    return clean(data)


def generate_business_insights(analytics_data):
    api_key = os.getenv("GROQ_API_KEY")
    model = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")

    if not api_key:
        raise RuntimeError("GROQ_API_KEY is not configured.")

    client = Groq(api_key=api_key)

    system_prompt = """
You are ANVAYA, an expert Business Intelligence and Decision Support AI.

Your job is to translate computed business analytics into clear,
evidence-based business decisions.

Return a professional Markdown report using exactly these sections:

# Executive Summary
Give a concise overview of the dataset and its most important findings.

# Key Business Findings
Explain the strongest findings from the supplied analytics.
For each finding:
- State the finding.
- Cite the supporting metric or result from the input.
- Explain its business meaning.

# Risk Assessment
Identify potential business risks supported by the available data.
For each risk, explain:
- Risk
- Supporting evidence
- Possible business consequence

# Recommended Actions
Provide up to 5 practical recommendations.

For every recommendation use this format:
### [Priority: High / Medium / Low] Recommendation title
- **Action:** What the business should do.
- **Reason:** Why this action is recommended.
- **Evidence:** Which supplied analytics support it.
- **Expected impact:** Describe the likely direction of impact.
- **Measurement:** What KPI should be monitored to assess success.

# Business Opportunities
Identify realistic opportunities suggested by the analytics.

# Limitations
Mention missing information, weak model performance, uncertainty,
or limitations that could affect the recommendations.

IMPORTANT RULES:
1. Use only facts and metrics present in the supplied analytics.
2. Never invent revenue, profit, percentages, customer behavior,
   market conditions, or financial impact.
3. Never promise a specific business outcome.
4. Distinguish historical observations from model predictions.
5. Label forecasts clearly as predictions.
6. Do not claim causation from correlation or descriptive statistics.
7. If evidence is insufficient, explicitly say so.
8. Do not expose individual customer or transaction identities.
9. Prioritize recommendations based on evidence and business relevance.
10. Use concise, professional language understandable to business users.
"""

    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {
                "role": "user",
                "content": (
                    "Analyze these computed business analytics:\n"
                    + json.dumps(build_business_context(analytics_data), default=str)
                )
            }
        ],
        temperature=0.3,
        max_completion_tokens=2000
    )

    return response.choices[0].message.content
