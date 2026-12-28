import pytest
import requests
from unittest.mock import patch, Mock
from nurs import NURS
from nurs.utils.exceptions import APIResponseError, InvalidResponseError

@pytest.fixture
def nurs():
    return NURS("test_gemini_key", "test_bearer")

def test_nurs_initialization(nurs):
    assert nurs.gemini_api_key == "test_gemini_key"
    assert nurs.bearer == "test_bearer"
    assert nurs.API_ENDPOINT == "https://ains-api.moe.gov.my/api"
    
@patch('requests.request')
@patch('requests.options')
def test_request_api(mock_options, mock_request, nurs):
    mock_options.return_value.ok = True
    mock_options.return_value.status_code = 200
    mock_request.return_value.ok = True
    mock_request.return_value.status_code = 200
    mock_request.return_value.json.return_value = {"data": "test"}
    
    result = nurs._request_api("/test")
    
    mock_options.assert_called_once()
    mock_request.assert_called_once()
    assert result == {"data": "test"}


@patch('requests.request')
@patch('requests.options')
def test_request_api_raises_on_http_error_status(mock_options, mock_request, nurs):
    """API failure: non-2xx HTTP status should raise a controlled API error."""
    mock_options.return_value.ok = True
    mock_options.return_value.status_code = 200
    mock_request.return_value.ok = False
    mock_request.return_value.status_code = 500
    mock_request.return_value.json.return_value = {"error": "server error"}

    with pytest.raises(APIResponseError, match="status code 500"):
        nurs._request_api("/test")

    mock_options.assert_called_once()
    mock_request.assert_called_once()


@patch('requests.request')
@patch('requests.options')
def test_request_api_raises_on_malformed_json(mock_options, mock_request, nurs):
    """API failure/malformed response: invalid JSON body should raise InvalidResponseError."""
    mock_options.return_value.ok = True
    mock_options.return_value.status_code = 200
    mock_request.return_value.ok = True
    mock_request.return_value.status_code = 200
    mock_request.return_value.json.side_effect = ValueError("bad json")

    with pytest.raises(InvalidResponseError, match="not valid JSON"):
        nurs._request_api("/test")


@patch('nurs.NURS._request_api')
def test_get_id(mock_request_api, nurs):
    mock_request_api.return_value = {"id": 12345}
    
    id = nurs._get_id()
    
    mock_request_api.assert_called_once_with("/users/me?populate=*", "GET")
    assert id == 12345


@patch('nurs.NURS._request_api')
def test_get_id_rejects_missing_id(mock_request_api, nurs):
    """Missing/invalid credentials or bad session: missing user id should fail validation."""
    mock_request_api.return_value = {"name": "no-id"}

    with pytest.raises(InvalidResponseError, match="missing required field 'id'"):
        nurs._get_id()


@patch('nurs.NURS._request_api')
def test_get_id_rejects_invalid_id_type(mock_request_api, nurs):
    """Malformed API response: non-positive/non-integer id should fail validation."""
    mock_request_api.return_value = {"id": "abc"}

    with pytest.raises(InvalidResponseError, match="positive integer"):
        nurs._get_id()

@patch('nurs.NURS._request_api')
@patch('nurs.NURS._get_id')
@patch('nurs.Encryption.get_provider')
def test_upload(mock_get_provider, mock_get_id, mock_request_api, nurs):
    mock_get_id.return_value = 12345
    mock_get_provider.return_value = "encrypted_data"
    mock_request_api.return_value = {"success": True}
    
    mock_nilam = Mock()
    mock_nilam.get_provider_parameter.return_value = "test_param"
    
    result = nurs.upload(mock_nilam)
    
    assert mock_nilam.user == 12345
    assert mock_nilam.provider == "encrypted_data"
    mock_request_api.assert_called_once()
    assert result == {"success": True}


@patch('nurs.NURS._request_api')
@patch('nurs.NURS._get_id')
@patch('nurs.Encryption.get_provider')
def test_upload_raises_on_api_error_response(mock_get_provider, mock_get_id, mock_request_api, nurs):
    """API failure/error response: upload should surface a controlled error (no silent success)."""
    mock_get_id.return_value = 12345
    mock_get_provider.return_value = "encrypted_data"
    mock_request_api.return_value = {"error": "bad request"}

    mock_nilam = Mock()
    mock_nilam.get_provider_parameter.return_value = "test_param"

    with pytest.raises(APIResponseError, match="reported an error"):
        nurs.upload(mock_nilam)

    # Ensure we still attempted the upload call with validated provider attached.
    assert mock_nilam.user == 12345
    assert mock_nilam.provider == "encrypted_data"
    mock_request_api.assert_called_once()
