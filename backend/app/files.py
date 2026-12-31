"""Turn an uploaded file into text. Raises ValueError with a message safe to show the admin."""
import csv
import io
import json
import os
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

ALLOWED = ("pdf", "doc", "docx", "xlsx", "xls", "csv", "json", "txt")
ZIP, OLE = b"PK\x03\x04", b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
MAGIC = {"pdf": b"%PDF-", "docx": ZIP, "xlsx": ZIP, "doc": OLE, "xls": OLE}


def looks_like(ext, data):
    """The content must match the extension."""
    return ext in ALLOWED and data.startswith(MAGIC.get(ext, b""))


def find_office():
    custom = os.getenv("SOFFICE_PATH")
    windows = [r"C:\Program Files\LibreOffice\program\soffice.exe", r"C:\Program Files (x86)\LibreOffice\program\soffice.exe"]
    return custom or shutil.which("soffice") or next((p for p in windows if Path(p).exists()), None)


def old_word(data: bytes) -> str:
    """Old .doc files are converted by LibreOffice (free), headless, in a throw-away profile."""
    office = find_office()
    if not office:
        raise ValueError("Reading .doc needs LibreOffice (free). Install it, or save the file as .docx")
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "upload.doc"
        source.write_bytes(data)
        try:
            subprocess.run([office, f"-env:UserInstallation={(Path(tmp) / 'profile').as_uri()}", "--headless", "--norestore",
                            "--convert-to", "txt:Text (encoded):UTF8", "--outdir", tmp, str(source)],
                           check=True, capture_output=True, timeout=60)
            return source.with_suffix(".txt").read_text(encoding="utf-8-sig")
        except (subprocess.SubprocessError, OSError):
            raise ValueError("The .doc file could not be converted")


def extract(ext: str, data: bytes) -> str:
    if ext == "doc":
        return old_word(data)
    if ext in ("docx", "xlsx"):
        with zipfile.ZipFile(io.BytesIO(data)) as z:  # refuse zip bombs before parsing
            if sum(i.file_size for i in z.infolist()) > 50 * 1024 * 1024:
                raise ValueError("File expands to more than 50 MB")
    if ext == "docx":
        import docx
        d = docx.Document(io.BytesIO(data))
        rows = [" | ".join(c.text for c in r.cells) for t in d.tables for r in t.rows]
        return "\n".join([p.text for p in d.paragraphs] + rows)
    if ext == "xlsx":
        import openpyxl
        wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        return "\n".join(" | ".join(str(v) for v in row if v is not None) for ws in wb for row in ws.iter_rows(values_only=True))
    if ext == "xls":
        import xlrd
        wb = xlrd.open_workbook(file_contents=data)
        return "\n".join(" | ".join(str(v) for v in sh.row_values(i) if v != "") for sh in wb.sheets() for i in range(sh.nrows))
    text = data.decode("utf-8-sig")
    if "\x00" in text:
        raise ValueError("Not a text file")
    if ext == "csv":
        return "\n".join(" | ".join(row) for row in csv.reader(io.StringIO(text)))
    if ext == "json":
        return json.dumps(json.loads(text), ensure_ascii=False, indent=1)
    return text
