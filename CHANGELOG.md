# Nhật ký thay đổi

## 26.8.3.1-9office.2 — 2026-12-20

- Giao diện mặc định là **sáng**, kể cả khi Windows bật chế độ tối (trước đây theo Windows nên ra nền đen). Người dùng vẫn đổi được trong Công cụ › Tùy chọn › 9Office › Giao diện.
- poppler 26.11 (đọc PDF): dịch bằng `-std:c++latest` và tự sửa cú pháp lambda C++23 để MSVC 2022 dịch được.
- `build.sh`: make 32-bit gọi được `wsl.exe`; kiểm tra trước bằng bước `maketest`.
- `build-windows.ps1`: tự loại trừ thư mục build khỏi Windows Defender; WSL1 khi máy tắt ảo hóa.

## 26.8.3.1-9office.1 — 2026-12-19

- Chuyển 9Office sang build từ mã nguồn LibreOffice 26.8.3.1 (repo ONLYOFFICE cũ giữ nguyên ở `9Office_ONLYOFFICE`).
- Thương hiệu 9Office: màn hình khởi động, Start Center, Giới thiệu, 31 icon ứng dụng/tài liệu, icon cửa sổ, ảnh bộ cài MSI.
- Mặc định: giao diện Tab, tiếng Việt, Times New Roman 13pt, A4, cm, lưu .docx/.xlsx/.pptx, tắt quyên góp/What's new/mẹo.
- Bộ cài MSI riêng (thư mục, UpgradeCode, GUID component), luôn cài giao diện tiếng Việt; `9Office_Setup.exe` bọc MSI bằng Inno Setup.
- `build-windows.ps1`: kiểm tra + tự cài Visual Studio 2022, WSL Ubuntu-24.04, make/pkgconf/jom/Strawberry Perl theo cấu hình chính thức của LibreOffice.
- Bản dịch tiếng Việt bổ sung (~11.700 chuỗi dịch mới + dùng lại bản dịch có sẵn): ~62% → ~99% giao diện. Sửa vài bản dịch sai của LibreOffice (tên màu trong Math). `merge_po.py` hỗ trợ chuỗi số nhiều.
- CI: kiểm tra bản vá trên mã nguồn thật, kiểm tra officecfg bằng XSLT của LibreOffice, chạy configure trên Windows.
