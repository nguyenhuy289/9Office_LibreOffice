#!/usr/bin/env bash
# Chay BEN TRONG WSL Ubuntu-24.04 voi quyen root (build-windows.ps1 tu goi):
#   wsl -d Ubuntu-24.04 -u root -- bash scripts/setup_wsl.sh [--make-user]
# --make-user: distro moi (mac dinh dang nhap root) -> tao user thuong "ubuntu" va dat lam mac dinh.
# Neu anh da co user rieng trong distro thi giu nguyen, khong dung --make-user.
# LibreOffice chi dung WSL de chay autogen/configure va vai cong cu (flex, gperf, nasm).
# Danh sach goi theo .config/user_steps.winget trong ma nguon LibreOffice.
set -e
USER_NAME=ubuntu

if [ "${1:-}" = "--make-user" ]; then
if ! id "$USER_NAME" >/dev/null 2>&1; then
    echo "[WSL] Tao user $USER_NAME"
    useradd -m -s /bin/bash -G sudo "$USER_NAME"
    echo "$USER_NAME:$USER_NAME" | chpasswd
fi

if ! grep -qs "^default=$USER_NAME" /etc/wsl.conf; then
    echo "[WSL] Dat user mac dinh = $USER_NAME (/etc/wsl.conf)"
    {
        echo ""
        echo "[user]"
        echo "default=$USER_NAME"
    } >> /etc/wsl.conf
fi
fi

PKGS="pkg-config automake autoconf make gperf bison nasm flex zip unzip gettext perl python3 git"
missing=""
for p in $PKGS; do
    dpkg -s "$p" >/dev/null 2>&1 || missing="$missing $p"
done
if [ -n "$missing" ]; then
    echo "[WSL] Cai goi:$missing"
    export DEBIAN_FRONTEND=noninteractive
    apt-get update -q
    apt-get install -y -q $missing
fi

for t in autoconf aclocal pkg-config gperf bison flex nasm zip python3 wslpath; do
    command -v "$t" >/dev/null 2>&1 || { echo "[WSL] THIEU lenh: $t"; exit 1; }
done
echo "[WSL] OK"
