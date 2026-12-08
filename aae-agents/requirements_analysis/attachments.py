"""Screenshots and images attached to requirements, for people and for coding agents.

Images live in the database (a binary column) so they are backed up, migrated and deleted with everything else. What is stored is validated by decoding it, not by trusting
the file name or the declared content type: only PNG, JPEG, GIF and WebP (no SVG: it can carry scripts), limited in bytes and pixels. A requirement keeps its own images; a
`for_agent` returns a copy scaled down to a sensible size so a
coding agent does not pay for a 4K screenshot it cannot read any better."""
from __future__ import annotations

import hashlib
import io
import re
import threading
import uuid
from pathlib import Path

from pydantic import BaseModel

from .agent.models import now
from .db import connect

MAX_BYTES = 10 * 1024 * 1024
MAX_PIXELS = 40_000_000
MAX_PER_REQUIREMENT = 30
FORMATS = {"PNG": ("image/png", "png"), "JPEG": ("image/jpeg", "jpg"), "GIF": ("image/gif", "gif"), "WEBP": ("image/webp", "webp")}
AGENT_MAX_DIMENSION = 1568  # longest side of an image handed to a coding agent


class AttachmentError(Exception):
    status = 400


class AttachmentNotFound(AttachmentError):
    status = 404


class TooLarge(AttachmentError):
    status = 413


class Attachment(BaseModel):
    id: str
    project_id: str
    requirement_id: str  # internal id of the requirement the image belongs to
    filename: str
    content_type: str
    size: int
    width: int
    height: int
    sha256: str
    caption: str = ""
    created_at: str
    created_by: str = "human"


def clean_filename(name: str, ext: str) -> str:
    base = re.sub(r"[^\w.\- ()]+", "_", Path((name or "").replace("\\", "/")).name).strip(" .")[:100] or "image"
    stem = re.sub(r"\.(png|jpe?g|gif|webp)$", "", base, flags=re.I) or "image"
    return f"{stem}.{ext}"


def inspect_image(data: bytes) -> tuple[str, str, int, int]:
    """-> (content type, extension, width, height) of a decodable PNG / JPEG / GIF / WebP; raises AttachmentError otherwise."""
    from PIL import Image, UnidentifiedImageError

    if not data:
        raise AttachmentError("the file is empty")
    if len(data) > MAX_BYTES:
        raise TooLarge(f"the image is larger than {MAX_BYTES // (1024 * 1024)} MB")
    Image.MAX_IMAGE_PIXELS = MAX_PIXELS
    try:
        with Image.open(io.BytesIO(data)) as img:
            fmt, (w, h) = img.format or "", img.size
            if fmt not in FORMATS:
                raise AttachmentError(f"only PNG, JPEG, GIF and WebP images are accepted (got {fmt or 'an unknown format'})")
            if w * h > MAX_PIXELS:
                raise AttachmentError("the image has too many pixels")
            img.verify()
    except AttachmentError:
        raise
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError, ValueError) as e:
        raise AttachmentError(f"this is not a readable image ({type(e).__name__})") from e
    return FORMATS[fmt][0], FORMATS[fmt][1], w, h


def for_agent(data: bytes, content_type: str, max_dimension: int = AGENT_MAX_DIMENSION) -> tuple[bytes, str]:
    """The image scaled so its longest side is at most `max_dimension` (same format; animated GIFs are left alone). Returns (bytes, content type)."""
    from PIL import Image

    Image.MAX_IMAGE_PIXELS = MAX_PIXELS
    with Image.open(io.BytesIO(data)) as img:
        if max(img.size) <= max_dimension or getattr(img, "is_animated", False):
            return data, content_type
        img.thumbnail((max_dimension, max_dimension), Image.LANCZOS)
        out = io.BytesIO()
        if content_type == "image/jpeg":
            img.convert("RGB").save(out, "JPEG", quality=85, optimize=True)
        elif content_type == "image/webp":
            img.save(out, "WEBP", quality=85)
        elif content_type == "image/gif":
            img.convert("RGBA" if "transparency" in img.info else "RGB").save(out, "PNG", optimize=True)
            return out.getvalue(), "image/png"
        else:
            img.save(out, "PNG", optimize=True)
        return out.getvalue(), content_type


COLUMNS = "id, project_id, requirement_id, filename, content_type, size, width, height, sha256, caption, created_at, created_by"


