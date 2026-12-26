import asyncio
import base64
import io
import json

import pytest
from pypdf import PdfWriter

from app.inference import ConfigurationError
from app.toolbox import Arguments, transform
from app.tools import authorize, invoke


def test_tools() -> None:
    def tool(name: str, text: str) -> str:
        return transform(Arguments(name=name, text=text))

    assert tool("calculator", "2*(3+4)") == "14.0"
    assert json.loads(tool("statistics", "[1,2,3]"))["mean"] == 2
    assert json.loads(tool("csv", "name,value\nx,3")) == [{"name": "x", "value": "3"}]
    assert tool("json", '{"a":1}') == '{"a": 1}'
    assert tool("text", " a \n\n b ") == "a\nb"
    assert tool("report", "sales").startswith("# Report")
    assert tool("datetime", "now").endswith("+00:00")
    for expr in ["open('x')", "2**900", "(1).__class__"]:
        with pytest.raises(ValueError):
            tool("calculator", expr)
    with pytest.raises(ValueError):
        tool("statistics", "[true]")
    with pytest.raises(ValueError):
        tool("report", "x" * 4000)
    with pytest.raises(ConfigurationError):
        authorize("a:calculator", [])
    with pytest.raises(ConfigurationError):
        authorize("a:shell", ["shell"])
    assert asyncio.run(invoke("n", "calculator", "1+3")) == "4.0"


def test_pdf_limits() -> None:
    writer = PdfWriter()
    for _ in range(6):
        writer.add_blank_page(width=10, height=10)
    raw = io.BytesIO()
    writer.write(raw)
    with pytest.raises(ValueError, match="Unsupported PDF"):
        transform(Arguments(name="pdf", text=base64.b64encode(raw.getvalue()).decode()))
