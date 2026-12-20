# 9Office

Bộ ứng dụng văn phòng (văn bản, bảng tính, trình chiếu) của **Công ty TNHH Tổng hợp Ngọc Mỹ Kim**, build **từ mã nguồn LibreOffice 26.8.3** với thương hiệu 9Office và các mặc định cho người dùng Việt Nam. Dùng nội bộ và cài miễn phí cho khách hàng 9pos, không phụ thuộc bản quyền Microsoft Office.

![Logo, màn hình khởi động và icon 9Office](docs/img/branding-preview.png)

## 9Office khác LibreOffice gốc ở đâu

| Hạng mục | Thay đổi |
|---|---|
| Tên, logo | 9Office ở mọi nơi: màn hình khởi động, Start Center, hộp thoại Giới thiệu, icon ứng dụng và tài liệu, bộ cài MSI |
| Giao diện | Dạng Tab (ribbon) cho Writer/Calc/Impress/Draw, icon Colibre; luôn sáng, không theo chế độ tối của Windows (đổi ở `branding.json` → `appearance`: `light`/`dark`/`auto`) |
| Ngôn ngữ | Giao diện tiếng Việt, ngôn ngữ tài liệu tiếng Việt (kiểm tra chính tả vi_VN) |
| Văn bản | Times New Roman 13pt, khổ giấy A4, đơn vị đo cm (kể cả khi Windows đặt vùng en-US) |
| Định dạng lưu | Mặc định .docx / .xlsx / .pptx, không hỏi "giữ định dạng" mỗi lần lưu |
| Bỏ bớt | Quyên góp, "Tham gia", "Gửi phản hồi", Hỏi đáp, hộp thoại chào/What's new, mẹo mỗi ngày |
| Bộ cài | `C:\Program Files\9Office`, UpgradeCode và GUID riêng (không đè LibreOffice thật), luôn cài giao diện tiếng Việt |

Danh sách đầy đủ ở `scripts/apply_branding.py`; mọi giá trị chỉnh ở `branding/branding.json`.

### Xem trước

Ảnh chụp các mặc định trên bản LibreOffice có sẵn trong máy Linux dùng để kiểm tra (giao diện kiểu Linux, chưa phải giao diện Windows; bản build thật là LibreOffice 26.8.3 trên Windows):

| Start Center | Hộp thoại Giới thiệu |
|---|---|
| ![Start Center](docs/img/preview-startcenter.png) | ![Giới thiệu](docs/img/preview-about.png) |

Writer mở ra ở giao diện Tab, Times New Roman 13pt, ngôn ngữ tài liệu tiếng Việt:

![Writer giao diện Tab](docs/img/preview-writer-tabbed.png)

## Build trên Windows

**Cần:** Windows 10 (2004+) hoặc 11, 64-bit; ~60 GB trống ở ổ chứa thư mục làm việc (mặc định `C:\9office-lo`; ổ khác thì thêm `-Work D:\9office-lo`); nên có 16 GB RAM; mạng ổn định. Thư mục build ONLYOFFICE cũ `C:\9office-work` có thể xóa để lấy chỗ.
Các thứ còn lại (Visual Studio 2022, WSL Ubuntu, make, Strawberry Perl…) script **tự kiểm tra và tự cài** — khi cần quyền Admin, Windows sẽ hiện hộp thoại để anh bấm **Yes**.

Mở PowerShell (không cần chạy bằng Admin):

```powershell
git clone https://github.com/nguyenhuy289/9Office_LibreOffice.git
cd 9Office_LibreOffice

# 1) Chỉ kiểm tra, liệt kê đủ mọi thứ còn thiếu một lần
powershell -ExecutionPolicy Bypass -File .\build-windows.ps1 -CheckOnly

# 2) Tự cài phần thiếu + build
powershell -ExecutionPolicy Bypass -File .\build-windows.ps1
```

