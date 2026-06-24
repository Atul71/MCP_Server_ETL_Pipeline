import pytest
import json
import pandas as pd
from servers.transform_server import clean_dates, categorize_incidents, detect_anomalies

SAMPLE_TEST_DATA = json.dumps([
    {
        "id": "G123",
        "report_date": "2026-02-15T10:00:00",
        "offense_date": "2026-02-15T08:00:00",
        "narrative": "A theft occurred at the stadium.",
        "latitude": 29.6436,
        "longitude": -82.3549
    },
    { #induced anomaly in this record
        "id": "G124",
        "report_date": "2026-02-10T12:00:00",
        "offense_date": "2026-02-11T12:00:00", 
        "narrative": "Vandalism near Midtown.",
        "latitude": None,
        "longitude": None
    }
])

def test_clean_dates():
    result_json = clean_dates(SAMPLE_TEST_DATA)
    data = json.loads(result_json)
    assert data[0]['report_date'] == "2026-02-15 10:00"
    assert data[0]['offense_date'] == "2026-02-15 08:00"

def test_detect_anomalies():
    result_json = clean_dates(SAMPLE_TEST_DATA)
    data = detect_anomalies(result_json)
    data = json.loads(data)
    issues = None
    for item in data:
        if item['id']=='G124':
            issues = item
            break

    assert "Missing GPS coordinates" in issues["issues"]
    assert "Time reported anomaly: Offense reported before it occurred" in issues["issues"]

def test_categorize_incidents():
    categories = ["Theft", "Vandalism", "Vehicle"]
    result_json = categorize_incidents(SAMPLE_TEST_DATA, categories)
    data = json.loads(result_json)

    assert data[0]['category'] == "Theft"
    assert data[1]['category'] == "Vandalism"
    assert "category" in data[0]
    
