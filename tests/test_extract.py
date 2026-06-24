from unittest.mock import patch, MagicMock
import servers.extract_server
from servers.extract_server import fetch_incidents, get_incident_types, get_schema
import json
def test_fetch_incidents():
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = [{
        "id": "1234",
        "narrative": "Disturbance Test",
        "report_date": "2026-02-16T23:15:00.000",
        "offense_date": "2026-02-16T23:00:00.000",
        "report_hour_of_day": "23",
        "report_day_of_week": "Monday",
        "offense_hour_of_day": "23",
        "offense_day_of_week": "Monday",
        "city": "GAINESVILLE",
        "state": "FL",
        "address": "1000 street",
        "latitude": "29.64262",
        "longitude": "-82.39895"   
    }]

    with patch("servers.extract_server.requests.get") as mock_get:
        mock_get.return_value = mock_response

        result = fetch_incidents()
        mock_get.assert_called_once()
        result_data = json.loads(result)

        assert result_data[0]["id"] == "1234"

def test_get_incident_types():
    mock_data = [
        {"narrative": "Theft"},
        {"narrative": "Theft"}, 
        {"narrative": "Assault"}
    ]

    servers.extract_server._dataset = json.dumps(mock_data)
    result = get_incident_types()

    assert len(result) == 2
    assert result == ["Assault", "Theft"]

def test_get_schema_use_global_cache():
    mock_data = [{"id": "1", "type": "Theft"}]
    servers.extract_server._dataset = json.dumps(mock_data)

    with patch("servers.extract_server.fetch_incidents") as mock_fetch:
        result = get_schema()

        assert "id,type" in result
        mock_fetch.assert_not_called()