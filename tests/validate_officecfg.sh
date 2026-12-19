#!/usr/bin/env bash
# Kiem tra cau hinh officecfg sau khi ap thuong hieu, bang dung cac buoc XSLT ma
# LibreOffice chay luc build (solenv/gbuild/Configuration.mk):
#   schema_val.xsl + schema_trim.xsl cho moi .xcs, data_val.xsl + alllang.xsl cho cac .xcu bi sua.
# Bat loi gia tri mac dinh sai kieu / ngoai danh sach cho phep truoc khi build that.
#   bash tests/validate_officecfg.sh <thu-muc-core>
set -u
SRC="$(cd "${1:?thu muc core}" && pwd)"
cd "$SRC"
W="$(mktemp -d)"
R=officecfg/registry/schema
D=officecfg/registry/data
fails=0
for x in $(cd $R && find . -name "*.xcs" | sed 's#^\./##' | sort); do
    comp=$(echo "${x%.xcs}" | tr / .)
    if ! xsltproc --nonet --noout --stringparam componentName "$comp" --stringparam root "$SRC/$R/" \
            --stringparam schemaRoot "$SRC/$R" officecfg/util/schema_val.xsl "$R/$x" 2>"$W/err"; then
        echo "[LOI] schema $x"; head -5 "$W/err"; fails=$((fails + 1))
    fi
    mkdir -p "$W/$(dirname "$x")"
    xsltproc --nonet -o "$W/$x" --stringparam LIBO_SHARE_FOLDER share --stringparam LIBO_SHARE_HELP_FOLDER help \
        officecfg/util/schema_trim.xsl "$R/$x" 2>/dev/null
done
files="$(git status --porcelain -- "$D" | awk '{print $2}' | grep '\.xcu$' | sed "s#^$D/##")"
for x in $files; do
    for xsl in data_val alllang; do
        extra=""
        [ $xsl = data_val ] && extra="--noout" || extra="-o $W/out.xcu --stringparam LIBO_SHARE_FOLDER share --stringparam LIBO_SHARE_HELP_FOLDER help"
        if ! xsltproc --nonet $extra --stringparam xcs "$W/${x%.xcu}.xcs" --stringparam schemaRoot "$SRC/$R" \
                --path officecfg/registry officecfg/util/$xsl.xsl "$D/$x" 2>"$W/err" || [ -s "$W/err" ]; then
            echo "[LOI] $xsl $x"; head -5 "$W/err"; fails=$((fails + 1))
        fi
    done
done
rm -rf "$W"
echo "officecfg: $(echo $files | wc -w) file du lieu da sua, $fails loi"
[ $fails -eq 0 ]
