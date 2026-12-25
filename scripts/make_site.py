"""Build the website in output/site/ from the reading test. Nothing is sent or paid.

With --serve it also opens the site on this computer for a try.
"""

import argparse
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from har_kitaab import reader
from har_kitaab.document import read_document
from har_kitaab.site import build_site

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "results" / "raw"
SITE = ROOT / "output" / "site"
PORT = 8000


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serve", action="store_true", help="show it on this computer")
    options = parser.parse_args()
    if not reader.is_complete(RAW):
        sys.exit("Run the reading test first.")
    # The clean pictures, because Sarvam read all their test equations right.
    readings = {
        name.removesuffix("_clean"): read_document(blocks)
        for name, blocks in reader.page_blocks(RAW).items()
        if name.endswith("_clean")
    }
    build_site(readings, ROOT / "output" / "audio", SITE)
    print(f"Wrote {SITE.relative_to(ROOT)}")
    if options.serve:
        print(f"Open http://localhost:{PORT} and press Ctrl+C here to stop.")
        handler = partial(SimpleHTTPRequestHandler, directory=SITE)
        ThreadingHTTPServer(("127.0.0.1", PORT), handler).serve_forever()


if __name__ == "__main__":
    main()
