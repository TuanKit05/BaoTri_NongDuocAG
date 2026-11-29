from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path
import shutil
import subprocess
import uuid
import xml.etree.ElementTree as ET
from datetime import datetime

import pytest

ROOT = Path(__file__).resolve().parents[2]


def pytest_configure(config):
    config._failure_artifacts = []
    config._failure_run = datetime.now().strftime('%Y%m%d_%H%M%S') + '_' + uuid.uuid4().hex[:8]
    if config.option.basetemp is None:
        # Unique workspace path, avoiding restricted Windows package TEMP directories.
        (ROOT / 'obj' / 'pytest').mkdir(parents=True, exist_ok=True)
        config.option.basetemp = str(ROOT / 'obj' / 'pytest' / uuid.uuid4().hex)


def pytest_addoption(parser):
    parser.addoption('--failure-dir', default=str(ROOT / 'TestResults' / 'failures'), help='Failure PNG and UTF-8 logs directory')
    parser.addoption('--no-failure-screenshots', action='store_true', help='Save failure logs only; disable form screenshots')
    parser.addoption('--run-winforms', action='store_true', help='Run full Windows application regression scripts on isolated copies')
    parser.addoption('--app-exe', default=str(ROOT / 'bin/Debug/CuahangNongduoc.exe'))
    parser.addoption('--case-timeout', type=int, default=180)


def save_failure_artifacts(item, report):
    folder = Path(item.config.getoption('--failure-dir')).resolve() / item.config._failure_run
    name = re.sub(r'[^A-Za-z0-9_.-]+', '_', item.nodeid)[-140:]
    name += '_' + hashlib.sha256(item.nodeid.encode()).hexdigest()[:10] + '_' + report.when
    folder.mkdir(parents=True, exist_ok=True)
    log = folder / (name + '.txt')
    screenshot_status = 'Disabled by --no-failure-screenshots'
    if not item.config.getoption('--no-failure-screenshots'):
        evidence = getattr(item, '_form_evidence', None)
        images = []
        if evidence and evidence.exists():
            terminal = evidence / 'terminal-error.id'
            error_key = terminal.read_text(encoding='utf-8-sig').strip() if terminal.exists() else None
            for source in sorted(evidence.iterdir()):
                if source.is_file() and source.suffix.lower() in ('.png', '.txt'):
                    # Ignore earlier exceptions deliberately caught by a negative test.
                    if source.suffix.lower() == '.png' and (not error_key or not source.name.startswith(error_key + '_')):
                        continue
                    target = folder / (name + '_' + source.name)
                    shutil.copy2(source, target)
                    if target.suffix.lower() == '.png':
                        images.append(str(target))
                    else:
                        report.sections.append(('In-process failure evidence', target.read_text(encoding='utf-8-sig', errors='replace')))
        if images:
            screenshot_status = '\n'.join(images)
            for image in images:
                report.user_properties.append(('failure_screenshot', image))
        else:
            screenshot_status = 'No related live form was captured before disposal; log only (no desktop fallback)'
    sections = '\n\n'.join(str(title) + '\n' + str(content) for title, content in report.sections)
    log.write_text(f'TEST: {item.nodeid}\nPHASE: {report.when}\nSCREENSHOT: {screenshot_status}\n\n'
                   + str(report.longrepr) + '\n\n' + sections, encoding='utf-8')
    report.user_properties.append(('failure_log', str(log)))
    report.sections.append(('Failure artifacts', f'Log: {log}\nScreenshot: {screenshot_status}'))
    item.config._failure_artifacts.append(str(log))


