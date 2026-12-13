"""Long-form set: generator invariants + SimEMR page collapsing (no browser needed)."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "simemr"))


def test_generator_and_validator(tmp_path):
    out = tmp_path / "lf"
    subprocess.run([sys.executable, str(ROOT / "longform/generate_longform.py"), "--n", "3", "--seed", "11",
                    "--out", str(out)], check=True, cwd=ROOT)
    r = subprocess.run([sys.executable, str(ROOT / "longform/validate.py"), str(out)], cwd=ROOT,
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout


def test_simemr_collapses_after_page_1(tmp_path):
    from common import PAGE_BREAK, Ctx  # noqa: F401
    import common
    doc = dict(doc_id="X-D1", text="p1 line\n— עמוד 1 מתוך 2 —\n\fp2 line\n— עמוד 2 מתוך 2 —")

    class Fake:
        seed = 1
        is_image = lambda self, d: False   # noqa: E731
        is_noisy = lambda self, d: False   # noqa: E731
        doc_text = common.Ctx.doc_text
    f = Fake()
    f.level = 2
    kind, head, tail = common.Ctx.split_doc(f, doc)
    assert "p2 line" not in head and "p2 line" in tail and PAGE_BREAK in tail
    f.level = 1
    kind, head, tail = common.Ctx.split_doc(f, doc)
    assert tail is None and head.count(PAGE_BREAK.strip()) == 1