- Nếu script báo **"KHỞI ĐỘNG LẠI MÁY"** (lần đầu cài WSL hoặc bật WSL1): khởi động lại rồi chạy lại lệnh 2.
- Máy chưa bật ảo hóa trong BIOS (WSL2 không chạy): script tự chuyển Ubuntu-24.04 sang **WSL1**, không cần vào BIOS. Nếu Ubuntu-24.04 đã có sẵn dạng WSL2 mà không chuyển được, chạy lại với `-ResetWsl` (gỡ và cài lại Ubuntu-24.04, mất dữ liệu bên trong distro đó).
- Visual Studio phải **đóng hết** khi script thêm thành phần C++ (script sẽ nhắc).
- Lần đầu build mất **3–8 giờ** tùy máy. Bị ngắt giữa chừng (tắt máy, mất mạng) thì chạy lại lệnh 2 — build làm tiếp, không làm lại từ đầu.
- Script tự thêm `C:\9office-lo` vào danh sách loại trừ của Windows Defender (configure của LibreOffice bắt buộc, và build nhanh hơn nhiều). Lúc configure, Defender có thể báo phát hiện `EICAR_Test_File` — đó là file thử vô hại do LibreOffice tạo để kiểm tra trình diệt virus, không phải virus. Dùng trình diệt virus khác thì tự loại trừ thư mục này.
- Nhật ký từng lần build: `C:\9office-lo\logs\build-*.log`.

