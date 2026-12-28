#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
case_dir=$(realpath "$1")
name="$2"
[[ "$name" =~ ^[0-9a-zA-Z_-]+$ ]]
result=$(realpath -m "$3")
mkdir -p "$result"
s="$case_dir/src/S10_sdk_deploy"
cd "$s"
libs="$s/third_party/onnxruntime/x86/lib"
flags=(-std=c++17 -O3 -DNDEBUG -fPIC -w -Iinclude/types -Iinclude/utils -Irun_policy -Ithird_party/eigen -Ithird_party/onnxruntime/x86/include)
extras=()
if [ -f run_policy/policy_gains.cpp ];then extras+=(run_policy/policy_gains.cpp);fi
if [ -f run_policy/inference.cpp ];then extras+=(run_policy/inference.cpp);fi
time g++ "${flags[@]}" "$here/probe.cpp" "${extras[@]}" -L"$libs" -Wl,-rpath,"$libs" -lonnxruntime -o "$result/$name"
"$result/$name" "$s/policy/policy.onnx" "$4" "$result/$name.bin" | tee "$result/$name.txt"
sha256sum "$result/$name.bin" "$s/policy/policy.onnx"
