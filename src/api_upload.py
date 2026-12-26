"""Envía un archivo seleccionado a la API de almacenamiento."""
import json
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from urllib.parse import urlsplit
from uuid import uuid4

try:
    from src.api_config import API_KEY as DEFAULT_API_KEY
except ImportError:
    from api_config import API_KEY as DEFAULT_API_KEY


def upload_file(api_url, disk_number, path):
    path = Path(path)
    if not path.is_file() or disk_number < 1:
        raise ValueError("Archivo o disco inválido")
    parts = urlsplit(api_url)
    if parts.scheme not in ("http", "https") or not parts.netloc or not parts.path.rstrip("/").endswith("/disks"):
        raise ValueError("La URL debe terminar en /api/disks")
    name = path.name.replace('"', "_").replace("\r", "_").replace("\n", "_")
    boundary = "----BinPacking" + uuid4().hex
    header = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; "
              f"filename=\"{name}\"\r\nContent-Type: application/octet-stream\r\n\r\n").encode("utf-8")
    footer = f"\r\n--{boundary}--\r\n".encode("ascii")
    size = path.stat().st_size

    def body():
        yield header
        with path.open("rb") as handle:
            while True:
                block = handle.read(1024 * 1024)
                if not block:
                    break
                yield block
        yield footer

    url = api_url.rstrip("/") + f"/disco{disk_number}/files"
    request = Request(url, data=body(), method="POST", headers={
        "Content-Type": f"multipart/form-data; boundary={boundary}",
        "Content-Length": str(len(header) + size + len(footer)),
        "X-API-Key": DEFAULT_API_KEY,
    })
    try:
        with urlopen(request, timeout=120) as response:
            response.read()
    except HTTPError as exc:
        try:
            detail = json.loads(exc.read().decode("utf-8")).get("error", str(exc))
        except Exception:
            detail = str(exc)
        raise OSError(f"HTTP {exc.code}: {detail}") from exc