**Kết quả** (chép sẵn vào thư mục `dist\` của repo):

| File | Dùng khi |
|---|---|
| `9Office_Setup.exe` | Cài cho khách: bấm đúp, trình cài tiếng Việt (cần Inno Setup trên máy build; không có thì chỉ có file .msi) |
| `9Office_26.8.3.1_x64.msi` | Cài trực tiếp, hoặc cài hàng loạt/im lặng: `msiexec /i 9Office_26.8.3.1_x64.msi /qn UI_LANGS=en_US,vi` |

### Chạy riêng từng bước

```powershell
.\build-windows.ps1 -Steps brand,make,package   # vd: đổi logo xong, build lại phần đổi
```

Các bước: `fetch` (tải mã nguồn LibreOffice) → `brand` (áp thương hiệu, bản dịch) → `configure` → `make` → `package`.

### Cách build được chọn và lý do

Script làm đúng theo cấu hình chính thức mà LibreOffice để sẵn trong mã nguồn (`.config/*.winget`) và đang dùng trên máy build CI của họ: Visual Studio 2022 + Git Bash + WSL Ubuntu‑24.04 chạy `configure`, `make-4.2.1-msvc`, `pkgconf-2.4.3`, Strawberry Perl portable (đúng phiên bản, kiểm tra SHA256). Các công cụ tải về `C:\9office-lo\tools`, không đụng Python/Perl/make anh đã cài sẵn trên máy; lúc build PATH được làm sạch để không dùng nhầm.

Kiểm tra tự động trên GitHub Actions (tab **Actions** của repo):
- **Kiểm tra bản vá**: áp thương hiệu lên mã nguồn LibreOffice 26.8.3.1, kiểm tra XML/Perl/PO/PowerShell và chạy đúng các bước XSLT mà LibreOffice dùng cho officecfg.
- **Windows - chuẩn bị + configure**: chạy chính `build-windows.ps1` trên máy Windows của GitHub: kiểm tra/cài công cụ, tải mã nguồn, áp thương hiệu, configure — **đã chạy thành công**. Bước `make` (nhiều giờ) và đóng gói MSI chỉ chạy được trên máy anh.

Lỗi đã bắt được nhờ chạy thử trên Windows thật: Git for Windows 2.56 đổi thư mục `mingw64` → `ucrt64` làm configure của LibreOffice 26.8.3 không nhận ra chế độ WSL; 9Office áp sẵn bản vá chính thức tdf#174154 lấy từ LibreOffice 27.2.

## Bản dịch tiếng Việt

Giao diện tiếng Việt của LibreOffice 26.8 mới dịch khoảng **62%** (Writer ~38%), nên còn nhiều chữ tiếng Anh. Ở bước `brand`, 9Office tự bổ sung:

1. Bản dịch bổ sung trong `l10n/vi/` (cùng cấu trúc với `translations/source/vi/` của LibreOffice): ~11.700 chuỗi — menu, thanh tab, hộp thoại, thanh bên, chú giải mở rộng, bộ lọc/định dạng tập tin, trộn thư, cơ sở dữ liệu, công thức, bộ cài MSI.
2. Dùng lại bản dịch có sẵn cho những câu giống hệt đã được dịch ở module khác (~3.450 chuỗi), giữ thống nhất thuật ngữ.

Sau hai bước này giao diện đạt **~99%** tiếng Việt (Writer, Calc, Impress, hộp thoại chung đều gần đủ). Phần cố ý giữ tiếng Anh: tên hàm Calc (giống Excel), từ khóa emoji của Tự sửa (`:apple:`…), lệnh LibreLogo và vài chuỗi chỉ có ký hiệu.

**Dịch thêm sau khi đã build:** không cần build lại từ đầu. Kéo bản dịch mới về (`git pull`) rồi chạy:

```powershell
powershell -ExecutionPolicy Bypass -File .\build-windows.ps1 -Steps brand,make,package
```

Bước `brand` gộp bản dịch mới và xóa các file `.mo` tiếng Việt cũ; `make` chỉ dịch lại các file đó cùng phần menu (officecfg) rồi đóng gói lại MSI. Máy đã cài 9Office chỉ cần chạy bộ cài mới — bộ cài tự gỡ bản cũ cùng phiên bản rồi cài đè.

Xuất các chuỗi còn thiếu để dịch tiếp:

```bash
python3 scripts/merge_po.py --src C:/9office-lo/core --export-todo l10n/todo
```

## Nâng phiên bản LibreOffice

Sửa `libreoffice.tag` và `libreoffice.version` trong `branding/branding.json` (vd `libreoffice-26.8.4.2`), chạy lại build. Nếu bản LibreOffice mới đổi đoạn mã mà script cần sửa, bước `brand` sẽ báo `[LOI]` đúng file đó thay vì build ra bản sai.

## Giấy phép

- LibreOffice phát hành theo **MPL-2.0**; các file của LibreOffice mà 9Office sửa vẫn giữ MPL-2.0. Mã nguồn các thay đổi là repo này; hộp thoại Giới thiệu của 9Office ghi đường dẫn tới đây. Khi phát hành bản cài cho khách, repo cần để **công khai** (hoặc gửi mã nguồn khi khách yêu cầu) theo MPL-2.0.
- Tên và logo LibreOffice là thương hiệu của The Document Foundation; 9Office dùng tên/logo riêng và chỉ ghi "dựa trên LibreOffice" như mô tả nguồn gốc. Xem `NOTICE.md`.

## Hạn chế đã biết

- Không nên cài song song với LibreOffice thật trên cùng máy: hai bên dùng chung ProgID liên kết file (`LibreOffice.WriterDocument.1`…), cài/gỡ bên này có thể đổi liên kết file của bên kia. Bộ cài và thư mục đã tách riêng.
- Trợ giúp (F1) mở bản online của LibreOffice.
- Phần đặc thù kiểu HST Office (chuyển mã TCVN3/VNI → Unicode, hàm DOCSO/BODAU, mẫu văn bản NĐ 30/2020) chưa có; sẽ làm thành phần mở rộng ở bước sau.

## Cấu trúc repo

```
build-windows.ps1          Kiểm tra + tự cài công cụ + gọi build (chạy trên Windows)
scripts/build.sh           Các bước build (chạy trong Git Bash)
scripts/apply_branding.py  Áp thương hiệu + mặc định lên mã nguồn LibreOffice
scripts/merge_po.py        Gộp bản dịch tiếng Việt bổ sung
scripts/setup_wsl.sh       Chuẩn bị WSL Ubuntu-24.04
branding/branding.json     Mọi giá trị: tên, công ty, phiên bản LibreOffice, mặc định
branding/tools/            Script sinh logo/icon (đã sinh sẵn, máy build không cần chạy)
branding/brand/            Ảnh khởi động, logo, About (--with-branding)
branding/overlay/          Icon .ico, ảnh bộ cài MSI (chép đè lên mã nguồn)
installer/                 Trình cài 9Office_Setup.exe (Inno Setup)
l10n/vi/                   Bản dịch tiếng Việt bổ sung
windows/2022.vsconfig      Thành phần Visual Studio cần (lấy từ mã nguồn LibreOffice)
tests/preview/             Xem trước mặc định trên LibreOffice có sẵn (Linux)
```
