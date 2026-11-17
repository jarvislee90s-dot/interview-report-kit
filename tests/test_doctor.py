# -*- coding: utf-8 -*-
"""doctor.check_template：summary 组件响应式闸门（.x-steps 必须配 max-width:640px 窄屏断点）。"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import doctor as D  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
REAL_SUMMARIES = sorted((ROOT / "reference" / "templates").glob("*/summary.html"))


def _write(tmp_path, stem, body):
    f = tmp_path / f"{stem}.html"
    f.write_text(body, encoding="utf-8")
    return f


def test_summary_with_steps_and_breakpoint_passes(tmp_path):
    f = _write(tmp_path, "summary",
               "{{TITLE}}\n<style>.x-steps{display:grid}@media (max-width:640px){.x-steps{grid-template-columns:1fr}}</style>")
    assert D.check_template(f) == 0


def test_summary_with_steps_without_breakpoint_fails_with_hint(tmp_path, capsys):
    f = _write(tmp_path, "summary", "{{TITLE}}\n<style>.x-steps{display:grid}</style>")
    assert D.check_template(f) == 1
    assert "窄屏断点" in capsys.readouterr().out


def test_summary_without_steps_ignores_breakpoint_rule(tmp_path):
    f = _write(tmp_path, "summary", "<h1>{{TITLE}}</h1><p>{{KICKER}}</p>")
    assert D.check_template(f) == 0


def test_minutes_with_steps_without_chapter_fails_but_not_on_breakpoint(tmp_path, capsys):
    f = _write(tmp_path, "minutes", "{{TITLE}}\n<style>.x-steps{display:grid}</style>")
    assert D.check_template(f) == 1
    out = capsys.readouterr().out
    assert "#CHAPTER" in out
    assert "窄屏断点" not in out


@pytest.mark.skipif(not REAL_SUMMARIES, reason="reference/templates 下无 summary.html")
@pytest.mark.parametrize("tpl", REAL_SUMMARIES, ids=lambda p: p.parent.name)
def test_real_summary_templates_pass(tpl):
    assert D.check_template(tpl) == 0
