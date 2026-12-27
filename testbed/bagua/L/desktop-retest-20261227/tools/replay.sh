#!/bin/bash
# Use from desktop-retest-20261227. All writes go to a fresh scratch directory.
set -eu
here="$(pwd)"
export DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer
prod=/Users/iamxp/Library/Developer/Xcode/DerivedData/EPANET3Xcode-djmlftinmuldxsevlnxozncjvymv/Build/Products/Debug
work=$(mktemp -d /private/tmp/L-model.XXXXXX)
echo "$work"
cp tools/{Audit.in,extra.py,isolate.sh,generate.sh,compile.sh,rerun.sh} "$work/"
cp ../full-20261220/stages/high-empty.enp "$work/blank.enp"
cp ../zones-v1/data/{pressure,dma}.csv "$work/"
cp -R ../desktop-v1/data "$work/"
cp -R "$prod/EPANET3App_EPANET3AppUI.bundle" "$work/"
unzip -q ../L-high-15000.zip -d "$work/high"
unzip -q ../L-low-6000.zip -d "$work/low"
cd "$work"
export CLANG_MODULE_CACHE_PATH="$work/cache" SWIFT_MODULE_CACHE_PATH="$work/cache"
sh generate.sh
bash rerun.sh
python3 -B extra.py
sh compile.sh Extra
for form in L1 L2;do ./Extra "extra-$form" "$form/custom" dry repeat > "extra-$form.log" 2>&1;done
bash isolate.sh
sed 's/ where \["CONTROLS","STATUS","REPORT"\].contains(item.section)//' Audit.swift > Detail.swift
sh compile.sh Detail
./Detail inspect1 L2/high-15000 twice repeat > detail.log 2>&1
mkdir ui-L2-high ui-L1-high live
cp blank.enp live/network.enp
cp recheck/L2-high/network.enp* ui-L2-high/
for ext in enp enp-ts; do cp "recheck/L1-high/first.$ext" "ui-L1-high/network.$ext"; done
echo "Desktop UI steps still required. See $here/README.md"
cp "$here"/tools/{rounds.in,rounds.sh,clean.sh} .
bash rounds.sh "$here/../desktop-retest-20261221"
bash clean.sh
mkdir ui-L1-low
for ext in enp enp-ts;do cp "recheck/L1-low/first.$ext" "ui-L1-low/network.$ext";done
cp "$here"/{check.py,compare.py,verify_be.py} .
