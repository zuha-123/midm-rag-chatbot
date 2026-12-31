"""TEST DOUBLE that speaks Ollama's HTTP protocol. It is not a model: it proves the client, streaming,
mode settings and grounding guard work over real HTTP. Real model quality is checked by check_models.py."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

requests = []
reply = {"text": "The alumni club offers mentoring circles for learners."}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        requests.append((self.path, body))
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        if self.path == "/api/embed":
            vectors = [[float("alumni" in t.lower()), float("library" in t.lower()), 0.1] for t in body["input"]]
            self.wfile.write(json.dumps({"embeddings": vectors}).encode())
            return
        for word in reply["text"].split(" "):
            self.wfile.write((json.dumps({"message": {"content": word + " "}}) + "\n").encode())
            self.wfile.flush()


def start():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_port}"
