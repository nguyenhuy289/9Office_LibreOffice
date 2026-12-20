#!/usr/bin/env bash
# Build 9Office tu ma nguon LibreOffice tren Windows.
# Chay trong Git Bash; build-windows.ps1 da kiem tra/cai du cong cu roi moi goi file nay:
#   bash scripts/build.sh <WORK (vd C:\9office-lo)> <buoc: fetch,brand,configure,make,package | all>
#
# Cach build theo dung huong dan chinh thuc cua LibreOffice (.config/*.winget trong ma nguon):
#   Visual Studio 2022 + Git Bash + WSL Ubuntu lam "helper" cho autogen/configure,
#   make-4.2.1-msvc, pkgconf-2.4.3, Strawberry Perl portable.
set -uo pipefail

WORK_WIN="${1:?thieu duong dan WORK}"
STEPS="${2:-all}"
STEPS="$(echo "$STEPS" | tr ' ;' ',,')"
WORK="$(cygpath -u "$WORK_WIN")"
WORK_M="$(cygpath -m "$WORK_WIN")"          # C:/9office-lo
REPO="$WORK/9office"
CORE="$WORK/core"
DIST="$WORK/dist"
LOGS="$WORK/logs"
CFG="$REPO/branding/branding.json"
DISTRO="Ubuntu-24.04"
mkdir -p "$DIST" "$LOGS" "$WORK/externaltar"
LOG="$LOGS/build-$(date +%Y%m%d-%H%M%S).log"

cfg() {
    perl -MJSON::PP -e 'local $/; open my $f, "<", $ARGV[0] or die "$!"; my $j = decode_json(<$f>);
        my $v = $j; $v = $v->{$_} for split /\./, $ARGV[1]; print $v' "$CFG" "$1"
}
TAG="$(cfg libreoffice.tag)"
VER="$(cfg libreoffice.version)"
GITBASE="$(cfg libreoffice.git_base)"
PRODUCT="$(cfg product.name)"
VENDOR="$(cfg product.vendor)"
UILANGS="$(cfg libreoffice.ui_langs)"
SETUPNAME="$(cfg product.installer_name)"

