<#
  Build 9Office (LibreOffice mang thuong hieu 9Office) tu ma nguon tren Windows 10/11 x64.

  Chay trong PowerShell (KHONG can mo bang quyen Administrator; khi can cai Visual Studio
  hoac WSL, Windows se tu hien hop thoai UAC de anh bam Yes):

      cd "<thu muc repo 9Office>"
      powershell -ExecutionPolicy Bypass -File .\build-windows.ps1 -CheckOnly   # chi kiem tra
      powershell -ExecutionPolicy Bypass -File .\build-windows.ps1              # kiem tra + tu cai thieu + build

  Tham so:
    -Work      thu muc lam viec, KHONG co dau cach (mac dinh C:\9office-lo, can ~60 GB trong)
    -CheckOnly chi kiem tra, khong cai, khong build
    -Steps     fetch,brand,configure,make,package (mac dinh: all)
    -InnoDir   chon ban Inno Setup cu the de dong goi 9Office_Setup.exe (khong bat buoc)
    -MinFreeGB dung luong trong toi thieu khi bat dau (mac dinh 60)
    -ResetWsl  go va cai lai Ubuntu-24.04 dang WSL1 neu khong khoi dong duoc (mat du lieu trong distro do)

  Cach build theo dung huong dan chinh thuc cua LibreOffice (.config/*.winget trong ma nguon):
  Visual Studio 2022 + Git Bash + WSL Ubuntu-24.04 + make-msvc + pkgconf + Strawberry Perl portable.
#>
param(
    [string]$Work = "C:\9office-lo",
    [switch]$CheckOnly,
    [string[]]$Steps = @("all"),
    [string]$InnoDir = "",
    [int]$MinFreeGB = 60,
    [switch]$ResetWsl
)
# "Continue": Windows PowerShell 5.1 se dung script neu lenh ngoai (wsl, git...) ghi ra stderr khi dat "Stop"
$ErrorActionPreference = "Continue"
$ProgressPreference = "SilentlyContinue"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$env:WSL_UTF8 = "1"
$Repo = $PSScriptRoot
$cfg = Get-Content "$Repo\branding\branding.json" -Raw -Encoding UTF8 | ConvertFrom-Json
$Distro = "Ubuntu-24.04"
$Work = $Work.TrimEnd('\')
$script:bad = 0

function Ok($m)   { Write-Host "  [OK]    $m" -ForegroundColor Green }
function Warn($m) { Write-Host "  [!]     $m" -ForegroundColor Yellow }
function Miss($m) { Write-Host "  [THIEU] $m" -ForegroundColor Red; $script:bad++ }
function Info($m) { Write-Host "          $m" }
function Head($m) { Write-Host ""; Write-Host "== $m" -ForegroundColor Cyan }
function Reload-Path {
    $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
}
function Download($url, $dest, $sha) {
    if ((Test-Path $dest) -and $sha -and ((Get-FileHash $dest -Algorithm SHA256).Hash -eq $sha.ToUpper())) { return }
    New-Item -ItemType Directory -Force -Path (Split-Path $dest) -ErrorAction Stop | Out-Null
    for ($i = 1; $i -le 3; $i++) {
        try { Info "tai $url"; Invoke-WebRequest -Uri $url -OutFile $dest -UseBasicParsing -ErrorAction Stop; break }
        catch { if ($i -eq 3) { throw "Khong tai duoc $url : $($_.Exception.Message)" }; Start-Sleep 3 }
    }
    if ($sha) {
        $h = (Get-FileHash $dest -Algorithm SHA256).Hash
        if ($h -ne $sha.ToUpper()) { Remove-Item $dest -Force; throw "Sai SHA256 cho $url (tai lai)" }
    }
}
function Short($p) { (cmd /c "for %I in (`"$p`") do @echo %~sI") | Select-Object -Last 1 }
function Wsl([string[]]$a) { & wsl.exe @a | Out-Host; return $LASTEXITCODE }
function Wait-VSInstaller {
    # setup.exe/bootstrapper cua Visual Studio co the tra ve truoc khi cai xong -> doi tien trinh cai ket thuc
    Start-Sleep 5
    for ($i = 0; $i -lt 720; $i++) {
        $p = Get-Process -ErrorAction SilentlyContinue | Where-Object {
            ($_.Name -in "vs_installer", "vs_installershell", "vs_setup_bootstrapper", "vs_bootstrapper", "vs_community") -or
            ($_.Name -eq "setup" -and $_.Path -and $_.Path -like "*Microsoft Visual Studio\Installer\setup.exe") }
        if (-not $p) { return }
        Start-Sleep 10
    }
}

Write-Host "9Office $($cfg.libreoffice.version)  (LibreOffice $($cfg.libreoffice.tag))" -ForegroundColor Cyan
Write-Host "Thu muc lam viec: $Work"

# ------------------------------------------------------------------ may tinh
Head "May tinh"
$os = Get-CimInstance Win32_OperatingSystem
if ([Environment]::Is64BitOperatingSystem -and [int]$os.BuildNumber -ge 19041) { Ok "$($os.Caption) build $($os.BuildNumber)" }
else { Miss "Can Windows 10 2004 (build 19041) tro len, ban 64-bit" }
if ($os.Caption -match " N( |$)") {
    $mfp = (dism /English /Online /Get-CapabilityInfo /CapabilityName:Media.MediaFeaturePack 2>$null) -match "State : Installed"
    if ($mfp) { Ok "Media Feature Pack (Windows N)" } else { Warn "Windows ban N: nen cai Media Feature Pack (Settings > Apps > Optional features)" }
}
$cpu = (Get-CimInstance Win32_Processor | Measure-Object -Property NumberOfLogicalProcessors -Sum).Sum
$ram = [math]::Round($os.TotalVisibleMemorySize / 1MB)
Ok "$cpu luong CPU, $ram GB RAM"
if ($ram -lt 12) { Warn "RAM duoi 12 GB: build se rat cham, nen dong bot ung dung khi build" }
if ($Work -match " ") { Miss "-Work khong duoc co dau cach: $Work" }
if ($Work -match "Google Drive|OneDrive|Dropbox") { Warn "-Work nam trong thu muc dong bo dam may -> build cham/loi, nen dung C:\9office-lo" }
$drive = Split-Path -Qualifier $Work
$free = [math]::Round((Get-PSDrive $drive.TrimEnd(':')).Free / 1GB)
$need = $MinFreeGB
if (Test-Path "$Work\core\workdir") { $need = [math]::Min(15, $MinFreeGB) }
if ($free -ge $need) { Ok "O $drive con $free GB trong" } else { Miss "O $drive chi con $free GB, can >= $need GB (giai phong o dia hoac doi -Work)" }

# ------------------------------------------------------------------ chep script vao thu muc lam viec
New-Item -ItemType Directory -Force -Path $Work, "$Work\9office", "$Work\downloads", "$Work\tools\bin", "$Work\dist" | Out-Null
foreach ($d in "scripts", "branding", "windows", "installer", "l10n") {
    if (Test-Path "$Repo\$d") {
        if (Test-Path "$Work\9office\$d") { Remove-Item -Recurse -Force "$Work\9office\$d" }
        Copy-Item -Recurse "$Repo\$d" "$Work\9office\$d"
    }
}
# xuong dong kieu Unix cho file chay trong bash/WSL (phong khi git tren Windows doi sang CRLF)
$utf8 = New-Object System.Text.UTF8Encoding $false
Get-ChildItem "$Work\9office" -Recurse -Include *.sh, *.py, *.conf, *.json, *.po | ForEach-Object {
    $t = [IO.File]::ReadAllText($_.FullName)
    if ($t.Contains("`r`n")) { [IO.File]::WriteAllText($_.FullName, $t.Replace("`r`n", "`n"), $utf8) }
}

# ------------------------------------------------------------------ Git for Windows (Git Bash)
Head "Git for Windows"
Reload-Path
$bash = $null
$cands = @("$env:ProgramFiles\Git\bin\bash.exe")
$g = Get-Command git.exe -ErrorAction SilentlyContinue
if ($g) { $cands += Join-Path (Split-Path (Split-Path $g.Source)) "bin\bash.exe" }
foreach ($c in $cands) { if (Test-Path $c) { $bash = $c; break } }
if ($bash) {
    $gv = (& git --version) -replace "git version ", ""
    Ok "Git $gv  ($bash)"
} else { Miss "Git for Windows (co Git Bash)  ->  https://git-scm.com/download/win  (hoac: winget install Git.Git)" }

# ------------------------------------------------------------------ Visual Studio 2022
Head "Visual Studio 2022 (C++)"
$vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
$vsconfig = "$Work\9office\windows\2022.vsconfig"
$req = @(
    "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
    "Microsoft.VisualStudio.Component.VC.ATL",
    "Microsoft.VisualStudio.Component.VC.Redist.MSM",
    "Microsoft.VisualStudio.Component.VC.Llvm.Clang",
    "Microsoft.VisualStudio.Component.VC.CMake.Project",
    "Microsoft.VisualStudio.Component.Windows11SDK.22621",
    "Microsoft.Net.Component.4.8.SDK"
)
function Get-VS {
    if (-not (Test-Path $vswhere)) { return $null }
    # Windows PowerShell 5.1: ConvertFrom-Json tra ca mang thanh 1 doi tuong -> trai phang lai
    $raw = & $vswhere -products * -version "[17.0,18.0)" -format json | Out-String | ConvertFrom-Json
    $all = @($raw | ForEach-Object { $_ })
    if ($all.Count -eq 0) { return $null }
    # uu tien ban da co C++ va da cai tron ven (isComplete)
    $withCpp = @(& $vswhere -products * -version "[17.0,18.0)" -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath)
    $inst = $all | Where-Object { ($withCpp -contains $_.installationPath) -and $_.isComplete } | Select-Object -First 1
    if (-not $inst) { $inst = $all | Where-Object { $withCpp -contains $_.installationPath } | Select-Object -First 1 }
    if (-not $inst) { $inst = $all[0] }
    $missing = @()
    foreach ($r in $req) {
        $hit = @(& $vswhere -products * -version "[17.0,18.0)" -requires $r -property installationPath)
        if ($hit -notcontains $inst.installationPath) { $missing += $r }
    }
    return [pscustomobject]@{ Path = $inst.installationPath; Name = $inst.displayName; Ver = $inst.catalog.productDisplayVersion
                              Complete = [bool]$inst.isComplete; Missing = $missing }
}
function Invoke-VSSetup([string]$verb, [string]$extra) {
    # chay trinh cai Visual Studio bang quyen Admin (Windows hien UAC) va doi cai xong
    $setup = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\setup.exe"
    Wait-VSInstaller
    Info "Visual Studio Installer: $verb $extra"
    try {
        $p = Start-Process -Wait -PassThru -Verb RunAs -FilePath $setup -ArgumentList "$verb --installPath `"$($vs.Path)`" $extra --passive --norestart"
        Wait-VSInstaller
        $why = @{ 1 = "loi chung"; 5007 = "bi chan boi chinh sach"; 8006 = "Visual Studio dang chay"; 1001 = "trinh cai dang chay"; 1003 = "trinh cai dang chay" }
        if ($p.ExitCode -and $p.ExitCode -ne 3010) { Warn "Visual Studio Installer tra ve ma $($p.ExitCode) $($why[$p.ExitCode])" }
    } catch { Warn "Khong chay duoc Visual Studio Installer (UAC bi tu choi?): $($_.Exception.Message)" }
}
function Close-VSFirst {
    while (Get-Process devenv -ErrorAction SilentlyContinue) {
        Warn "Visual Studio dang mo -- trinh cai KHONG them thanh phan duoc khi Visual Studio dang chay."
        Read-Host "          Luu bai, dong het cua so Visual Studio roi nhan Enter" | Out-Null
    }
}
function Show-VSLog {
    $log = Get-ChildItem $env:TEMP -Filter "dd_setup_*_errors.log" -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if ($log -and $log.Length -gt 0) {
        Info "Loi cua Visual Studio Installer ($($log.FullName)):"
        Get-Content $log.FullName -Tail 8 | ForEach-Object { Info "  $_" }
    }
}
$vs = Get-VS
if ($vs -and $vs.Missing.Count -eq 0) { Ok "$($vs.Name) $($vs.Ver)" }
elseif ($CheckOnly) {
    if (-not $vs) { Miss "Visual Studio 2022 (Community mien phi) -- chay lai khong co -CheckOnly de tu cai" }
    else { Miss "$($vs.Name) thieu thanh phan: $($vs.Missing -join ', ')"; Info "chay lai khong co -CheckOnly de tu cai them" }
} else {
    if (-not $vs) {
        Info "Cai Visual Studio 2022 Community + thanh phan C++ (tai ~8 GB, Windows se hoi quyen Admin)..."
        $boot = "$Work\downloads\vs_community.exe"
        Download "https://aka.ms/vs/17/release/vs_community.exe" $boot $null
        Start-Process -Wait -FilePath $boot -ArgumentList "--config `"$vsconfig`" --passive --wait --norestart"
        Wait-VSInstaller
    } else {
        Info "$($vs.Name) ($($vs.Path)) thieu: $($vs.Missing -join ', ')"
        Close-VSFirst
        # lan cai/cap nhat truoc bi dung giua chung -> phai resume truoc khi them thanh phan
        if (-not $vs.Complete) { Invoke-VSSetup "resume" "" ; $vs = Get-VS }
        $adds = ($vs.Missing | ForEach-Object { "--add $_" }) -join " "
        Invoke-VSSetup "modify" $adds
        $vs = Get-VS
        if ($vs -and $vs.Missing.Count -gt 0) {
            # ban Visual Studio/trinh cai cu khong them duoc -> cap nhat len ban moi nhat roi them lai
            Info "Them khong duoc -> cap nhat Visual Studio len ban moi nhat roi thu lai (tai them vai GB)..."
            Close-VSFirst
            Invoke-VSSetup "update" ""
            $vs = Get-VS
            if ($vs -and $vs.Missing.Count -gt 0) {
                $adds = ($vs.Missing | ForEach-Object { "--add $_" }) -join " "
                Invoke-VSSetup "modify" $adds
            }
        }
    }
    $vs = Get-VS
    if ($vs -and $vs.Missing.Count -eq 0) { Ok "$($vs.Name) $($vs.Ver)" }
    elseif ($vs) {
        Miss "Van thieu: $($vs.Missing -join ', ')"
        Show-VSLog
        Info "Them tay: mo Visual Studio Installer > $($vs.Name) > Modify > tab Individual components,"
        Info "tim va danh dau: 'C++ 2022 Redistributable MSMs' va 'C++ Clang Compiler for Windows'"
        Info "> Modify. Xong chay lai script."
    }
    else { Miss "Cai Visual Studio 2022 chua xong (co the can khoi dong lai may)" }
}

# ------------------------------------------------------------------ ten ngan 8.3 (LibreOffice can cho duong dan co dau cach)
Head "Ten ngan 8.3 cho duong dan co dau cach"
$paths = @("${env:ProgramFiles(x86)}\Windows Kits\10")
if ($vs) { $paths += $vs.Path }
if ($bash) { $paths += (Split-Path (Split-Path $bash)) }
$sp_ok = $true
foreach ($p in $paths) {
    if ((Test-Path $p) -and $p.Contains(" ")) {
        $s = Short $p
        if ($s.Contains(" ")) { $sp_ok = $false; Miss "Khong co ten ngan 8.3 cho: $p" }
    }
}
if ($sp_ok) { Ok "Co ten ngan 8.3" } else {
    Info "Bat: (Admin) fsutil 8dot3name set C: 0  roi cai lai phan mem bao thieu o tren"
}

# ------------------------------------------------------------------ WSL + Ubuntu-24.04
Head "WSL + $Distro (LibreOffice dung de chay configure)"
function Wsl-Distros {
    $o = & wsl.exe -l -q 2>$null
    if ($LASTEXITCODE -ne 0) { return @() }
    $o -replace "`0", "" | ForEach-Object { $_.Trim() } | Where-Object { $_ }
}
$null = & wsl.exe --status 2>&1
$wslOk = ($LASTEXITCODE -eq 0) -or (@(Wsl-Distros).Count -gt 0)
if (-not $wslOk) {
    if ($CheckOnly) { Miss "WSL chua cai -- chay lai khong co -CheckOnly de tu cai" }
    else {
        Info "Cai WSL (Windows se hoi quyen Admin)..."
        Start-Process -Wait -Verb RunAs -FilePath wsl.exe -ArgumentList "--install --no-distribution"
        if (Test-Path "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Component Based Servicing\RebootPending") {
            Write-Host ""
            Write-Host "Da cai WSL. KHOI DONG LAI MAY roi chay lai script nay." -ForegroundColor Yellow
            exit 2
        }
        $null = & wsl.exe --status 2>&1
        $wslOk = ($LASTEXITCODE -eq 0)
        if (-not $wslOk) { Miss "Cai WSL chua xong -- khoi dong lai may roi chay lai" }
    }
}
function Wsl-Try([string[]]$a) {
    $o = (& wsl.exe @a 2>&1 | ForEach-Object { "$_" } | Out-String) -replace "`0", ""
    return [pscustomobject]@{ Rc = $LASTEXITCODE; Out = $o.Trim() }
}
function Distro-Version {
    # 0 = chua dang ky, 1 = WSL1, 2 = WSL2 (doc tu registry, khong can khoi dong distro)
    $k = Get-ChildItem "HKCU:\Software\Microsoft\Windows\CurrentVersion\Lxss" -ErrorAction SilentlyContinue |
         Where-Object { (Get-ItemProperty $_.PSPath -ErrorAction SilentlyContinue).DistributionName -eq $Distro } | Select-Object -First 1
    if (-not $k) { return 0 }
    # "Version" trong registry la phien ban he file (WSL1 cung = 2); WSL2 = co bit 0x8 (VM mode) trong "Flags"
    $f = (Get-ItemProperty $k.PSPath).Flags
    if ($f -band 8) { return 2 } else { return 1 }
}
function Can-Start { return (Wsl-Try @("-d", $Distro, "-u", "root", "--", "true")) }
function Register-Distro {
    $r = Wsl-Try @("--install", "--no-launch", "-d", $Distro)
    if ((Distro-Version) -eq 0) {
        # ban Store cu: distro chi dang ky khi chay launcher lan dau
        $launcher = Get-Command ubuntu2404.exe -ErrorAction SilentlyContinue
        if ($launcher) { & $launcher.Source install --root 2>&1 | Out-Null }
    }
    return $r
}
function Enable-Wsl1 {
    # WSL1 khong can ao hoa (Intel VT-x / AMD SVM); chi can thanh phan "Windows Subsystem for Linux"
    Info "Bat thanh phan Windows Subsystem for Linux (WSL1) -- Windows se hoi quyen Admin..."
    try {
        $p = Start-Process -Wait -PassThru -Verb RunAs -WindowStyle Hidden -FilePath dism.exe `
             -ArgumentList "/online /enable-feature /featurename:Microsoft-Windows-Subsystem-Linux /all /norestart"
        return $p.ExitCode   # 0 = da bat (hoac da co), 3010 = can khoi dong lai
    } catch { Warn "Khong bat duoc (UAC bi tu choi?)"; return -1 }
}
if ($wslOk) {
    $list = @(Wsl-Distros)
    $fresh = $false
    if ($list -notcontains $Distro) {
        if ($CheckOnly) { Miss "Chua co $Distro trong WSL -- chay lai khong co -CheckOnly de tu cai" }
        else { Info "Cai $Distro..."; $null = Register-Distro; $fresh = $true }
    }
    $t = Can-Start
    if ($t.Rc -ne 0 -and -not $CheckOnly) {
        $ver = Distro-Version
        Warn "$Distro khong khoi dong duoc$(if ($ver) { " (WSL$ver)" } else { ' (chua dang ky duoc)' }):"
        ($t.Out -split "`n" | Where-Object { $_.Trim() } | Select-Object -First 4) | ForEach-Object { Info "  $($_.Trim())" }
        # thuong do may chua bat ao hoa trong BIOS -> dung WSL1 (LibreOffice chi dung WSL de chay autogen/configure;
        # WSL1 doc file o C:\ con nhanh hon WSL2)
        Info "-> chuyen $Distro sang WSL1 (khong can bat ao hoa trong BIOS)"
        $rc = Enable-Wsl1
        if ($rc -eq 3010) {
            Write-Host ""
            Write-Host "Da bat WSL1. KHOI DONG LAI MAY roi chay lai script nay (cac phan da cai se khong cai lai)." -ForegroundColor Yellow
            exit 2
        }
        if ($ver -eq 2) {
            $c = Wsl-Try @("--set-version", $Distro, "1")
            if ($c.Rc -eq 0) { $ver = 1 }
            elseif ($fresh -or $ResetWsl) {
                Info "Go $Distro (vua cai, chua co du lieu) de cai lai dang WSL1..."
                $null = Wsl-Try @("--unregister", $Distro); $ver = 0
            } else { Warn "Khong chuyen sang WSL1 duoc: $(($c.Out -split "`n")[0])" }
        }
        if ($ver -eq 0) {
            # cai dang WSL1: tam dat mac dinh = 1, cai xong tra lai nhu cu
            $lx = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Lxss"
            $oldDef = (Get-ItemProperty $lx -Name DefaultVersion -ErrorAction SilentlyContinue).DefaultVersion
            $null = Wsl-Try @("--set-default-version", "1")
            Info "Cai $Distro dang WSL1..."
            $null = Register-Distro
            if ($oldDef -ne 1) { $null = Wsl-Try @("--set-default-version", "2") }
        }
        $t = Can-Start
    }
    if ($t.Rc -eq 0) {
        # user mac dinh: giu user anh da tao (neu co); distro moi (mac dinh root) -> tao user "ubuntu"
        $who = (& wsl.exe -d $Distro -- id -un 2>$null | Select-Object -Last 1)
        $pk = "for t in autoconf aclocal pkg-config gperf bison flex nasm zip python3; do command -v `$t >/dev/null || exit 1; done"
        $ready = ($who -and $who -ne "root") -and ((Wsl @("-d", $Distro, "-u", "root", "--", "bash", "-c", $pk)) -eq 0)
        if (-not $ready -and -not $CheckOnly) {
            Info "Chuan bi $Distro (goi build$(if ($who -eq 'root') { ' + user ubuntu' }))..."
            $sa = @("-d", $Distro, "-u", "root", "--cd", "$Work\9office", "--", "bash", "scripts/setup_wsl.sh")
            if ($who -eq "root" -or -not $who) { $sa += "--make-user" }
            $rc = Wsl $sa
            & wsl.exe --terminate $Distro | Out-Null
            $who = (& wsl.exe -d $Distro -- id -un 2>$null | Select-Object -Last 1)
            $ready = ($rc -eq 0) -and $who -and ($who -ne "root")
        }
        if ($ready) { Ok "$Distro san sang (WSL$(Distro-Version), user $who)" }
        elseif ($who -eq "root") { Miss "$Distro dang chay bang root -- can user thuong (chay lai khong co -CheckOnly)" }
        else { Miss "$Distro chua du goi build (chay lai khong co -CheckOnly)" }
    } elseif ($list -contains $Distro -or -not $CheckOnly) {
        Miss "Khong khoi dong duoc $Distro (WSL$(Distro-Version)): $((($t.Out -split "`n") | Where-Object { $_.Trim() } | Select-Object -First 1))"
        if ((Distro-Version) -eq 2 -and -not $ResetWsl) {
            Info "Neu $Distro chi dung de build 9Office: chay lai voi -ResetWsl (go va cai lai $Distro dang WSL1,"
            Info "MAT du lieu ben trong $Distro). Hoac bat Virtualization (Intel VT-x / AMD SVM) trong BIOS."
        } else {
            Info "Mo PowerShell gui ket qua 2 lenh nay: wsl --status  va  wsl -l -v"
        }
    }
}

# ------------------------------------------------------------------ cong cu build (tai vao $Work\tools, khong can Admin)
Head "Cong cu build (make, jom, pkgconf, Strawberry Perl portable)"
$bin = "$Work\tools\bin"
$spp = "$Work\tools\spp"
$tools = @(
    @{ n = "make 4.2.1 (msvc)"; f = "$bin\make.exe"; u = "https://dev-www.libreoffice.org/bin/cygwin/make-4.2.1-msvc.exe"; s = "146d6f2b0ea57647b11b506a95048a7be73232e1feeeccbc1013651f992423d8" },
    @{ n = "pkgconf 2.4.3"; f = "$bin\pkgconf-2.4.3.exe"; u = "https://dev-www.libreoffice.org/extern/pkgconf-2.4.3.exe"; s = "791cd6dbc56f7268fbf9c4652d6634b0f5c59687ab4e504565e58245952edd41" }
)
foreach ($t in $tools) {
    if (Test-Path $t.f) { Ok $t.n }
    elseif ($CheckOnly) { Miss "$($t.n) (se tu tai)" }
    else { try { Download $t.u $t.f $t.s; Ok $t.n } catch { Miss "$($t.n): $_" } }
}
if (Test-Path "$bin\jom.exe") { Ok "jom 1.1.4" }
elseif ($CheckOnly) { Miss "jom (se tu tai)" }
else {
    try {
        $z = "$Work\downloads\jom_1_1_4.zip"
        Download "https://download.qt.io/official_releases/jom/jom_1_1_4.zip" $z "d533c1ef49214229681e90196ed2094691e8c4a0a0bef0b2c901debcb562682b"
        Expand-Archive -Force $z "$Work\downloads\jom" -ErrorAction Stop
        Copy-Item "$Work\downloads\jom\jom.exe" "$bin\jom.exe" -ErrorAction Stop
        Ok "jom 1.1.4"
    } catch { Warn "jom khong tai duoc (khong bat buoc): $_" }
}
if (Test-Path "$spp\perl\bin\perl.exe") { Ok "Strawberry Perl portable 5.40" }
elseif ($CheckOnly) { Miss "Strawberry Perl portable (se tu tai)" }
else {
    try {
        $z = "$Work\downloads\strawberry-perl-5.40.0.1-64bit-portable.zip"
        Download "https://github.com/StrawberryPerl/Perl-Dist-Strawberry/releases/download/SP_54001_64bit_UCRT/strawberry-perl-5.40.0.1-64bit-portable.zip" $z "754f3e2a8e473dc68d1540c7802fb166a025f35ef18960c4564a31f8b5933907"
        Info "giai nen Strawberry Perl..."
        Expand-Archive -Force $z $spp -ErrorAction Stop
        Ok "Strawberry Perl portable 5.40"
    } catch { Miss "Strawberry Perl portable: $_" }
}
if (Test-Path "$spp\perl\bin\perl.exe") {
    $oldPath = $env:Path
    $env:Path = "$spp\perl\site\bin;$spp\perl\bin;$spp\c\bin;$env:Path"
    & "$spp\perl\bin\perl.exe" -MFont::TTF::Font -e 1 2>$null
    if ($LASTEXITCODE -ne 0 -and -not $CheckOnly) {
        Info "cai module Perl Font::TTF (dung cho dong goi MSI)..."
        $cpanm = "$spp\perl\bin\cpanm.bat"
        if (Test-Path $cpanm) { & $cpanm --notest Font::TTF } else { & "$spp\perl\bin\perl.exe" "$spp\perl\bin\cpanm" --notest Font::TTF }
        & "$spp\perl\bin\perl.exe" -MFont::TTF::Font -e 1 2>$null
    }
    if ($LASTEXITCODE -eq 0) { Ok "Perl Font::TTF" } else { Miss "Perl Font::TTF (cpanm Font::TTF that bai -- kiem tra mang)" }
    $env:Path = $oldPath
}

# ------------------------------------------------------------------ Inno Setup (tuy chon, de dong goi 9Office_Setup.exe)
Head "Inno Setup (khong bat buoc - de tao 9Office_Setup.exe; khong co thi van co file .msi)"
$iscc = ""
$cands = @()
if ($InnoDir) { $cands += $InnoDir.TrimEnd('\') }
foreach ($n in "Inno Setup 7_is1", "Inno Setup 6_is1") {
    foreach ($root in "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall",
                      "HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall",
                      "HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall") {
        $r = Get-ItemProperty "$root\$n" -ErrorAction SilentlyContinue
        if ($r -and $r.'Inno Setup: App Path') { $cands += "$($r.'Inno Setup: App Path')".TrimEnd('\') }
    }
}
$cands += "$env:ProgramFiles\Inno Setup 7", "${env:ProgramFiles(x86)}\Inno Setup 7", "$env:LOCALAPPDATA\Programs\Inno Setup 7",
          "${env:ProgramFiles(x86)}\Inno Setup 6", "$env:ProgramFiles\Inno Setup 6", "$env:LOCALAPPDATA\Programs\Inno Setup 6"
foreach ($c in $cands) { if ($c -and (Test-Path "$c\ISCC.exe")) { $iscc = "$c\ISCC.exe"; break } }
if ($iscc) { Ok "ISCC: $iscc" } else { Warn "Khong thay Inno Setup -> chi tao file .msi" }

# ------------------------------------------------------------------ Windows Defender
# configure cua LibreOffice ghi thu file mau EICAR (chuoi thu nghiem vo hai, khong phai virus) vao thu muc build;
# neu trinh diet virus xoa no thi configure dung va bat loai tru thu muc build.
Head "Windows Defender (LibreOffice bat buoc loai tru thu muc build)"
$mp = $null
try { $mp = Get-MpComputerStatus -ErrorAction Stop } catch { }
$mark = "$Work\logs\defender-excluded.txt"
if (-not $mp -or -not $mp.RealTimeProtectionEnabled) {
    Ok "Windows Defender khong quet thoi gian thuc -> khong can loai tru"
    Info "Neu may dung trinh diet virus khac (Kaspersky, BKAV, ESET...) thi phai loai tru $Work trong do."
}
elseif ((Test-Path $mark) -and ((Get-Content $mark -Raw).Trim() -eq $Work)) { Ok "Da loai tru $Work" }
elseif ($CheckOnly) { Miss "Chua loai tru $Work khoi Windows Defender (chay lai khong co -CheckOnly de tu them)" }
else {
    Info "Them $Work vao danh sach loai tru cua Windows Defender -- Windows se hoi quyen Admin..."
    $cmd = "Add-MpPreference -ExclusionPath '$Work'; if (@((Get-MpPreference).ExclusionPath) -contains '$Work') { exit 0 } else { exit 1 }"
    $okEx = $false
    try {
        $p = Start-Process -Wait -PassThru -Verb RunAs -WindowStyle Hidden -FilePath powershell.exe `
             -ArgumentList "-NoProfile -ExecutionPolicy Bypass -Command `"$cmd`""
        $okEx = ($p.ExitCode -eq 0)
    } catch { Warn "Khong chay duoc voi quyen Admin (UAC bi tu choi?)" }
    if ($okEx) {
        New-Item -ItemType Directory -Force -Path (Split-Path $mark) | Out-Null
        Set-Content -Path $mark -Value $Work
        Ok "Da loai tru $Work (build cung nhanh hon nhieu)"
    } else {
        Miss "Chua them duoc loai tru cho $Work (co the do chinh sach cong ty / Tamper Protection)"
        Info "Them tay: Windows Security > Virus & threat protection > Manage settings > Exclusions >"
        Info "Add or remove exclusions > Add an exclusion > Folder > chon $Work. Xong chay lai script."
    }
}

# ------------------------------------------------------------------ tong ket
Write-Host ""
if ($script:bad -gt 0) {
    Write-Host "Con $($script:bad) muc [THIEU] o tren." -ForegroundColor Red
    if ($CheckOnly) { Write-Host "Chay lai KHONG co -CheckOnly de script tu cai cac muc co the cai tu dong." }
    exit 1
}
Write-Host "Moi thu da san sang." -ForegroundColor Green
if ($CheckOnly) { exit 0 }

# ------------------------------------------------------------------ build (Git Bash)
Write-Host ""
Write-Host "Bat dau build. Lan dau mat 3-8 gio (tuy may). Giu may khong ngu; tat/bat lai thi chay lai lenh, build se lam tiep." -ForegroundColor Cyan
if (-not ("W.P" -as [type])) { Add-Type -Namespace W -Name P -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint f);' }
[void][W.P]::SetThreadExecutionState([uint32]2147483649)   # ES_CONTINUOUS | ES_SYSTEM_REQUIRED: khong cho may ngu khi dang build
$env:ISCC = $iscc
$stepList = (($Steps -join ",") -replace "\s+", "")   # -Steps a,b,c (PowerShell gui vao dang mang)
$buildSh = "/" + $Work.Substring(0, 1).ToLower() + ($Work.Substring(2) -replace '\\', '/') + "/9office/scripts/build.sh"
& $bash -lc "bash '$buildSh' '$Work' '$stepList'"
$rc = $LASTEXITCODE
[void][W.P]::SetThreadExecutionState([uint32]2147483648)
if ($rc -ne 0) { Write-Host "Build dung lai (ma $rc). Xem thong bao [LOI] o tren." -ForegroundColor Red; exit $rc }

New-Item -ItemType Directory -Force -Path "$Repo\dist" | Out-Null
Get-ChildItem "$Work\dist" -File | Where-Object { $_.Extension -in ".msi", ".exe" } | ForEach-Object {
    Copy-Item $_.FullName "$Repo\dist\" -Force
    Write-Host "  -> $Repo\dist\$($_.Name)" -ForegroundColor Green
}
Write-Host "XONG." -ForegroundColor Green
