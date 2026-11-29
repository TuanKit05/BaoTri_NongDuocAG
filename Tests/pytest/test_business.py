import pytest
import shutil
from conftest import ROOT, run

RULES = ['Features/BanHang/Backend/BoTinhUuDai.cs', 'Features/BanHang/Backend/IChienLuocUuDai.cs']
MATH = ['Features/BanHang/Backend/TinhTienHoaDon.cs', 'Features/BanHang/Backend/KetQuaUuDai.cs']


@pytest.mark.unit
@pytest.mark.parametrize('name,sources', [
    ('channel_rules', RULES + ['Tests/ChannelDiscounts.Rules.cs']),
    ('gift_rules', RULES + ['Tests/GiftProducts.Rules.cs']),
    ('invoice_totals', RULES + MATH + ['Features/BanHang/Backend/PhieuBan.cs', 'Tests/ChannelDiscounts.Model.cs']),
    ('gift_stock_workflow', RULES + MATH + ['Common/LotAllocation.cs', 'Tests/SalePromotions.Workflow.cs']),
])
def test_business_workflows(name, sources, compile_probe, tmp_path):
    executable = compile_probe(name, sources)
    output = run([executable], tmp_path)
    assert 'PASS:' in output


@pytest.mark.database
@pytest.mark.parametrize('name,extra,main', [
    ('warehouse_backup', [], 'HighPriorityServicesTest'),
    ('report_permissions', ['Tests/HighPriority.Reports.cs', 'Features/BaoCao/Backend/BaoCaoTongHopService.cs',
                            'Features/BaoCao/Backend/TonKhoTaiNgayService.cs'], 'HighPriorityReportsTest'),
])
def test_jet_workflows(name, extra, main, compile_probe, tmp_path):
    executable = compile_probe(name, ['Tests/HighPriority.Services.cs', 'Common/WarehouseCost.cs',
                                      'Common/DatabaseBackupService.cs'] + extra, main)
    # Database under a dedicated parent keeps daily backups/config isolated as well.
    output = run([executable, ROOT / 'Database/cuahang.dll', tmp_path / 'runtime/Database'], tmp_path)
    assert 'PASS:' in output


@pytest.mark.database
def test_fixture_initializes_cost_layers_via_reflection(compile_probe, tmp_path, windows_tools):
    # This assembly contains the isolated service probe, not the WinForms application.
    executable = compile_probe('fixture_bridge', ['Tests/HighPriority.Services.cs', 'Common/WarehouseCost.cs',
                                                  'Common/DatabaseBackupService.cs'], 'HighPriorityServicesTest')
    shutil.copy2(ROOT / 'Database/cuahang.dll', tmp_path / 'copy.mdb')
    script = tmp_path / 'fixture.ps1'
    script.write_text(r'''
param([string]$Probe,[string]$Helper)
$ErrorActionPreference='Stop'
[void][Reflection.Assembly]::LoadFrom($Probe)
[CuahangNongduoc.DataService]::m_ConnectString="Provider=Microsoft.Jet.OLEDB.4.0;Data Source=$PSScriptRoot\copy.mdb;OLE DB Services=-2"
. $Helper
Initialize-TestOpeningLayers
Initialize-TestOpeningLayers
$c=New-Object Data.OleDb.OleDbConnection([CuahangNongduoc.DataService]::m_ConnectString)
try {
 $c.Open();$command=$c.CreateCommand()
 $command.CommandText='SELECT COUNT(*) FROM MA_SAN_PHAM M LEFT JOIN LOP_GIA_VON L ON M.ID=L.MA_LO WHERE L.MA_LO IS NULL'
 if([int]$command.ExecuteScalar() -ne 0){throw 'Opening layers missing'}
 Write-Output 'PASS: real OleDbConnection crosses reflection boundary and layer initialization is idempotent'
} finally {$c.Dispose()}
''', encoding='utf-8-sig')
    output = run([windows_tools[0], '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', script,
                  '-Probe', executable, '-Helper', ROOT / 'Tests/SaleFixture.Helpers.ps1'], tmp_path)
    assert 'PASS:' in output
