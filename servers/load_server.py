import sqlite3
import pandas as pd
from mcp.server.fastmcp import FastMCP
import io
import json
mcp = FastMCP("Gainesville Loader")

@mcp.tool()
def save_to_sqlite(data: str, table_name: str) -> str:
    """Save processed data to SQLite database."""
    try:
        df = pd.read_json(io.StringIO(data))
        with sqlite3.connect("data/incidents.db") as con:
        
            df.to_sql(table_name, con, if_exists='append', index=False)
            return f"Successfully saved {len(df)} rows to table {table_name}"
    except Exception as e:
        return (f"Error occurred {str(e)}")

@mcp.tool()
def query_database(sql: str) -> str:
    """Execute a SQL query on the processed data."""
    try:
        with sqlite3.connect("data/incidents.db") as con:
            df = pd.read_sql_query(sql, con)
            return df.to_json(orient="records")
    except Exception as e:
        return (f"Query execution ran into issues {str(e)}")
    

@mcp.tool()
def generate_summary(table_name: str) -> str:
    """Generate summary statistics for a table."""
    try:
        with sqlite3.connect("data/incidents.db") as con:
            df = pd.read_sql_query(f"SELECT * FROM {table_name}", con)
            summary = df.describe(include='all')
            return json.dumps(summary.to_dict())
        

    except Exception as e:
        return f"Could not summarize {str(e)}"

if __name__=="__main__":
    mcp.run()