import pytest
import importlib.util
from pathlib import Path
from unittest.mock import Mock

from nurs.utils.exceptions import APIResponseError, InvalidResponseError


def _load_app():
    app_path = Path(__file__).resolve().parents[1] / "__main__.py"
    spec = importlib.util.spec_from_file_location("nurs_app_main", app_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


app = _load_app()


def _make_mock_response(status_code=200, ok=True, text=""):
    resp = Mock()
    resp.status_code = status_code
    resp.ok = ok
    resp.text = text
    return resp


def _base_html(*, title="Test Title", author="Test Author", include_json_ld=True, date_published="2024-01-01"):
    json_ld = ""
    if include_json_ld:
        json_ld = f"""
        <script type="application/ld+json">
        {{"datePublished": "{date_published}"}}
        </script>
        """
    return f"""
    <html>
      <head>
        <meta property="og:site_name" content="Medium" />
        <meta property="og:title" content="{title}" />
        <meta name="author" content="{author}" />
        {json_ld}
      </head>
      <body></body>
    </html>
    """


def test_upload_cli_rejects_non_2xx_article_fetch(monkeypatch):
    """API failure: non-2xx article fetch should fail fast with APIResponseError."""
    monkeypatch.setattr(app, "show_menu", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(app.Prompt, "ask", lambda *_args, **_kwargs: "https://medium.com/test")
    monkeypatch.setattr(app.requests, "get", lambda *a, **k: _make_mock_response(status_code=404, ok=False, text="not found"))

    with pytest.raises(APIResponseError, match="Article fetch failed"):
        app.upload_cli({"GEMINI_API_KEY": "g", "jb_app_token": "j"})


def test_upload_cli_rejects_missing_title_metadata(monkeypatch):
    """Malformed/incomplete metadata: missing title should raise InvalidResponseError."""
    monkeypatch.setattr(app, "show_menu", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(app.Prompt, "ask", lambda *_args, **_kwargs: "https://medium.com/test")
    html = """
    <html><head>
      <meta property="og:site_name" content="Medium" />
      <meta name="author" content="Test Author" />
      <script type="application/ld+json">{"datePublished": "2024-01-01"}</script>
    </head></html>
    """
    monkeypatch.setattr(app.requests, "get", lambda *a, **k: _make_mock_response(text=html))

    with pytest.raises(InvalidResponseError, match="article title"):
        app.upload_cli({"GEMINI_API_KEY": "g", "jb_app_token": "j"})


def test_upload_cli_rejects_malformed_json_ld_metadata(monkeypatch):
    """Malformed metadata: invalid ld+json should raise InvalidResponseError."""
    monkeypatch.setattr(app, "show_menu", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(app.Prompt, "ask", lambda *_args, **_kwargs: "https://medium.com/test")
    html = """
    <html><head>
      <meta property="og:site_name" content="Medium" />
      <meta property="og:title" content="Test Title" />
      <meta name="author" content="Test Author" />
      <script type="application/ld+json">{not valid json}</script>
    </head></html>
    """
    monkeypatch.setattr(app.requests, "get", lambda *a, **k: _make_mock_response(text=html))

    with pytest.raises(InvalidResponseError, match="not valid JSON"):
        app.upload_cli({"GEMINI_API_KEY": "g", "jb_app_token": "j"})


def test_upload_cli_rejects_missing_date_published(monkeypatch):
    """Incomplete metadata: missing/invalid publication date should raise InvalidResponseError."""
    monkeypatch.setattr(app, "show_menu", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(app.Prompt, "ask", lambda *_args, **_kwargs: "https://medium.com/test")
    html = _base_html(date_published="")
    # make datePublished missing entirely
    html = html.replace('"datePublished": ""', '"somethingElse": "x"')
    monkeypatch.setattr(app.requests, "get", lambda *a, **k: _make_mock_response(text=html))

    with pytest.raises(InvalidResponseError, match="publication date"):
        app.upload_cli({"GEMINI_API_KEY": "g", "jb_app_token": "j"})


def test_upload_cli_rejects_invalid_summarizer_output(monkeypatch):
    """Invalid summarizer output: missing required fields should fail validation before upload."""
    monkeypatch.setattr(app, "show_menu", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(app.Prompt, "ask", lambda *_args, **_kwargs: "https://medium.com/test")
    monkeypatch.setattr(app.requests, "get", lambda *a, **k: _make_mock_response(text=_base_html()))
    monkeypatch.setattr(app, "parse_text", lambda _url: "article body")

    class FakeSummarizer:
        def __init__(self, _api_key):
            pass
        def summarize(self, _text):
            return '{"summarize": "This article talks about x."}'  # missing review

    monkeypatch.setattr(app, "Summarizer", FakeSummarizer)

    with pytest.raises(InvalidResponseError, match="missing required field"):
        app.upload_cli({"GEMINI_API_KEY": "g", "jb_app_token": "j"})


def test_upload_cli_rejects_missing_credentials_before_network_call(monkeypatch):
    """Missing credentials: should fail fast with a clear validation error (no network call)."""
    monkeypatch.setattr(app, "show_menu", lambda *_args, **_kwargs: None)

    def _should_not_be_called(*_args, **_kwargs):
        raise AssertionError("requests.get should not be called when credentials are missing")

    monkeypatch.setattr(app.requests, "get", _should_not_be_called)

    with pytest.raises(InvalidResponseError, match="Missing required API credentials"):
        app.upload_cli({"GEMINI_API_KEY": "", "jb_app_token": "j"})


def test_upload_cli_rejects_invalid_bearer_token(monkeypatch):
    """Invalid/missing credentials effect: empty bearer token should fail before upload."""
    monkeypatch.setattr(app, "show_menu", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(app.Prompt, "ask", lambda *_args, **_kwargs: "https://medium.com/test")
    monkeypatch.setattr(app.requests, "get", lambda *a, **k: _make_mock_response(text=_base_html()))
    monkeypatch.setattr(app, "parse_text", lambda _url: "article body")

    class FakeSummarizer:
        def __init__(self, _api_key):
            pass
        def summarize(self, _text):
            return '{"summarize": "This article talks about x.", "review": "What I learned from the article is y."}'

    class FakeEncryption:
        def get_bearer_authorization(self, _token):
            return ""  # invalid token

    monkeypatch.setattr(app, "Summarizer", FakeSummarizer)
    monkeypatch.setattr(app, "Encryption", FakeEncryption)

    with pytest.raises(InvalidResponseError, match="bearer token"):
        app.upload_cli({"GEMINI_API_KEY": "g", "jb_app_token": "j"})