class AttachmentStore:
    def __init__(self, path: Path | str | None = None):
        self._db = connect(path)
        self._lock = threading.RLock()
        with self._lock:
            self._db.execute("""CREATE TABLE IF NOT EXISTS attachments (
                id TEXT PRIMARY KEY, project_id TEXT NOT NULL, requirement_id TEXT NOT NULL, filename TEXT NOT NULL, content_type TEXT NOT NULL, size INTEGER NOT NULL,
                width INTEGER, height INTEGER, sha256 TEXT NOT NULL, caption TEXT DEFAULT '', created_at TEXT, created_by TEXT, data BLOB NOT NULL)""")
            self._db.execute("CREATE INDEX IF NOT EXISTS attachments_req ON attachments (project_id, requirement_id)")
            self._db.commit()

    def add(self, project_id: str, requirement_id: str, filename: str, data: bytes, caption: str = "", by: str = "human") -> tuple[Attachment, bool]:
        """Validate and store an image. -> (attachment, created). The same image attached to the same requirement twice returns the existing one."""
        ctype, ext, w, h = inspect_image(data)
        digest = hashlib.sha256(data).hexdigest()
        with self._lock:
            dup = self._db.execute(f"SELECT {COLUMNS} FROM attachments WHERE project_id=? AND requirement_id=? AND sha256=?", (project_id, requirement_id, digest)).fetchone()
            if dup:
                return Attachment(**dict(dup)), False
            n = self._db.execute("SELECT COUNT(*) FROM attachments WHERE project_id=? AND requirement_id=?", (project_id, requirement_id)).fetchone()[0]
            if n >= MAX_PER_REQUIREMENT:
                raise AttachmentError(f"a requirement can have at most {MAX_PER_REQUIREMENT} images")
            a = Attachment(id=uuid.uuid4().hex[:12], project_id=project_id, requirement_id=requirement_id, filename=clean_filename(filename, ext), content_type=ctype, size=len(data),
                           width=w, height=h, sha256=digest, caption=caption.strip()[:500], created_at=now(), created_by=by)
            self._db.execute(f"INSERT INTO attachments ({COLUMNS}, data) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", (*(getattr(a, c.strip()) for c in COLUMNS.split(",")), data))
            self._db.commit()
        return a, True

    def list(self, project_id: str, requirement_ids: list[str] | None = None) -> list[Attachment]:
        sql, args = f"SELECT {COLUMNS} FROM attachments WHERE project_id=?", [project_id]
        if requirement_ids is not None:
            if not requirement_ids:
                return []
            sql += f" AND requirement_id IN ({','.join('?' for _ in requirement_ids)})"
            args += requirement_ids
        with self._lock:
            return [Attachment(**dict(r)) for r in self._db.execute(sql + " ORDER BY created_at, id", args)]

    def get(self, project_id: str, attachment_id: str) -> Attachment:
        with self._lock:
            r = self._db.execute(f"SELECT {COLUMNS} FROM attachments WHERE project_id=? AND id=?", (project_id, attachment_id)).fetchone()
        if r is None:
            raise AttachmentNotFound(f"image '{attachment_id}' not found")
        return Attachment(**dict(r))

    def read(self, project_id: str, attachment_id: str) -> tuple[Attachment, bytes]:
        a = self.get(project_id, attachment_id)
        with self._lock:
            data = self._db.execute("SELECT data FROM attachments WHERE project_id=? AND id=?", (project_id, attachment_id)).fetchone()[0]
        return a, bytes(data)

    def set_caption(self, project_id: str, attachment_id: str, caption: str) -> Attachment:
        self.get(project_id, attachment_id)
        with self._lock:
            self._db.execute("UPDATE attachments SET caption=? WHERE project_id=? AND id=?", (caption.strip()[:500], project_id, attachment_id))
            self._db.commit()
        return self.get(project_id, attachment_id)

    def delete(self, project_id: str, attachment_id: str) -> None:
        self.get(project_id, attachment_id)
        with self._lock:
            self._db.execute("DELETE FROM attachments WHERE project_id=? AND id=?", (project_id, attachment_id))
            self._db.commit()

    def delete_project(self, project_id: str) -> int:
        with self._lock:
            n = self._db.execute("DELETE FROM attachments WHERE project_id=?", (project_id,)).rowcount
            self._db.commit()
        return n

    def count(self, project_id: str) -> int:
        with self._lock:
            return self._db.execute("SELECT COUNT(*) FROM attachments WHERE project_id=?", (project_id,)).fetchone()[0]
