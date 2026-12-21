"""Render review Mermaid blocks with the pinned mermaid-cli, offline.

The renderer is found at $ONKC_MMDC (a path to `mmdc`). A browser for it is
named by $ONKC_CHROME when the default puppeteer download is absent. Rendering
never reaches the network: the blocks are local text and the CLI is local.
"""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path


class RendererMissing(RuntimeError):
    pass


def renderer() -> tuple[str, str]:
    mmdc = os.environ.get("ONKC_MMDC")
    if not mmdc or not Path(mmdc).exists():
        raise RendererMissing("set ONKC_MMDC to the pinned @mermaid-js/mermaid-cli mmdc")
    v = subprocess.run([mmdc, "--version"], capture_output=True, text=True, timeout=60)
    return mmdc, v.stdout.strip()


def render_svg(blocks: list[str], timeout: int = 120) -> list[str]:
    mmdc, _ = renderer()
    with tempfile.TemporaryDirectory(prefix="onkc-mmd-") as tmp:
        t = Path(tmp)
        args = []
        chrome = os.environ.get("ONKC_CHROME")
        if chrome:
            (t / "pp.json").write_text(json.dumps({"executablePath": chrome, "args": ["--no-sandbox", "--headless"]}))
            args = ["-p", str(t / "pp.json")]
        out = []
        for i, b in enumerate(blocks):
            src, dst = t / f"b{i}.mmd", t / f"b{i}.svg"
            src.write_text(b + "\n", encoding="utf-8")
            r = subprocess.run([mmdc, *args, "-q", "-i", str(src), "-o", str(dst)], capture_output=True,
                               text=True, timeout=timeout)
            if r.returncode != 0 or not dst.exists():
                raise RuntimeError(f"mermaid block {i} failed: {r.stderr.strip()[-400:]}")
            out.append(dst.read_text(encoding="utf-8"))
        return out
