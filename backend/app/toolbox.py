"""Bounded transformations. Also the isolated child process entry point."""

import ast
import base64
import csv
import io
import json
import math
import operator
import statistics
import sys
from collections.abc import Callable
from datetime import UTC, datetime

from pydantic import BaseModel, Field, JsonValue


class Arguments(BaseModel, extra="forbid"):
    name: str
    text: str = Field(min_length=1, max_length=4000)


class Output(BaseModel, extra="forbid"):
    value: JsonValue


def calculate(text: str) -> float:
    operations: dict[type[ast.operator], Callable[[float, float], float]] = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
    }

    def visit(n: ast.expr) -> float:
        if (
            isinstance(n, ast.Constant)
            and isinstance(n.value, (int, float))
            and not isinstance(n.value, bool)
        ):
            return float(n.value)
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return -visit(n.operand)
        if isinstance(n, ast.BinOp) and type(n.op) in operations:
            return operations[type(n.op)](visit(n.left), visit(n.right))
        raise ValueError("Unsupported arithmetic")

    tree = ast.parse(text.strip(), mode="eval")
    if sum(1 for _ in ast.walk(tree)) > 100:
        raise ValueError("Expression too complex")
    result = visit(tree.body)
    if not math.isfinite(result):
        raise ValueError("Nonfinite result")
    return result


def rows(text: str) -> JsonValue:
    data = csv.DictReader(io.StringIO(text), strict=True)
    fields = data.fieldnames or []
    if not fields or len(fields) != len(set(fields)) or not all(fields):
        raise ValueError("Invalid headers")
    records = list(data)
    if any(None in row or None in row.values() for row in records):
        raise ValueError("Uneven rows")
    return [dict(row) for row in records]


def stats(text: str) -> JsonValue:
    values = json.loads(text)
    if (
        not isinstance(values, list)
        or not values
        or not all(type(x) in (int, float) and math.isfinite(x) for x in values)
    ):
        raise ValueError("Expected numbers")
    return {
        "count": len(values),
        "min": min(values),
        "max": max(values),
        "mean": statistics.fmean(values),
        "median": statistics.median(values),
    }


def pdf(text: str) -> str:
    from pypdf import PdfReader

    raw = base64.b64decode(text, validate=True)
    if not raw.startswith(b"%PDF-"):
        raise ValueError("Invalid PDF")
    doc = PdfReader(io.BytesIO(raw), strict=True)
    if doc.is_encrypted or len(doc.pages) > 5:
        raise ValueError("Unsupported PDF")
    return "\n".join(page.extract_text() for page in doc.pages)


registry: dict[str, Callable[[str], JsonValue]] = {
    "calculator": calculate,
    "csv": rows,
    "json": json.loads,
    "statistics": stats,
    "text": lambda text: "\n".join(
        line.strip() for line in text.splitlines() if line.strip()
    ),
    "pdf": pdf,
    "report": lambda text: "# Report\n\n" + text.strip(),
    "datetime": lambda _: datetime.now(UTC).isoformat(),
}


def transform(args: Arguments) -> str:
    value = Output(value=registry[args.name](args.text)).value
    result = (
        value
        if isinstance(value, str)
        else json.dumps(value, ensure_ascii=False, allow_nan=False)
    )
    if not result.strip() or len(result) > 4000 or "\x00" in result:
        raise ValueError("Invalid output")
    return result


if __name__ == "__main__":
    import resource

    resource.setrlimit(resource.RLIMIT_CPU, (2, 2))
    if sys.platform.startswith("linux"):
        resource.setrlimit(resource.RLIMIT_AS, (256 * 1024**2, 256 * 1024**2))
    sys.stdout.buffer.write(
        transform(Arguments.model_validate_json(sys.stdin.buffer.read())).encode()
    )
