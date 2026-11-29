import pytest
from conftest import run


@pytest.mark.unit
@pytest.mark.parametrize('dealer', [False, True], ids=['customer', 'dealer'])
@pytest.mark.parametrize('phone,allowed', [
    ('0901234567', True), ('001234', True), ('abc', False), ('090abc1234', False),
    ('090 123', False), ('+84901234567', False), ('１２３', False),
])
def test_add_and_edit_phone(phone, allowed, dealer, compile_probe, tmp_path):
    executable = compile_probe('phone', ['Tests/pytest/PhoneValidationProbe.cs',
                                         'Features/QuanLyDanhMuc/Backend/KhachHangFactory.cs'])
    assert 'PASS:' in run([executable, phone, str(allowed), str(dealer)], tmp_path)