@pytest.hookimpl(hookwrapper=True, tryfirst=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.failed:
        try:
            save_failure_artifacts(item, report)
        except Exception as exc:
            report.sections.append(('Failure artifact error', str(exc)))


def pytest_terminal_summary(terminalreporter, exitstatus, config):
    if config._failure_artifacts:
        terminalreporter.section('Failure evidence')
        terminalreporter.write_line(str(Path(config.getoption('--failure-dir')).resolve() / config._failure_run))
        terminalreporter.write_line(f'{len(config._failure_artifacts)} failure logs saved; screen capture status is recorded in each log.')


def pytest_collection_modifyitems(config, items):
    if not config.getoption('--run-winforms'):
        for item in items:
            if 'winforms' in item.keywords:
                item.add_marker(pytest.mark.skip(reason='Full WinForms regression requires --run-winforms; not executed by the default run'))


def run(command, cwd, timeout=180, env=None):
    try:
        result = subprocess.run([str(x) for x in command], cwd=cwd, capture_output=True,
                                encoding='utf-8', errors='replace', timeout=timeout, env=env)
    except subprocess.TimeoutExpired as exc:
        pytest.fail(f'Timeout after {timeout}s: {command[0]}\n{exc.stdout}\n{exc.stderr}')
    assert result.returncode == 0, f'Exit {result.returncode}\nCOMMAND: {command}\n{result.stdout}\n{result.stderr}'
    return result.stdout


@pytest.fixture(scope='session', autouse=True)
def protect_live_database():
    path = ROOT / 'Database/cuahang.dll'
    if not path.exists():
        yield
        return
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    yield
    assert hashlib.sha256(path.read_bytes()).hexdigest() == digest, 'Production database changed during tests; stop and investigate'


@pytest.fixture(scope='session')
def windows_tools():
    if os.name != 'nt':
        pytest.skip('Requires Windows and Jet OLE DB 4.0 (32-bit)')
    windir = Path(os.environ.get('WINDIR', r'C:\Windows'))
    ps = windir / 'SysWOW64/WindowsPowerShell/v1.0/powershell.exe'
    configured = os.environ.get('NONGDUOC_CSC')
    if configured:
        compiler = Path(configured)
    else:
        compiler = None
        vswhere = Path(os.environ.get('ProgramFiles(x86)', r'C:\Program Files (x86)')) / 'Microsoft Visual Studio/Installer/vswhere.exe'
        if vswhere.exists():
            result = subprocess.run([str(vswhere), '-latest', '-products', '*', '-find',
                                     r'MSBuild\**\Bin\Roslyn\csc.exe'],
                                    capture_output=True, text=True, errors='replace', timeout=20)
            candidates = [Path(line.strip()) for line in result.stdout.splitlines() if line.strip()]
            compiler = next((path for path in candidates if path.is_file()), None)
        if compiler is None:
            compiler = Path(r'C:\Program Files\Microsoft Visual Studio\18\Community\MSBuild\Current\Bin\Roslyn\csc.exe')
    assert ps.exists(), '32-bit Windows PowerShell is missing'
    assert compiler.is_file(), 'Roslyn C# compiler missing; set NONGDUOC_CSC to csc.exe from Visual Studio (the old Framework compiler is insufficient)'
    return ps, compiler


@pytest.fixture
def compile_probe(tmp_path, windows_tools):
    def compile_(name, sources, main=None):
        exe = tmp_path / (name + '.exe')
        command = [windows_tools[1], '/nologo', '/target:exe', '/platform:x86', '/out:' + str(exe),
                   '/r:System.Data.dll', '/r:System.Xml.dll', '/r:System.Drawing.dll']
        if main:
            command.append('/main:' + main)
        command += [ROOT / source for source in sources]
        run(command, ROOT)
        exe.with_suffix('.exe.config').write_text('<configuration><startup useLegacyV2RuntimeActivationPolicy="true"><supportedRuntime version="v4.0"/></startup></configuration>')
        return exe
    return compile_


@pytest.fixture
def isolated_app(tmp_path, request):
    """A fresh project AND deployed executable per case: no live database resolver fallback."""
    root = tmp_path / 'project'
    root.mkdir()
    for name in ('Common', 'Features', 'Lib', 'Report', 'Resources', 'Properties', 'Config', 'Tools', 'Tests'):
        if (ROOT / name).exists():
            shutil.copytree(ROOT / name, root / name, ignore=shutil.ignore_patterns('__pycache__', '.pytest_cache'))
    for name in ('CuahangNongduoc.csproj', 'App.config', 'Program.cs'):
        if (ROOT / name).exists():
            shutil.copy2(ROOT / name, root / name)
    (root / 'Database').mkdir()
    shutil.copy2(ROOT / 'Database/cuahang.dll', root / 'Database/cuahang.dll')
    # Historical scripts expect the XML beside their database. This is only a test fixture.
    if (ROOT / 'Config/phihoadon.xml').exists():
        shutil.copy2(ROOT / 'Config/phihoadon.xml', root / 'Database/phihoadon.xml')
    original = Path(request.config.getoption('--app-exe')).resolve()
    assert original.exists(), f'Build the application first: {original}'
    for relative in ('bin/Debug', 'obj/LayoutValidation'):
        target = root / relative
        target.mkdir(parents=True)
        for artifact in original.parent.iterdir():
            if artifact.is_file() and artifact.suffix.lower() in ('.dll', '.exe', '.config'):
                shutil.copy2(artifact, target / artifact.name)
        if original.name != 'CuahangNongduoc.exe':
            shutil.copy2(original, target / 'CuahangNongduoc.exe')
    assert root.resolve() != ROOT.resolve()
    return root
