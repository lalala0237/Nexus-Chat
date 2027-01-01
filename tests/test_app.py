from pathlib import Path


def test_sources_compile():
    """Every Python source file must at least be syntactically valid."""
    src = Path(__file__).resolve().parent.parent / "src"
    files = sorted(src.rglob("*.py"))
    assert files, "no Python source files found"
    for path in files:
        compile(path.read_text(encoding="utf-8"), str(path), "exec")
