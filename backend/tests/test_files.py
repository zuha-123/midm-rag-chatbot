import io

import openpyxl
import pytest

from app import files


def test_formats():
    assert "a | 1" in files.extract("csv", b"a,1")
    assert "fee" in files.extract("json", b'{"fee": 1}')
    wb = openpyxl.Workbook()
    wb.active.append(["SEO", 5])
    out = io.BytesIO()
    wb.save(out)
    assert "SEO | 5" in files.extract("xlsx", out.getvalue())


def test_binary_rejected():
    with pytest.raises(ValueError):
        files.extract("txt", b"a\x00b")
