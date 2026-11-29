"""Regression groups reuse the project's integration assertions; each receives its own project copy."""
import re
import pytest
from conftest import ROOT, run

CASES = [
    ('auth_roles', 'PhanQuyen.Integration.ps1'),
    ('audit_log', 'AuditLog.Integration.ps1'),
    ('auto_ids', 'AutoIncrement.Integration.ps1'),
    ('sale_crud', 'BanHang.CRUD.ps1'),
    ('cash_binding_crud', 'CashForms.Workflow.ps1'),
    ('database_errors', 'DatabaseErrors.Integration.ps1'),
    ('promotion_settings', 'DiscountSettings.Integration.ps1'),
    ('expense_required_fields', 'ExpenseCreate.Integration.ps1'),
    ('expense_print', 'ExpenseReport.Integration.ps1'),
    ('expiry_warning', 'ExpiryWarning.YCKHO09.ps1'),
    ('forms', 'Forms.Regression.ps1'),
    ('gift_cost_privacy', 'GiftCostPermissions.Integration.ps1'),
    ('import_print', 'ImportReport.Integration.ps1'),
    ('invoice_services', 'InvoiceServices.Integration.ps1'),
    ('fefo_allocation', 'LotAllocation.YCKHO02.ps1'),
    ('receipt_print', 'PaymentReport.Integration.ps1'),
    ('sale_print', 'PrintSale.YCLOI11.ps1'),
    ('receipt_quantity', 'ReceiptQuantity.YCKHO08.ps1'),
    ('sale_layout', 'SaleDocumentLayout.ps1'),
    ('shipping_service_totals', 'SaleFees.Workflow.ps1'),
    ('sales_report', 'SalesReport.Integration.ps1'),
    ('service_crud', 'Services.Crud.ps1'),
    ('startup', 'Startup.Runtime.ps1'),
    ('stock_transactions', 'Stock.YCLOI10.Integration.ps1'),
    ('stock_checkout', 'StockCheckout.YCKHO07.ps1'),
    ('unit_crud', 'Units.Workflow.ps1'),
    ('warehouse_audit', 'WarehouseAudit.YCKHO10.ps1'),
    ('fifo_cost', 'WarehouseCost.YCKHO05.ps1'),
    ('saved_cost', 'WarehouseCost.YCKHO06.ps1'),
    ('warehouse_settings', 'WarehouseSettings.YCKHO01.ps1'),
]


@pytest.mark.winforms
@pytest.mark.parametrize('group,script', CASES, ids=[case[0] for case in CASES])
def test_full_application(group, script, isolated_app, windows_tools, request):
    path = isolated_app / 'Tests' / script
    signature = path.read_text(encoding='utf-8-sig').splitlines()[0]
    evidence = isolated_app.parent / 'failure-evidence'
    if not request.config.getoption('--no-failure-screenshots'):
        request.node._form_evidence = evidence
    command = [windows_tools[0], '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
               '-File', ROOT / 'Tests/pytest/RunWithEvidence.ps1', '-TestScript', path,
               '-ProjectRoot', isolated_app, '-EvidenceDirectory',
               str(evidence) if not request.config.getoption('--no-failure-screenshots') else '']
    if re.search(r'\$AssemblyPath\b', signature):
        command += ['-AssemblyPath', isolated_app / 'bin/Debug/CuahangNongduoc.exe']
    output = run(command, isolated_app, request.config.getoption('--case-timeout'))
    assert 'PASS' in output.upper(), f'Script exited without a PASS confirmation:\n{output}'
