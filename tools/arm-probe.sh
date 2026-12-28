#!/usr/bin/env bash
set -eo pipefail
ulimit -c 0
source /work/cross-path.sh
out=/work/aarch64-13
mkdir -p "$out"
probe(){
  local root="/work/$1/src/S10_sdk_deploy" key=$2 mode=$3
  local lib="$root/third_party/onnxruntime/arm/lib"
  local extras=()
  cd "$root"
  if [ -f run_policy/policy_gains.cpp ];then extras+=(run_policy/policy_gains.cpp);fi
  aarch64-linux-gnu-g++-13 --sysroot=/work/cross -O3 -DNDEBUG -fPIC -std=gnu++17 -w \
      -Iinclude/types -Iinclude/utils -Irun_policy -Ithird_party/eigen \
      -Ithird_party/onnxruntime/arm/include /work/probe.cpp "${extras[@]}" \
      -L"$lib" -Wl,-rpath,"$lib" -lonnxruntime -o "$out/$key"
  aarch64-linux-gnu-readelf -h "$out/$key"|grep Machine
  qemu-aarch64-static -cpu cortex-a76 -L /work/arm-linux "$out/$key" "$root/policy/policy.onnx" "$mode" "$out/$key.bin" |tee "$out/$key.txt"
  sha256sum "$out/$key.bin"
}
probe base reference default
probe "${2:-j0a}/case" reference-edit edited
probe "input-$1" candidate default
probe "$1/case" candidate-edit edited
cmp "$out/reference.bin" "$out/candidate.bin"
cmp "$out/reference-edit.bin" "$out/candidate-edit.bin"
echo 'PASS identical AArch64 stock/candidate policy traces under QEMU user-mode'
