set -eu
./Audit single-L1 L1/high-15000 dry > single-L1.log 2>&1
mkdir -p data/L2/notation notation
sed 's/^ACCURACY 0.00001$/ACCURACY 1e-05/' data/L2/high-15000/runtime.inc > data/L2/notation/runtime.inc
cp recheck/L2-high/first.enp notation/network.enp
cp recheck/L2-high/first.enp-ts notation/network.enp-ts
./Extra notation L2/notation resume dry > notation.log 2>&1
