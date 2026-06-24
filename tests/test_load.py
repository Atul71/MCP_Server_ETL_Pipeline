from unittest.mock import patch, MagicMock
import pandas as pd
from servers.load_server import generate_summary, query_database, save_to_sqlite
import sqlite3
import json
import pytest

@pytest.fixture
def mock_db():
    conn = sqlite3.connect(":memory:")
    yield conn
    conn.close()

@patch("servers.load_server.sqlite3.connect")
def test_save_to_sqlite(mock_connect, mock_db):
    mock_connect.return_value = mock_db

    sample_test_data = [
        {"id": 226002460, "narrative": "Disturbance Civil", "category": "Disturbance"},
        {"id": 226002459, "narrative": "Information", "category": "Other"}
    ]
    sample_json = json.dumps(sample_test_data)
    table_name = "gainesville_crime_info"
    result = save_to_sqlite(sample_json, table_name)
    df_check = pd.read_sql_query(f"SELECT * FROM {table_name}", mock_db)
    assert len(df_check) == 2
    assert list(df_check.columns) == ["id", "narrative", "category"]

@patch("servers.load_server.sqlite3.connect")
def test_query_database(mock_connect, mock_db):
    mock_connect.return_value = mock_db
    df_setup = pd.DataFrame({
        "id": [1, 2],
        "category": ["Theft", "Violence"]
    })

    df_setup.to_sql("incidents", mock_db, index=False)
    sql_query = "SELECT * FROM incidents WHERE category = 'Theft'"
    result = query_database(sql_query)
    result_data = json.loads(result)
    assert len(result_data) == 1
    assert result_data[0]["category"] == "Theft"
    assert result_data[0]["id"] == 1

@patch("servers.load_server.sqlite3.connect")
def test_generate_summary(mock_connect, mock_db):
    mock_connect.return_value = mock_db
    pd.DataFrame({"val": [1, 2, 3]}).to_sql("test_table", mock_db, index=False)
    result = generate_summary("test_table")
    assert json.loads(result)["val"]["count"] == 3