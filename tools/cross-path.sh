set -eo pipefail
export PATH=/work/cross/usr/bin:$PATH
export LD_LIBRARY_PATH=/work/cross/usr/lib/x86_64-linux-gnu:${LD_LIBRARY_PATH:-}
export LC_ALL=C.UTF-8
export CROSS_ROOT=/work/cross
export ARM_ROOT=/work/arm-linux
