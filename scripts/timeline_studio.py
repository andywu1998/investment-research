#!/usr/bin/env python3
"""Local studio server for viewing timelines, jumping to highlighted citations,
and interactively adjusting highlights with direct writeback to 时间轴.json.

Usage:
    python3 scripts/timeline_studio.py [--port 8765]
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from build_timeline import ROOT_DIR, COMPANIES_DIR, build_company_timeline


class StudioHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args) -> None:  # keep stdout tidy
        pass

    def _send_json(self, payload: dict, status: int = 200) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _send_file(self, path: Path) -> None:
        if not path.exists() or not path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND, "File not found")
            return
        ctype, _ = mimetypes.guess_type(str(path))
        if path.suffix == ".md":
            ctype = "text/plain; charset=utf-8"
        elif path.suffix == ".html":
            ctype = "text/html; charset=utf-8"
        elif path.suffix == ".json":
            ctype = "application/json; charset=utf-8"
        data = path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", ctype or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        parsed = urllib.parse.urlsplit(self.path)
        req_path = urllib.parse.unquote(parsed.path)

        if req_path == "/api/health":
            self._send_json({"ok": True, "mode": "timeline_studio"})
            return

        if req_path in ("/", "/index.html"):
            # Redirect to first available company timeline
            for p in sorted(COMPANIES_DIR.iterdir()):
                if (p / "时间轴.html").exists():
                    loc = urllib.parse.quote(f"/公司/{p.name}/时间轴.html", safe="/")
                    self.send_response(HTTPStatus.FOUND)
                    self.send_header("Location", loc)
                    self.end_headers()
                    return
            self.send_error(HTTPStatus.NOT_FOUND, "No timeline found")
            return

        if req_path == "/viewer.html":
            self._send_file(ROOT_DIR / ".vitepress" / "viewer.html")
            return

        if req_path.startswith("/raw-md/"):
            rel = req_path[len("/raw-md/") :].lstrip("/")
            if ".." in Path(rel).parts:
                self.send_error(HTTPStatus.FORBIDDEN, "Invalid path")
                return
            self._send_file(ROOT_DIR / rel)
            return

        rel = req_path.lstrip("/")
        if ".." in Path(rel).parts:
            self.send_error(HTTPStatus.FORBIDDEN, "Invalid path")
            return
        self._send_file(ROOT_DIR / rel)

    def do_POST(self) -> None:
        parsed = urllib.parse.urlsplit(self.path)
        if parsed.path != "/api/update-citation":
            self.send_error(HTTPStatus.NOT_FOUND, "Unknown endpoint")
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception as exc:
            self._send_json({"ok": False, "error": f"Invalid JSON: {exc}"}, 400)
            return

        company = str(body.get("company", "")).strip()
        event_id = str(body.get("event_id", "")).strip()
        cite_idx = int(body.get("citation_index", 0))
        start = str(body.get("start", "")).strip()
        end = str(body.get("end", "")).strip()
        distance = body.get("distance")

        if not company or not event_id or not start:
            self._send_json({"ok": False, "error": "Missing company, event_id, or start"}, 400)
            return

        company_dir = COMPANIES_DIR / company
        tl_path = company_dir / "时间轴.json"
        if not tl_path.exists():
            self._send_json({"ok": False, "error": f"Not found: {tl_path}"}, 404)
            return

        data = json.loads(tl_path.read_text(encoding="utf-8"))
        target_ev = next((e for e in data.get("events", []) if e.get("id") == event_id), None)
        if not target_ev:
            self._send_json({"ok": False, "error": f"Event not found: {event_id}"}, 404)
            return

        citations = target_ev.setdefault("citations", [])
        while len(citations) <= cite_idx:
            citations.append({"label": body.get("file", "引用原文"), "file": body.get("file", "")})
        citations[cite_idx]["start"] = start
        citations[cite_idx]["end"] = end
        citations[cite_idx]["distance"] = int(distance) if distance is not None else 0

        tl_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        build_company_timeline(company_dir, verify=False)
        self._send_json({"ok": True, "company": company, "event_id": event_id, "citation_index": cite_idx})


def main() -> None:
    parser = argparse.ArgumentParser(description="Local timeline & citation highlight studio server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()

    server = ThreadingHTTPServer((args.host, args.port), StudioHandler)
    print(f"Timeline Studio running at http://{args.host}:{args.port}/")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
