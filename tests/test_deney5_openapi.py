"""Deney 5: OpenAPI 3.1 -> 3.0 çevirisi (deneyler/deney5_openapi.py)."""

import importlib.util
from pathlib import Path

_yol = Path(__file__).resolve().parents[1] / "deneyler" / "deney5_openapi.py"
_spec = importlib.util.spec_from_file_location("deney5_openapi", _yol)
d5 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(d5)


def test_exclusive_minimum_sayidan_bool_olur():
    assert d5.sema_30({"type": "integer", "exclusiveMinimum": 0}) == {
        "type": "integer",
        "minimum": 0,
        "exclusiveMinimum": True,
    }


def test_null_secenegi_nullable_olur():
    assert d5.sema_30({"anyOf": [{"type": "string", "maxLength": 30}, {"type": "null"}], "title": "Ad"}) == {
        "type": "string",
        "maxLength": 30,
        "title": "Ad",
        "nullable": True,
    }


def test_ref_null_secenegi_allof_ile():
    assert d5.sema_30({"anyOf": [{"$ref": "#/components/schemas/X"}, {"type": "null"}]}) == {
        "allOf": [{"$ref": "#/components/schemas/X"}],
        "nullable": True,
    }


def test_nullsiz_anyof_ve_const():
    s = {"anyOf": [{"type": "string"}, {"type": "integer"}], "const": "a"}
    assert d5.sema_30(s) == {"anyOf": [{"type": "string"}, {"type": "integer"}], "enum": ["a"]}


def test_ic_ice_ve_servers():
    belge = {
        "openapi": "3.1.0",
        "paths": {
            "/x": {
                "get": {
                    "parameters": [
                        {"name": "id", "in": "path", "schema": {"type": "integer", "exclusiveMinimum": 0}}
                    ]
                }
            }
        },
    }
    yeni = d5.hadrian_icin(belge, "http://localhost:8000")
    assert yeni["openapi"] == "3.0.3"
    assert yeni["servers"] == [{"url": "http://localhost:8000"}]
    assert yeni["paths"]["/x"]["get"]["parameters"][0]["schema"]["exclusiveMinimum"] is True
    assert belge["openapi"] == "3.1.0"  # girdi değişmez
