# Kiểm thử tự động — Cửa hàng Nông dược (Access)

Bộ pytest dành cho bản C# WinForms dùng Access tại `Database\cuahang.dll`. Không sử dụng SQL Server hoặc Selenium. Pytest điều phối các probe C# và kịch bản PowerShell kiểm tra mã xử lý thật.

## 1. Chuẩn bị

- Windows có .NET Framework 4, Jet OLE DB 4.0 bản 32-bit và Python 3.12 trở lên.
- Visual Studio có Roslyn C# compiler. Runner tự tìm bằng `vswhere`; nếu cần, đặt `NONGDUOC_CSC` tới `csc.exe` trong thư mục Roslyn.
- Để kiểm tra WinForms: Build code hiện tại bằng Visual Studio; cần thư viện ReportViewer của dự án và một phiên Windows có desktop tương tác.
- Đóng ứng dụng và Access trước khi chạy để dữ liệu nguồn không thay đổi trong lúc sao chép/đối chiếu.

Chạy tại thư mục chứa `CuahangNongduoc.csproj`:

```powershell
python -m pip install -r Tests\pytest\requirements.txt
powershell -ExecutionPolicy Bypass -File .\Tests\Run-Tests.ps1
```

Lệnh này chạy 38 ca không mở ứng dụng; 30 nhóm WinForms được báo SKIPPED.

## 2. Chạy đầy đủ trên máy Windows

Build ứng dụng hiện tại, sau đó:

```powershell
powershell -ExecutionPolicy Bypass -File .\Tests\Run-Tests.ps1 -Full
```

Hoặc trực tiếp:

```powershell
python -m pytest -v --strict-markers --strict-config --run-winforms --case-timeout=300 --junitxml=TestResults/pytest-full.xml
```

Tổng cộng hiện có **68 ca pytest**, gồm 30 nhóm tích hợp có nhiều assertion bên trong. Con số này không có nghĩa bao phủ mọi nhánh mã hoặc mọi thao tác chuột/bàn phím. Một số kịch bản dựa vào dữ liệu mẫu của dự án; lỗi cần được phân tích, không tự đổi thành SKIP hay PASS.

Chạy riêng:

```powershell
python -m pytest -v Tests/pytest/test_customers.py
python -m pytest -v -m database
python -m pytest -v --run-winforms -k cash_binding_crud
python -m pytest -v --run-winforms -k unit_crud
```

## 3. Phạm vi

| Tệp | Nội dung |
|---|---|
| `test_business.py` | Kênh bán hàng, ưu đãi, mua tặng, tính tiền và phí, phân lô; probe giá vốn, sao lưu và báo cáo trên database sao chép |
| `test_customers.py` | Thêm/sửa khách hàng và đại lý: giữ số 0 đầu, chỉ nhận chữ số ASCII; loại chữ, dấu, khoảng trắng và chữ số Unicode |
| `test_schema.py` | Bảng cần có, Currency, khóa ghép dòng bán/tặng, phiếu chi và mã lô |
| `test_full_system.py` | 30 nhóm: xác thực, quyền, mã tự tăng, nhật ký, CRUD, thu chi, nhập hàng, ưu đãi, dịch vụ, kho, giá vốn, dữ liệu in và bố cục form |
| `test_failure_artifacts.py` | Lưu log đúng ca/pha lỗi, chỉ lấy ảnh liên quan và chụp trước khi giải phóng form |

Probe độc lập có các lớp phụ trợ thay thế để cô lập bài toán. PASS phần này không chứng minh xác thực, phân quyền hoặc giao diện đầu cuối đã đúng. Cần chạy các nhóm tích hợp tương ứng. Các ca in không kiểm tra máy in vật lý hoặc bảo đảm mọi pixel của bản in.

## 4. Cách ly dữ liệu và bằng chứng

Mỗi nhóm tích hợp dùng bản sao project, cấu hình, executable và database dưới `obj/pytest/<mã lần chạy>`. Resolver dữ liệu nằm trong project sao chép. SHA-256 database chính được đối chiếu khi kết thúc. Không chạy bán hàng thật đồng thời hoặc dùng pytest-xdist.

- `TestResults/pytest-access.xml`: kết quả mặc định.
- `TestResults/pytest-full.xml`: kết quả khi dùng `-Full`.
- `TestResults/failures/<lần chạy>`: log lỗi và ảnh form liên quan.
- `--no-failure-screenshots`: chỉ lưu log.

Runner chụp form bằng `DrawToBitmap` trước khi giải phóng khi có thể; không chụp desktop hay terminal. Lỗi backend/setup không có form sẽ chỉ có log. Một số control không hỗ trợ render đầy đủ. Không tạo ảnh thay thế cho lỗi đã qua.

**PASSED**: assertion đã chạy thành công. **FAILED/ERROR**: kiểm tra không thành công, xem log. **SKIPPED**: chưa chạy, không được tính là thành công.

## 5. Đưa lên GitHub

Commit `pytest.ini`, `Tests/pytest/`, các tệp C#/PowerShell được test tham chiếu trong `Tests/`, `Tests/Run-Tests.ps1` và `.github/workflows/pytest.yml`, cùng mã ứng dụng cần kiểm tra. Không commit `bin`, `obj`, cache, log/ảnh lỗi, backup hoặc dữ liệu khách hàng thật. Dùng database mẫu đã loại thông tin nhạy cảm nếu chia sẻ dữ liệu cho người khác kiểm thử.

Workflow chạy khi push, pull request hoặc bấm Run workflow. GitHub Windows runner chỉ chạy **23 ca độc lập** (4 nghiệp vụ, 14 kiểm tra số điện thoại, 5 bằng chứng lỗi), không cần Jet hay Build toàn bộ ứng dụng. JUnit và log được tải lên mục Artifacts, giữ 7 ngày. Workflow không chạy full WinForms và không thể thay cho kết quả `-Full` trên máy thật.

## 6. Trạng thái xác minh

Việc thu thập test hoặc phân tích cú pháp thành công chưa phải kết quả PASS của toàn hệ thống. Môi trường Codex từng chặn việc chạy compiler do kết nối telemetry ngoài phạm vi cho phép. Hãy chạy lệnh trên tại PowerShell Windows thông thường để có kết quả tích hợp thực tế. Không có cơ chế bỏ qua assertion thất bại.
