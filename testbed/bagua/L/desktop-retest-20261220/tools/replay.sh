#!/bin/bash
# Use from desktop-retest-20261220. All writes go to a fresh scratch directory.
set -eu
here="$(pwd)"
export DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer
prod=/Users/iamxp/Library/Developer/Xcode/DerivedData/EPANET3Xcode-djmlftinmuldxsevlnxozncjvymv/Build/Products/Debug
work=$(mktemp -d /private/tmp/L-model.XXXXXX)
echo "$work"
cp tools/{Audit.in,trace.in,generate.sh,compile.sh,rerun.sh} "$work/"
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
cp trace.in Audit.in
sh generate.sh
for f in L2/low-6000 L2/high-15000 L1/high-15000;do
 n=${f%/*}-${f#*/}
 ./Audit "more/$n" "$f" dry > "$n.txt" 2>&1
done
echo "Desktop UI re-export of each network.enp required. See $here/README.md"
