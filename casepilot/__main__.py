"""CLI and local-only web interface."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path

from .agent import EvidenceAgent, ROOT


def handler(agent):
    class Handler(BaseHTTPRequestHandler):
        def reply(self, status, data, media):
            self.send_response(status)
            self.send_header("Content-Type", media)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self'; script-src 'self'; connect-src 'self'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(data)

        def json_reply(self, status, data):
            self.reply(status, json.dumps(data).encode(), "application/json; charset=utf-8")

        def do_GET(self):
            mapping = {"/": ("index.html", "text/html; charset=utf-8"),
                       "/style.css": ("style.css", "text/css; charset=utf-8"),
                       "/app.js": ("app.js", "application/javascript; charset=utf-8")}
            if self.path not in mapping:
                return self.json_reply(404, {"error": "Not found"})
            filename, mime = mapping[self.path]
            self.reply(200, (ROOT / "web" / filename).read_bytes(), mime)

        def do_POST(self):
            if self.path != "/api/ask":
                return self.json_reply(404, {"error": "Not found"})
            if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
                return self.json_reply(415, {"error": "Use application/json"})
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 1 <= size <= 4096:
                    return self.json_reply(413, {"error": "Request too large or empty"})
                body = json.loads(self.rfile.read(size))
                if not isinstance(body, dict) or set(body) != {"question"}:
                    raise ValueError("Provide only the question field")
                result = agent.run(body["question"])
            except (ValueError, UnicodeError) as error:
                return self.json_reply(400, {"error": str(error)})
            except Exception:
                return self.json_reply(500, {"error": "Local agent unavailable; check the native build."})
            return self.json_reply(200, result)

    return Handler


def serve(agent, port):
    with ThreadingHTTPServer(("127.0.0.1", port), handler(agent)) as server:
        print(f"CasePilot dashboard: http://127.0.0.1:{server.server_port}", flush=True)
        server.serve_forever()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--question")
    group.add_argument("--serve", action="store_true")
    parser.add_argument("--port", type=int, default=8774)
    args = parser.parse_args()
    agent = EvidenceAgent()
    if args.serve:
        serve(agent, args.port)
    else:
        print(json.dumps(agent.run(args.question), indent=2))


if __name__ == "__main__":
    main()
