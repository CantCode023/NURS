# summarizer/main.py
class EmptyText(Exception):
    pass
    
class TextTooLong(Exception):
    pass
    
# text_processing.py
class HasProfanity(Exception):
    pass

# response validation
class InvalidResponseError(Exception):
    """Raised when a response is missing required data or fails validation.""" 
    pass

class APIResponseError(Exception):
    """Raised when an HTTP/API response is unsuccessful or malformed."""
    pass