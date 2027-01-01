"""Starts Chrome without a window, on the graphics card when there is one. Used by shoot.py and film.py."""
import os
import re
import sys
from pathlib import Path


def ways(cpu=False):
    if not cpu:
        if sys.platform == "darwin":
            yield ["--use-angle=metal"], {}
        elif sys.platform == "win32":
            yield ["--use-angle=d3d11"], {}
        else:
            nvidia = "/usr/share/glvnd/egl_vendor.d/10_nvidia.json"
            if Path(nvidia).exists():
                yield ["--use-angle=gl-egl"], {"__EGL_VENDOR_LIBRARY_FILENAMES": nvidia, "__NV_PRIME_RENDER_OFFLOAD": "1", "__GLX_VENDOR_LIBRARY_NAME": "nvidia"}
            yield ["--use-angle=gl-egl"], {}
    yield ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"], {}


CARD = """() => { const g = document.createElement('canvas').getContext('webgl2'); if (!g) return ''; const e = g.getExtension('WEBGL_debug_renderer_info');
  return g.getParameter(e ? e.UNMASKED_RENDERER_WEBGL : g.RENDERER) }"""


async def chrome(p, cpu=False):
    """-> browser, name of the graphics card, True when it draws on the processor (slow)"""
    problem = ""
    for flags, env in ways(cpu):
        args = ["--allow-file-access-from-files", "--force-color-profile=srgb", "--hide-scrollbars", "--ignore-gpu-blocklist", "--enable-gpu", *flags]
        for kw in ({"channel": "chrome"}, {}):
            try:
                b = await p.chromium.launch(args=args, env={**os.environ, **env}, **kw)
            except Exception as e:
                problem = str(e).splitlines()[0]
                continue
            page = await b.new_page()
            card = await page.evaluate(CARD)
            await page.close()
            slow = bool(re.search("swiftshader|llvmpipe|software", card, re.I))
            if card and (not slow or "--use-angle=swiftshader" in flags):
                return b, card, slow
            await b.close()
            break
    sys.exit(f"No browser could draw this ({problem}). Install Google Chrome, or run: python3 -m playwright install chromium")
