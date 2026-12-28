import pytest
import json
from unittest.mock import patch, Mock
from nurs import Summarizer
from nurs.utils.exceptions import EmptyText, InvalidResponseError

@pytest.fixture
def summarizer():
    return Summarizer("test_api_key")

@patch('google.generativeai.GenerativeModel')
def test_summarize(mock_model, summarizer):
    mock_response = Mock()
    mock_response.text = '{"summarize": "This article talks about testing.", "review": "What I learned from the article is testing matters."}'
    
    mock_chat = Mock()
    mock_chat.send_message.return_value = mock_response
    
    mock_model_instance = Mock()
    mock_model_instance.start_chat.return_value = mock_chat
    mock_model.return_value = mock_model_instance
    
    result = summarizer.summarize("test text")
    assert result == mock_response.text


def test_summarize_rejects_empty_text(summarizer):
    """Invalid/missing input: empty text should be rejected before calling the model."""
    with pytest.raises(EmptyText):
        summarizer.summarize("   ")


@patch('google.generativeai.GenerativeModel')
def test_summarize_rejects_malformed_json_response(mock_model, summarizer):
    """Malformed model output: invalid JSON should raise a validation error."""
    mock_response = Mock()
    mock_response.text = "not-json"

    mock_chat = Mock()
    mock_chat.send_message.return_value = mock_response
    mock_model_instance = Mock()
    mock_model_instance.start_chat.return_value = mock_chat
    mock_model.return_value = mock_model_instance

    with pytest.raises(InvalidResponseError, match="not valid JSON"):
        summarizer.summarize("test text")


@patch('google.generativeai.GenerativeModel')
def test_summarize_rejects_missing_required_fields(mock_model, summarizer):
    """Malformed/incomplete model output: missing required fields should raise a validation error."""
    mock_response = Mock()
    mock_response.text = json.dumps({"summarize": "This article talks about testing."})  # missing 'review'

    mock_chat = Mock()
    mock_chat.send_message.return_value = mock_response
    mock_model_instance = Mock()
    mock_model_instance.start_chat.return_value = mock_chat
    mock_model.return_value = mock_model_instance

    with pytest.raises(InvalidResponseError, match="missing required field"):
        summarizer.summarize("test text")
