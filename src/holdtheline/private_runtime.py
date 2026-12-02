"""Load the approved dashboard snapshot from its separate private repository."""

import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import HTTPRedirectHandler, Request, build_opener


SNAPSHOT = {
    "atoms.parquet": (8037820, "a8f09ee7da61c801684704608b231724ba293ece3222b2bbc4b90de46c045fd7"),
    "reserve_context.parquet": (2761636, "47f69a8ea159f3132774862ab72ef3876a9ccf0d3f289dd48c658436096f0a59"),
    "reserve_validation.json": (892, "3d2a634841f463345fed8e4935f66d3527164671c916c4e583649912270d72b0"),
}
RUNTIME_FILES = tuple(SNAPSHOT)


class RejectRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def fetch_runtime(destination, settings):
    if destination.name != "2025-2026":
        raise ValueError("No hosted runtime for this season")
    token = settings["token"]
    opener = build_opener(RejectRedirects())
    base = "https://api.github.com/repos/ryanyu808/hold-the-line-runtime/contents/2025-2026"
    destination.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination) as temporary:
        stage = Path(temporary)
        for name, (size, checksum) in SNAPSHOT.items():
            request = Request(f"{base}/{name}?ref=main", headers={
                "Accept": "application/vnd.github.raw+json",
                "Authorization": f"Bearer {token}",
                "User-Agent": "Hold-the-Line-Streamlit",
            })
            with opener.open(request, timeout=20) as response:
                data = response.read(size + 1)
            if len(data) != size or hashlib.sha256(data).hexdigest() != checksum:
                raise ValueError("Private runtime checksum mismatch")
            (stage / name).write_bytes(data)
        for name in RUNTIME_FILES:
            (stage / name).replace(destination / name)
