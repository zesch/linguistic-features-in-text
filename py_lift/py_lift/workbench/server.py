"""A small web server for the page. It only accepts requests from the same computer."""
import json
import logging
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from typing import Iterator

from py_lift.catalog import TOPICS
from py_lift.model_setup import DEFAULT_SPACY_MODELS
from py_lift.utils.core import detect_language
from py_lift.workbench.analysis import analyse

logger = logging.getLogger(__name__)

MAX_CHARACTERS = 50_000

# One text at a time, because some packages, such as textstat, have settings for the whole program
_lock = threading.Lock()


def answer(text: str, language: str) -> Iterator[dict]:
    """Return the results for a text, or what is wrong. Without a language, it is detected."""
    if not text.strip():
        yield {"kind": "error", "message": "Please enter a text."}
        return
    if len(text) > MAX_CHARACTERS:
        yield {"kind": "error", "message": f"The text is too long. The limit is {MAX_CHARACTERS:,} characters."}
        return
    if not language:
        language = detect_language(text)
        if language is None:
            yield {"kind": "error", "message": "The language could not be detected. Please choose it."}
            return
        if language not in DEFAULT_SPACY_MODELS:
            # Often only a short text or one with many errors, so it is better to go on than to stop
            guess, language = language, detect_language(text, DEFAULT_SPACY_MODELS)
            yield {"kind": "note", "detected": guess}
    if language not in DEFAULT_SPACY_MODELS:
        yield {"kind": "error", "message": f"There is no preprocessing for the language '{language}'."}
        return
    with _lock:
        try:
            yield from analyse(text, language)
        except OSError as error:  # the model is not installed
            yield {"kind": "error", "message": str(error)}
        except Exception as error:
            logger.exception("The text could not be analysed")
            yield {"kind": "error", "message": f"The text could not be analysed: {error}"}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if not self._is_local():
            return
        if self.path == "/logo.png":
            content = files("py_lift.workbench").joinpath("logo.png").read_bytes()
            self._start("image/png", len(content))
            self.wfile.write(content)
            return
        if self.path != "/":
            self.send_error(404)
            return
        page = files("py_lift.workbench").joinpath("page.html").read_text(encoding="utf-8")
        settings = {"topics": TOPICS, "languages": list(DEFAULT_SPACY_MODELS)}
        content = page.replace("/*SETTINGS*/null", json.dumps(settings)).encode("utf-8")
        self._start("text/html; charset=utf-8", len(content))
        self.wfile.write(content)

    def do_POST(self):
        if not self._is_local():
            return
        # Other websites cannot send JSON without permission, so they cannot use the server in the background
        if self.path != "/analyse" or self.headers.get_content_type() != "application/json":
            self.send_error(404)
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            if length > 8 * MAX_CHARACTERS:
                self.send_error(413)
                return
            request = json.loads(self.rfile.read(length))
            text, language = str(request["text"]), str(request.get("language") or "")
        except (ValueError, KeyError, TypeError, AttributeError):
            self.send_error(400)
            return
        # One line of JSON for each result, sent as soon as it is there
        self._start("application/x-ndjson; charset=utf-8")
        results = answer(text, language)
        try:
            for result in results:
                self.wfile.write(json.dumps(result, ensure_ascii=False).encode("utf-8") + b"\n")
                self.wfile.flush()
        except ConnectionError:
            pass  # the text has changed in the meantime, and the page asks again
        finally:
            results.close()

    def _is_local(self) -> bool:
        # Protects against websites that let their own name point to this computer
        if (self.headers.get("Host") or "").rsplit(":", 1)[0] in ("127.0.0.1", "localhost"):
            return True
        self.send_error(403)
        return False

    def _start(self, content_type: str, length: int | None = None) -> None:
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store")
        if length is not None:
            self.send_header("Content-Length", str(length))
        self.end_headers()

    def log_message(self, *args):
        logger.debug(*args)


def create_server(port: int) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    return server
