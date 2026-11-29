import json
import shutil
import pytest
from conftest import ROOT, run


@pytest.fixture(scope='module')
def schema(tmp_path_factory, windows_tools):
    folder = tmp_path_factory.mktemp('schema')
    shutil.copy2(ROOT / 'Database/cuahang.dll', folder / 'copy.mdb')
    script = folder / 'schema.ps1'
    script.write_text(r'''
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=New-Object Text.UTF8Encoding($false)
$c=New-Object Data.OleDb.OleDbConnection("Provider=Microsoft.Jet.OLEDB.4.0;Data Source=$PSScriptRoot\copy.mdb;Mode=Read;OLE DB Services=-2")
$c.Open()
try {
 $result=@{}
 foreach($row in $c.GetSchema('Tables').Rows){
  $name=$row.TABLE_NAME
  if($row.TABLE_TYPE -ne 'TABLE' -or $name -like 'MSys*'){continue}
  $cols=$c.GetOleDbSchemaTable([Data.OleDb.OleDbSchemaGuid]::Columns,[object[]]@($null,$null,$name,$null))
  $fields=@{};foreach($col in $cols.Rows){$fields[$col.COLUMN_NAME]=[int]$col.DATA_TYPE}
  $a=New-Object Data.OleDb.OleDbDataAdapter("SELECT * FROM [$name] WHERE 1=0",$c)
  $a.MissingSchemaAction=[Data.MissingSchemaAction]::AddWithKey
  $t=New-Object Data.DataTable;[void]$a.Fill($t)
  $result[$name]=@{fields=$fields;key=@($t.PrimaryKey | ForEach-Object ColumnName)}
 }
 $result | ConvertTo-Json -Depth 8 -Compress
} finally {$c.Dispose()}
''', encoding='utf-8-sig')
    return json.loads(run([windows_tools[0], '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', script], folder))


@pytest.mark.database
@pytest.mark.parametrize('tables', [
    ['SAN_PHAM','DON_VI_TINH','KHACH_HANG','NHA_CUNG_CAP','LY_DO_CHI'],
    ['PHIEU_NHAP','MA_SAN_PHAM','BIEN_DONG_KHO','CAU_HINH_KHO'],
    ['PHIEU_BAN','CHI_TIET_PHIEU_BAN','DICH_VU','CHI_TIET_DICH_VU','UU_DAI'],
    ['PHIEU_THANH_TOAN','PHIEU_CHI','DU_NO_KH'],
    ['TAI_KHOAN','VAI_TRO','QUYEN','TAI_KHOAN_VAI_TRO','VAI_TRO_QUYEN','NHAT_KY'],
    ['BO_DEM_MA','LOP_GIA_VON','PHAN_BO_GIA_VON'],
], ids=['catalog','warehouse','sales','cash_debt','auth_audit','cost_ids'])
def test_module_tables(schema, tables):
    assert set(tables) <= schema.keys()


@pytest.mark.database
@pytest.mark.parametrize('table,fields', [
    ('PHIEU_BAN', ['TONG_TIEN','DA_TRA','CON_NO','TIEN_VAN_CHUYEN','TIEN_CK_THUONG_MAI']),
    ('PHIEU_CHI', ['TONG_TIEN']), ('PHIEU_THANH_TOAN', ['TONG_TIEN']),
    ('CHI_TIET_PHIEU_BAN', ['GIA_VON','THANH_TIEN_GIA_VON']),
])
def test_money_is_currency(schema, table, fields):
    for field in fields:
        assert schema[table]['fields'][field] == 6, f'{table}.{field} must be Currency'


@pytest.mark.database
def test_paid_and_gift_can_share_lot(schema):
    assert set(schema['CHI_TIET_PHIEU_BAN']['key']) == {'ID_PHIEU_BAN','ID_MA_SAN_PHAM','LA_HANG_TANG'}


@pytest.mark.database
def test_expense_and_manual_lot_keys(schema):
    assert schema['PHIEU_CHI']['key'] == ['ID']
    assert schema['MA_SAN_PHAM']['key'] == ['ID']
    assert {'ID_LY_DO_CHI','NGAY_CHI','TONG_TIEN','GHI_CHU'} <= schema['PHIEU_CHI']['fields'].keys()
