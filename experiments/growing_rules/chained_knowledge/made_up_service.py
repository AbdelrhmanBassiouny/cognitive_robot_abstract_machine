"""
Stands in for the service behind the command line program, on this computer and for
free.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

from typing_extensions import Any

from single_request import ReplyEnd


@dataclass(kw_only=True)
class MadeUpService:
    """
    Answers every request with the same words and the same reason to stop.
    """

    end: ReplyEnd
    """
    Why each reply stops.
    """

    words: str = "made up"
    """
    What each reply says.
    """

    requests: list[dict[str, Any]] = field(default_factory=list)
    """
    What was asked, without who asked.
    """

    def list_events(self, *, asked: dict[str, Any]) -> list[dict[str, Any]]:
        """
        :param asked: A request.
        :return: The parts of the reply, which is as long as it may be.
        """
        usage = {"input_tokens": 1000, "output_tokens": asked["max_tokens"]}
        message = {
            "id": "made_up",
            "type": "message",
            "role": "assistant",
            "model": asked["model"],
            "content": [],
            "usage": usage,
        }
        return [
            {"type": "message_start", "message": message},
            {
                "type": "content_block_start",
                "index": 0,
                "content_block": {"type": "text", "text": ""},
            },
            {
                "type": "content_block_delta",
                "index": 0,
                "delta": {"type": "text_delta", "text": self.words},
            },
            {"type": "content_block_stop", "index": 0},
            {
                "type": "message_delta",
                "delta": {"stop_reason": self.end},
                "usage": usage,
            },
            {"type": "message_stop"},
        ]

    @contextmanager
    def serve(self) -> Iterator[str]:
        """
        :return: The address, as long as the service runs.
        """
        service = self

        class Handler(BaseHTTPRequestHandler):
            """
            Hands every request on to the service around it.
            """

            def log_message(self, *arguments: Any) -> None:
                """
                Write nothing.
                """

            def do_POST(self) -> None:
                """
                Answer one request.
                """
                length = int(self.headers["content-length"])
                asked = json.loads(self.rfile.read(length))
                service.requests.append(asked)
                self.send_response(200)
                self.send_header("content-type", "text/event-stream")
                self.end_headers()
                for event in service.list_events(asked=asked):
                    text = f"event: {event['type']}\ndata: {json.dumps(event)}\n\n"
                    self.wfile.write(text.encode())

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        yield f"http://127.0.0.1:{server.server_port}"
        server.shutdown()
        server.server_close()
