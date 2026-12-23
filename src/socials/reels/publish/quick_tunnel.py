"""A temporary public URL for local files through a Cloudflare quick tunnel, because Instagram fetches a reel
from a url we give it. Only the files of one run are served, from a temp folder of symlinks; the tunnel,
the server and the folder are removed when the run ends.
"""
import contextlib
import functools
import http.server
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
from typing import Dict, Iterator, List, Optional
from urllib.parse import quote

import requests

URL_RE = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com")
START_TIMEOUT_S = 60
READY_TIMEOUT_S = 120


class TunnelError(RuntimeError):
    pass


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args) -> None:
        pass


def find_url(line: str) -> Optional[str]:
    m = URL_RE.search(line)
    return m.group(0) if m else None


def _start(port: int) -> "tuple[subprocess.Popen, str]":
    """Start `cloudflared` for a local port and wait for its trycloudflare url. Returns (process, url); raises
    TunnelError if none appears.
    """
    if not shutil.which("cloudflared"):
        raise TunnelError("cloudflared is not installed. Install it, or run again with --resumable to upload the file directly")
    proc = subprocess.Popen(["cloudflared", "tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{port}"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    found: List[str] = []

    def drain() -> None:
        for line in proc.stderr:
            if not found and find_url(line):
                found.append(find_url(line))
    threading.Thread(target=drain, daemon=True).start()
    end = time.time() + START_TIMEOUT_S
    while not found and time.time() < end and proc.poll() is None:
        time.sleep(0.2)
    if not found:
        proc.kill()
        raise TunnelError("cloudflared gave no trycloudflare URL" + (f" (exited {proc.returncode})" if proc.poll() is not None else ""))
    return proc, found[0]


def _wait_reachable(url: str) -> None:
    end = time.time() + READY_TIMEOUT_S
    while time.time() < end:
        try:
            if requests.head(url, timeout=10).status_code == 200:
                return
        except requests.RequestException:
            pass
        time.sleep(2)
    raise TunnelError(f"{url} was not reachable after {READY_TIMEOUT_S}s")


@contextlib.contextmanager
def serve(paths: List[str]) -> Iterator[Dict[str, str]]:
    """Context manager: serve the given files over a tunnel and yield {file path: public url}; everything is
    torn down on exit.
    """
    folder = tempfile.mkdtemp(prefix="quick-tunnel-")
    names = {}
    for p in paths:
        name = os.path.basename(p)
        os.symlink(os.path.abspath(p), os.path.join(folder, name))
        names[p] = name
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Quiet, directory=folder))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    proc = None
    try:
        proc, base = _start(httpd.server_port)
        urls = {p: f"{base}/{quote(n)}" for p, n in names.items()}
        if urls:
            _wait_reachable(next(iter(urls.values())))
        yield urls
    finally:
        if proc and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(10)
            except subprocess.TimeoutExpired:
                proc.kill()
        httpd.shutdown()
        shutil.rmtree(folder, ignore_errors=True)
