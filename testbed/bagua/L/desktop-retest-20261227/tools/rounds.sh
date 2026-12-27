set -eu
old="$1"
sed '/ static func run() async throws {/,$d' Audit.swift > Rounds.swift
cat rounds.in >> Rounds.swift
sed -n '/^extension AppState/,$p' Audit.swift >> Rounds.swift
sh compile.sh Rounds
for grade in high-15000 low-6000; do
 for form in L1 L2; do
 key="$form-${grade%-*}"
 dir="old-$key"
 mkdir "$dir"
 src=first
 if [ "$form" = L2 ];then src=network;fi
 for ext in enp enp-ts; do cp "$old/recheck/$key/$src.$ext" "$dir/network.$ext";done
 ./Rounds "$dir" "$form/$grade" > "$dir.log" 2>&1
 done
done
