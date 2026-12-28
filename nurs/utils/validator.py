from typing import Any, Union
from .exceptions import APIResponseError, EmptyText, InvalidResponseError, TextTooLong

def validate_text(text: Union[str, None]) -> bool:
    """
    Validates text input for the summarizer
    
    Args:
        text: Input text to validate
        
    Returns:
        bool: True if text is valid
        
    Raises:
        EmptyText: If text is empty or None
        TextTooLong: If text exceeds maximum length
        TypeError: If text is not a string
    """
    MAX_LENGTH = 100000
    
    if not isinstance(text, str):
        raise TypeError("Text must be a string!")
    
    if not text or len(text.strip()) == 0:
        raise EmptyText("Text cannot be empty!")
    
    if len(text) > MAX_LENGTH:
        raise TextTooLong(f"Text length exceeds maximum limit of {MAX_LENGTH} characters")
        
    return True


def validate_http_response(response: Any, *, context: str = "HTTP request") -> None:
    """Validate an HTTP response.

    Rules:
    - Response status code must be in the 2xx range.

    On failure:
    - Raises APIResponseError with context and status code (response body is not exposed).
    """
    status_code = getattr(response, "status_code", None)
    ok = getattr(response, "ok", False)
    if status_code is None or not ok:
        raise APIResponseError(f"{context} failed with status code {status_code!r}.")


def validate_summarizer_response(data: Any) -> dict[str, str]:
    """Validate the summarizer's structured output.

    Rules:
    - Must be a JSON object (dict).
    - Must contain required keys: 'summarize' and 'review'.
    - 'summarize' and 'review' must be non-empty strings.
    - 'summarize' must start with "This article talks about".
    - 'review' must start with "What I learned from the article is".
    - No unexpected top-level keys are allowed.

    On failure:
    - Raises InvalidResponseError describing the violated constraint.
    """
    if not isinstance(data, dict):
        raise InvalidResponseError("Summarizer response must be a JSON object.")

    required_keys = {"summarize", "review"}
    actual_keys = set(data.keys())
    missing = required_keys - actual_keys
    if missing:
        raise InvalidResponseError(
            f"Summarizer response is missing required field(s): {', '.join(sorted(missing))}."
        )

    unexpected = actual_keys - required_keys
    if unexpected:
        raise InvalidResponseError(
            f"Summarizer response contains unexpected field(s): {', '.join(sorted(unexpected))}."
        )

    for key in ("summarize", "review"):
        value = data[key]
        if not isinstance(value, str) or not value.strip():
            raise InvalidResponseError(f"Summarizer field '{key}' must be a non-empty string.")

    if not data["summarize"].strip().startswith("This article talks about"):
        raise InvalidResponseError(
            "Summarizer field 'summarize' must start with \"This article talks about\"."
        )

    if not data["review"].strip().startswith("What I learned from the article is"):
        raise InvalidResponseError(
            "Summarizer field 'review' must start with \"What I learned from the article is\"."
        )

    return data


def validate_user_response(data: Any) -> dict[str, Any]:
    """Validate the AINS user profile response.

    Rules:
    - Must be a JSON object (dict).
    - Must contain an 'id' field with a positive integer value.

    On failure:
    - Raises InvalidResponseError describing the violated constraint.
    """
    if not isinstance(data, dict):
        raise InvalidResponseError("User API response must be a JSON object.")

    if "id" not in data:
        raise InvalidResponseError("User API response is missing required field 'id'.")

    user_id = data["id"]
    if isinstance(user_id, bool) or not isinstance(user_id, int) or user_id <= 0:
        raise InvalidResponseError("User API response field 'id' must be a positive integer.")

    return data


def validate_upload_response(data: Any) -> dict[str, Any]:
    """Validate the AINS upload API response.

    Rules:
    - Must be a JSON object (dict).
    - Must not contain an 'error' field indicating failure.

    On failure:
    - Raises InvalidResponseError / APIResponseError describing the violated constraint.
    """
    if not isinstance(data, dict):
        raise InvalidResponseError("Upload API response must be a JSON object.")

    if "error" in data and data["error"]:
        # Avoid echoing potentially sensitive response details.
        raise APIResponseError("Upload API response reported an error.")

    return data