# PATH sach: chi cong cu build + cac thu muc cua Git for Windows + Windows. Tranh dung nham
# perl/python/make/pkg-config khac dang co tren may (Strawberry Perl he thong, Python 3.14, Cygwin...).
GIT_EXE="$(command -v git || true)"
newpath="$WORK/tools/bin"
IFS=: read -ra _parts <<< "$PATH"
for p in "${_parts[@]}"; do
    case "$p" in
        /usr/*|/bin|/mingw*|/clang*|/ucrt*|/cmd|/[a-zA-Z]/[Ww][Ii][Nn][Dd][Oo][Ww][Ss]*) newpath="$newpath:$p" ;;
        *) [ -f "$p/wsl.exe" ] && newpath="$newpath:$p" ;;   # vd C:\Program Files\WSL
    esac
done
[ -n "$GIT_EXE" ] && case ":$newpath:" in *":$(dirname "$GIT_EXE"):"*) ;; *) newpath="$newpath:$(dirname "$GIT_EXE")" ;; esac
# make-4.2.1-msvc la chuong trinh 32-bit: Windows (WOW64) giau C:\Windows\System32\wsl.exe voi no, nen
# $(shell wsl.exe ...) trong Makefile cua LibreOffice bao "CreateProcess ... failed". Phai co trong PATH mot
# thu muc chua wsl.exe ma chuong trinh 32-bit nhin thay: C:\Program Files\WSL (WSL ban moi) hoac Sysnative.
WINDIR_U="$(cygpath -u "${SYSTEMROOT:-C:\Windows}")"
WSLDIR=""
for d in "/c/Program Files/WSL" "$(cygpath -u "${ProgramW6432:-C:\Program Files}")/WSL"; do
    [ -f "$d/wsl.exe" ] && { WSLDIR="$d"; break; }
done
if [ -n "$WSLDIR" ]; then
    case ":$newpath:" in *":$WSLDIR:"*) ;; *) newpath="$newpath:$WSLDIR" ;; esac
else
    newpath="$newpath:$WINDIR_U/Sysnative"
fi
export PATH="$newpath"
# git: khong doi xuong dong (CRLF lam hong script), cho phep duong dan dai
export GIT_CONFIG_COUNT=2 GIT_CONFIG_KEY_0=core.autocrlf GIT_CONFIG_VALUE_0=false \
       GIT_CONFIG_KEY_1=core.longpaths GIT_CONFIG_VALUE_1=true

say()  { echo "== [$(date +%H:%M:%S)] $*" | tee -a "$LOG"; }
die()  { echo "[LOI] $*" | tee -a "$LOG"; echo "Nhat ky: $(cygpath -w "$LOG")"; exit 1; }
want() { [ "$STEPS" = "all" ] || [[ ",$STEPS," == *",$1,"* ]]; }
run()  { "$@" 2>&1 | tee -a "$LOG"; return "${PIPESTATUS[0]}"; }

say "9Office $VER  |  WORK=$WORK_M  |  buoc: $STEPS"
echo "git: ${GIT_EXE:-KHONG THAY}  |  $(git --version 2>/dev/null)" | tee -a "$LOG"
echo "PATH: $PATH" >> "$LOG"
case ":$PATH:" in
    *mingw64*|*ucrt64*|*clangarm64*) ;;
    *) echo "[!] PATH khong co thu muc mingw64/ucrt64 cua Git for Windows -- configure cua LibreOffice can no de nhan che do WSL helper" | tee -a "$LOG" ;;
esac

# ------------------------------------------------------------------ 1. lay ma nguon
if want fetch; then
    say "1/5 Lay ma nguon LibreOffice $TAG"
    if [ ! -d "$CORE/.git" ]; then
        run git clone --depth 1 --branch "$TAG" "$GITBASE/core.git" "$CORE" || die "clone core that bai (mang?) -- chay lai lenh la duoc"
    fi
    cur="$(git -C "$CORE" describe --tags --exact-match 2>/dev/null || true)"
    if [ "$cur" != "$TAG" ]; then
        say "core dang o '${cur:-?}', chuyen sang $TAG"
        run git -C "$CORE" fetch --depth 1 origin tag "$TAG" || die "fetch $TAG that bai"
        run git -C "$CORE" checkout -f "$TAG" || die "checkout $TAG that bai"
    fi
    git -C "$CORE" config core.autocrlf false
    git -C "$CORE" config core.longpaths true
    # translations: giao dien tieng Viet; dictionaries: tu dien chinh ta (co vi_VN)
    run git -C "$CORE" submodule update --init --depth 1 --progress translations dictionaries \
        || die "tai submodule translations/dictionaries that bai -- chay lai lenh la duoc"
fi

# ------------------------------------------------------------------ 2. thuong hieu + mac dinh
if want brand; then
    say "2/5 Ap thuong hieu 9Office"
    rm -rf "$WORK/brand" && cp -r "$REPO/branding/brand" "$WORK/brand"
    # ban dich tieng Viet bo sung (neu co)
    if ! ( cd "$REPO" && run wsl.exe -d "$DISTRO" -- python3 scripts/merge_po.py --src ../core ); then
        die "gop ban dich tieng Viet that bai"
    fi
    # LibreOffice khong tu dich lai file .mo khi .po doi (MoTarget khong phu thuoc .po) -> neu ban dich
    # moi hon lan build truoc thi xoa .mo tieng Viet cu de make dich lai (vai giay), roi dong goi lai.
    mo_dir="$CORE/workdir/MoTarget"
    newest_mo="$(ls -t "$mo_dir"/*"$UILANGS".mo 2>/dev/null | head -n 1)"
    if [ -n "$newest_mo" ] && [ -n "$(find "$CORE/translations/source/$UILANGS" -name '*.po' -newer "$newest_mo" -print -quit)" ]; then
        rm -f "$mo_dir"/*"$UILANGS".mo
        say "Ban dich da thay doi -> se dich lai cac file .mo tieng Viet khi make"
    fi
    # apply_branding.py luon sua tu ban goc trong git (khong sua chong), chi ghi file thuc su thay doi
    ( cd "$REPO" && run wsl.exe -d "$DISTRO" -- python3 scripts/apply_branding.py --src ../core ) \
        || die "khong ap duoc thuong hieu (xem dong [LOI] o tren)"
fi

# ------------------------------------------------------------------ 3. configure
if want configure; then
    say "3/5 Cau hinh (autogen.sh chay trong WSL)"
    # --with-branding phai la duong dan dang WSL (/mnt/c/...) vi configure kiem tra no ben trong WSL
    drive="$(echo "${WORK_M:0:1}" | tr 'A-Z' 'a-z')"
    BRAND_WSL="/mnt/$drive${WORK_M:2}/brand"
    cat > "$CORE/autogen.input.new" <<EOF
# Sinh tu dong boi 9Office/scripts/build.sh -- dung sua tay
--host=x86_64-pc-cygwin
--with-visual-studio=2022
--disable-ccache
--enable-python=fully-internal
--without-lxml
--disable-online-update
--with-external-tar=$WORK_M/externaltar
--with-strawberry-perl-portable=$WORK_M/tools/spp
PKG_CONFIG=$WORK_M/tools/bin/pkgconf-2.4.3.exe
--with-wsl-command=wsl.exe -d $DISTRO
--without-java
--without-junit
--without-doxygen
--disable-odk
--without-dotnet
--without-help
--without-helppack-integration
--with-myspell-dicts
--with-lang=$UILANGS
--with-theme=colibre colibre_dark colibre_svg colibre_dark_svg
--with-package-format=msi
--enable-release-build
--with-product-name=$PRODUCT
--with-vendor=$VENDOR
--with-branding=$BRAND_WSL
EOF
    # chi ghi khi noi dung doi: neu autogen.input moi hon config_host.mk thi Makefile cua LibreOffice tu configure lai
    if cmp -s "$CORE/autogen.input.new" "$CORE/autogen.input"; then rm -f "$CORE/autogen.input.new"
    else mv -f "$CORE/autogen.input.new" "$CORE/autogen.input"; fi
    # PATH luc configure duoc ghi cung vao config_host.mk -> PATH doi thi phai configure lai
    stamp="$(cat "$CORE/autogen.input"; echo "PATH=$PATH")"
    if [ -f "$CORE/config_host.mk" ] && [ "$stamp" = "$(cat "$LOGS/autogen.input.last" 2>/dev/null)" ]; then
        say "autogen.input va PATH khong doi, bo qua configure"
    else
        ( cd "$CORE" && run wsl.exe -d "$DISTRO" ./autogen.sh ) || die "configure that bai -- xem cac dong 'configure: error' o tren"
        printf '%s\n' "$stamp" > "$LOGS/autogen.input.last"
    fi
fi

# thu nhanh (vai giay) truoc khi build nhieu gio: make 32-bit, voi PATH trong config_host.mk,
# co goi duoc "wsl.exe -d $DISTRO" bang $(shell ...) nhu Makefile cua LibreOffice khong
wsl_make_test() {
    local t="$LOGS/wsltest" wt
    mkdir -p "$t"
    { grep '^export PATH=' "$CORE/config_host.mk"; printf 'all:\n\t@$(MAKE) -s -f inner.mk\n'; } > "$t/outer.mk"
    printf 'X := $(shell wsl.exe -d %s wslpath -u C:/)\nall:\n\t@echo WSLTEST=[$(X)]\n' "$DISTRO" > "$t/inner.mk"
    wt="$(cd "$t" && make -s -f outer.mk 2>&1)"
    case "$wt" in
        *"WSLTEST=[/mnt/c"*) say "make goi duoc wsl.exe: OK" ;;
        *) echo "$wt" | tail -n 5 | tee -a "$LOG"
           die "make (32-bit) khong goi duoc wsl.exe. Chay lai ca lenh (khong -Steps) de configure lai voi PATH moi; van loi thi gui nhat ky" ;;
    esac
}

if want maketest; then
    [ -f "$CORE/config_host.mk" ] || die "chua configure"
    wsl_make_test
fi

# ------------------------------------------------------------------ 4. make
if want make; then
    say "4/5 Bien dich (lau: 3-8 gio tuy may; ngat giua chung thi chay lai se lam tiep)"
    [ -f "$CORE/config_host.mk" ] || die "chua configure"
    wsl_make_test
    ( cd "$CORE" && run make ) || {
        echo
        echo "---- 40 dong cuoi ----"; tail -n 40 "$LOG"
        die "make that bai. Gui file nhat ky cho nguoi ho tro; sua xong chi can chay lai (khong build lai tu dau)"
    }
fi

# ------------------------------------------------------------------ 5. dong goi
if want package; then
    say "5/5 Lay bo cai"
    msi="$(ls -t "$CORE"/workdir/installation/"$PRODUCT"/msi/install/*/*.msi 2>/dev/null | head -n 1)"
    [ -n "$msi" ] || die "khong thay file .msi trong workdir/installation/$PRODUCT/msi/install"
    out_msi="$DIST/${PRODUCT}_${VER}_x64.msi"
    cp -f "$msi" "$out_msi"
    say "MSI: $(cygpath -w "$out_msi")"
    if [ -n "${ISCC:-}" ] && [ -f "$(cygpath -u "$ISCC")" ]; then
        iscc_u="$(cygpath -u "$ISCC")"
        export MSYS_NO_PATHCONV=1   # khong de Git Bash doi "/DMsiFile=..." thanh duong dan
        run "$iscc_u" /Q \
            "/DMsiFile=$(cygpath -w "$out_msi")" "/DAppVersion=$VER" "/DAppName=$PRODUCT" \
            "/DOutName=$SETUPNAME" "/DUiLangs=en_US,$UILANGS" \
            "/O$(cygpath -w "$DIST")" "$(cygpath -w "$REPO/installer/9Office_Setup.iss")" \
            && say "EXE: $(cygpath -w "$DIST/$SETUPNAME.exe")" \
            || say "[!] Inno Setup dong goi exe that bai -- van dung file .msi o tren binh thuong"
        unset MSYS_NO_PATHCONV
    else
        say "Khong co Inno Setup -> chi co file .msi (cai binh thuong bang cach bam dup)"
    fi
fi
say "XONG"
