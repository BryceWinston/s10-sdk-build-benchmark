#!/usr/bin/env bash
# Re-run policy inference only. This script never starts the robot controller.
set -eo pipefail
here=$(cd "$(dirname "$0")" && pwd)
ref=$(realpath "$1")
opt=$(realpath "$2")
pair=$(realpath "$3")
out=$(realpath -m "$4")
test ! -e "$out"
mkdir -p "$out"
python3 "$here/check_patch.py" "$opt" --verify
python3 "$here/generated_check.py" "$pair/B-1-ref/case" "$pair/B-1-opt/case"
for mode in ref opt;do
    if [ "$mode" = ref ];then src="$ref";else src="$opt";fi
    bash "$here/probe.sh" "$src" "base-$mode" "$out" default
    bash "$here/probe.sh" "$pair/B-1-$mode/case" "edit-$mode" "$out" edited
done
test "$(stat -c %s "$out/base-ref.bin")" = 52800
test "$(stat -c %s "$out/edit-ref.bin")" = 52800
cmp "$out/base-ref.bin" "$out/base-opt.bin"
cmp "$out/edit-ref.bin" "$out/edit-opt.bin"
if cmp -s "$out/base-ref.bin" "$out/edit-ref.bin";then
    echo 'Edit had no effect' >&2;exit 1
fi
echo 'PASS equal default and edited pairs. Gains change the policy trace.'
