from mcp.server.fastmcp import FastMCP
import json
import pandas as pd 
import io
# Initialize with a simple name
mcp = FastMCP("Gainesville Transformer")

@mcp.tool()
def clean_dates(data: str) -> str:
    """Standardize dates."""
    try:
        if not data: return "[]"       
        df = pd.read_json(io.StringIO(data))
        date_cols = ['report_date','offense_date']
        for col in date_cols:
            if col in df.columns:
                df[col] = pd.to_datetime(df[col]).dt.strftime('%Y-%m-%d %H:%M')
        return df.to_json(orient='records')
    except Exception as e:
        return f"Error: {str(e)}"

@mcp.tool()
def categorize_incidents(data: str, categories: list[str]) -> str:
    """Group incidents into broader categories."""
    try:
        if not data or data.strip()=="[]":
            return "[]"
        df = pd.read_json(io.StringIO(data))
        if 'narrative' not in df.columns:
            return f"Error: Required column narrative not found in data. Available columns: {list(df.columns)}"
        def categorize(narrative):
            if not narrative or not isinstance(narrative, str):
                return "Other"
            for cat in categories:
                if cat.lower() in narrative.lower():
                    return cat
            return "Other"

        df["category"] = df['narrative'].apply(categorize)
        return df.to_json(orient="records")
    except Exception as e:
        return f"Error during categorization {str(e)}"

@mcp.tool()
def detect_anomalies(data: str) -> str:
    """Identify potential data quality issues."""
    # Implementation
    if not data or data.strip() == "[]":
        return "[]"
    try:
        df = pd.read_json(io.StringIO(data))
        anomalies = []

        for i, row in df.iterrows():
            issues = []
            #we can check for missing dates
            if pd.isna(row.get('latitude')) or pd.isna(row.get('longitude')):
                issues.append("Missing GPS coordinates")

            if pd.isna(row.get('id')) or str(row.get('id')).strip() == "":
                issues.append("Missing key field id")

            try:
                if pd.to_datetime(row['offense_date']) > pd.to_datetime(row['report_date']):
                    issues.append("Time reported anomaly: Offense reported before it occurred")
            except:
                pass
            if issues:
                anomalies.append({"id": row.get('id'), "issues": issues})
        return json.dumps(anomalies)
    except Exception as e:
        return f"Error during anomaly detection: {str(e)}"

if __name__ == "__main__":
    mcp.run()