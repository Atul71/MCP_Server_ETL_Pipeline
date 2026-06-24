import requests
from mcp.server.fastmcp import FastMCP
import json
from loguru import logger

_dataset = None
mcp = FastMCP("Gainesville Extractor")

@mcp.tool()
def fetch_incidents(limit: int = 100, offset: int = 0) -> str:
    """Fetch crime incident data from Gainesville API"""
    global _dataset
    
    url = "https://data.cityofgainesville.org/resource/gvua-xt9q.json"
    params = {
            "$offset" : offset,
            "$limit" : limit
    }
    try:
        response = requests.get(url, params = params)
        response.raise_for_status()
        data = response.json()
        _dataset = json.dumps(data)
        logger.info(f"Loaded {len(_dataset)} samples")
        
    except Exception as e:
        print(f"Unexpected error occurred {e}")

    return _dataset


@mcp.tool()
def get_incident_types() -> list[str]:
    result = []
    try:
        global _dataset
        if _dataset is None:
            _dataset = fetch_incidents()
        dataset = _dataset
        if dataset is None:
            raise ValueError("Dataset is None, fetching failed")
        data = json.loads(dataset)
        
        for item in data:
            if item.get('narrative'):
                result.append(item.get('narrative'))
        result = list(set(result))
    except Exception as e:
        print(f"Unexpected error occurred")

    return sorted(result)
        

@mcp.resource("schema://incidents")
def get_schema() -> str:
    """Return the schema of the incidents data."""
    # Implementation
    global _dataset
    result = ""
    try:
        if _dataset:
            dataset = _dataset
        else:
            dataset = fetch_incidents()
        if not dataset:
            return "Could not retrieve data from API"
        data = json.loads(dataset)
        if isinstance(data, list) and len(data)>0:
            result = ",".join(data[0].keys())
    except Exception as e:
        return f"Error generating schema {e}"
    
    return result

if __name__ == "__main__":
    mcp.run()