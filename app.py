"""Web UI for CarHistory (standard library only).

Run:
    python app.py            # serves on http://127.0.0.1:8009
    python app.py --port 8080

Everything runs locally; nothing you enter is sent anywhere. The
registry, stolen register and history data are fictional DEMO
entries — this tool does not query any real vehicle registry,
police or insurance database.
"""

from __future__ import annotations

import argparse
import html
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from checker import check_vehicle

FORM_HTML = """<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><title>CarHistory — used car history checker</title>
<style>
body {{ font-family: sans-serif; max-width: 720px; margin: 2em auto; padding: 0 1em; }}
label {{ display: block; margin-top: 1em; font-weight: bold; }}
input[type=text] {{ width: 100%; padding: 0.5em; margin-top: 0.25em; }}
button {{ margin-top: 1em; padding: 0.6em 1.2em; font-size: 1em; }}
.score {{ font-size: 1.4em; font-weight: bold; }}
li {{ margin-bottom: 0.5em; }}
.demo {{ background: #fff3cd; border: 1px solid #e6c200; padding: 0.75em; }}
small {{ color: #555; }}
</style></head>
<body>
<h1>CarHistory</h1>
<p>Check a used car's number plate and VIN before you pay — so you
do not discover afterwards that it was stolen or written off.
Everything runs on this computer — nothing you enter leaves it.</p>
<p class="demo"><b>DEMO DATA WARNING:</b> the registry, stolen
register and history below are fictional entries for demonstration
only. This tool does <b>not</b> query any real vehicle registry,
police or insurance database, and a pass here is <b>not</b> proof a
car is clean. Verify the plate and VIN at the licensing office and
have a mechanic inspect the car before you pay.</p>
<form method="post" action="/">
  <label>Number plate (e.g. ABC-123DE)
    <input type="text" name="plate" value="{plate}"></label>
  <p><small>Shape checked only: 3 letters, 3 digits, 2 letters
  (ABC-123DE). A matching shape does not mean the plate is real or
  belongs to this car.</small></p>
  <label>VIN — 17 characters, from the plates stamped on the car
    <input type="text" name="vin" value="{vin}"></label>
  <p><small>The VIN must be 17 characters, never use the letters I,
  O or Q, and its 9th character is a check digit. A valid check
  digit only proves the VIN was written correctly.</small></p>
  <button type="submit">Check this car</button>
</form>
{result}
</body></html>
"""

RESULT_HTML = """<hr>
<p class="score">Risk score: {score}/100 — {verdict} risk</p>
{entry}
<ul>{findings}</ul>
<h2>What to do</h2>
<ul>{advice}</ul>
"""

ENTRY_HTML = """<p><b>DEMO registry match (fictional data):</b> {make}
{model}, {year}. Plate {plate} | VIN {vin}.{stolen}{write_off}
{accidents}</p>
"""


def _render_result(report) -> str:
    entry = ""
    if report.vehicle is not None:
        e = report.vehicle
        stolen = (
            " <b>DEMO STOLEN REGISTER: reported stolen (fictional).</b>"
            if e.stolen else ""
        )
        write_off = (
            f" DEMO HISTORY: {html.escape(e.write_off)}"
            if e.write_off else ""
        )
        accidents = "".join(
            f" DEMO HISTORY: {html.escape(a)}" for a in e.accidents
        )
        entry = ENTRY_HTML.format(
            make=html.escape(e.make),
            model=html.escape(e.model),
            year=e.year,
            plate=html.escape(e.plate),
            vin=html.escape(e.vin),
            stolen=stolen,
            write_off=write_off,
            accidents=accidents,
        )
    findings = "".join(
        f"<li><b>[{f.points} pts] {html.escape(f.check)}</b> — "
        f"{html.escape(f.detail)}</li>"
        for f in report.findings
    )
    advice = "".join(f"<li>{html.escape(a)}</li>" for a in report.advice)
    return RESULT_HTML.format(
        score=report.score,
        verdict=html.escape(report.verdict),
        entry=entry,
        findings=findings,
        advice=advice,
    )


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # keep the console quiet
        pass

    def _send(self, body: str) -> None:
        data = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _page(self, plate="", vin="", result="") -> str:
        return FORM_HTML.format(
            plate=html.escape(plate),
            vin=html.escape(vin),
            result=result,
        )

    def do_GET(self) -> None:  # noqa: N802 - http.server naming
        self._send(self._page())

    def do_POST(self) -> None:  # noqa: N802 - http.server naming
        length = int(self.headers.get("Content-Length", 0))
        fields = urllib.parse.parse_qs(
            self.rfile.read(length).decode("utf-8", "replace"))

        def get(name: str) -> str:
            return fields.get(name, [""])[0].strip()

        report = check_vehicle(plate=get("plate") or None,
                               vin=get("vin") or None)
        self._send(self._page(
            plate=get("plate"),
            vin=get("vin"),
            result=_render_result(report),
        ))


def main() -> None:
    parser = argparse.ArgumentParser(description="CarHistory web UI")
    parser.add_argument("--port", type=int, default=8009)
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"Serving on http://{args.host}:{args.port} — press Ctrl+C to stop")
    server.serve_forever()


if __name__ == "__main__":
    main()
