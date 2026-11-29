from pathlib import Path
from types import SimpleNamespace
import subprocess
import pytest
import conftest


def fixture_report(tmp_path, phase='call', evidence=None):
    config = SimpleNamespace(_failure_run='selfcheck', _failure_artifacts=[],
                             getoption=lambda key: str(tmp_path / 'output') if key == '--failure-dir' else False)
    item = SimpleNamespace(config=config, nodeid='test_module.py::test_example[case]')
    if evidence is not None:
        item._form_evidence = evidence
    report = SimpleNamespace(when=phase, longrepr='original assertion',
                             sections=[('Captured stdout', 'diagnostic output')], user_properties=[])
    return item, report


@pytest.mark.parametrize('phase', ['setup', 'call', 'teardown'])
def test_no_form_means_log_only(tmp_path, phase):
    item, report = fixture_report(tmp_path, phase)
    conftest.save_failure_artifacts(item, report)
    assert 'failure_screenshot' not in dict(report.user_properties)
    assert not list(tmp_path.rglob('*.png'))
    text = Path(item.config._failure_artifacts[0]).read_text(encoding='utf-8')
    assert 'original assertion' in text and 'diagnostic output' in text
    assert 'no desktop fallback' in text


def test_collects_only_current_test_evidence(tmp_path):
    evidence = tmp_path / 'current'
    evidence.mkdir()
    # Opaque fixture bytes verify transport only; not a screenshot of an application.
    (evidence / 'abc_form.png').write_bytes(b'fixture-image-bytes')
    (evidence / 'old_expected_error.png').write_bytes(b'caught-negative-test')
    (evidence / 'terminal-error.id').write_text('abc')
    (evidence / 'state.txt').write_text('FORM: frmBanSi; error before Dispose', encoding='utf-8')
    unrelated = tmp_path / 'other'
    unrelated.mkdir()
    (unrelated / 'desktop.png').write_bytes(b'not-current-test')
    item, report = fixture_report(tmp_path, evidence=evidence)
    conftest.save_failure_artifacts(item, report)
    image = Path(dict(report.user_properties)['failure_screenshot'])
    assert image.read_bytes() == b'fixture-image-bytes'
    text = Path(item.config._failure_artifacts[0]).read_text(encoding='utf-8')
    assert 'frmBanSi' in text and 'before Dispose' in text
    assert len(list(image.parent.glob('*.png'))) == 1


def test_instrumentation_captures_before_finally(tmp_path, windows_tools):
    root = tmp_path / 'disposable'
    tests = root / 'Tests'
    tests.mkdir(parents=True)
    script = tests / 'Probe.ps1'
    script.write_text(r'''
param([string]$ProjectRoot)
$global:AlreadyDisposed=$false
function Save-TestFailureEvidence {
 param($Failure)
 $path=Join-Path $env:NONGDUOC_EVIDENCE_DIR 'order.txt'
 if(!(Test-Path $path)){[IO.File]::WriteAllText($path,[string]$global:AlreadyDisposed)}
 [IO.File]::AppendAllText((Join-Path $env:NONGDUOC_EVIDENCE_DIR 'exception-keys.txt'),[Runtime.CompilerServices.RuntimeHelpers]::GetHashCode($Failure.Exception.GetBaseException()).ToString('x')+"`n")
}
try { throw 'EXPECTED_CAPTURE_ORDER_FAILURE' } finally { $global:AlreadyDisposed=$true }
''', encoding='utf-8-sig')
    evidence = tmp_path / 'evidence'
    evidence.mkdir()
    command = [str(windows_tools[0]), '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
               '-File', str(conftest.ROOT / 'Tests/pytest/RunWithEvidence.ps1'), '-TestScript', str(script),
               '-ProjectRoot', str(root), '-EvidenceDirectory', str(evidence)]
    result = subprocess.run(command, capture_output=True, text=True, errors='replace', timeout=30)
    assert result.returncode != 0
    assert 'EXPECTED_CAPTURE_ORDER_FAILURE' in result.stderr
    assert (evidence / 'order.txt').read_text() == 'False'
    keys = (evidence / 'exception-keys.txt').read_text().splitlines()
    assert len(keys) == 1
    assert (evidence / 'terminal-error.id').read_text(encoding='utf-8-sig') == keys[0]
