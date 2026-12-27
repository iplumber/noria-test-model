set -u
mkdir recheck
for form in L1 L2 L3; do for grade in low-6000 high-15000; do
 key=$form-${grade%-*}
 ./Audit recheck/$key "$form/$grade" twice repeat > recheck/$key.log 2>&1
 echo "$key $?"
 grep -E 'FAIL|CALC|END|RUNTIME' recheck/$key.log|cut -c1-138
done;done
for n in simple-line simple-point point-pump;do
 opt=dry
 if [[ "$n" == 'point-pump' ]];then opt=shp;fi
 ./Audit recheck/$n probes/$n "$opt" > recheck/$n.log 2>&1
done
./Audit recheck/convert probes/simple-line dry prefer > recheck/convert.log 2>&1
./Audit recheck/prefer L2/high-15000 prefer shp > recheck/prefer.log 2>&1
./Audit recheck/overwrite L2/high-15000 twice repeat > recheck/overwrite.log 2>&1
