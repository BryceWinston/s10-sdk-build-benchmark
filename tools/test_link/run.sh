#!/bin/bash
set -eo pipefail
workspace=$(realpath "$1")
where=$(realpath -m "$2")
source "$workspace/install/setup.bash"
export ROS_LOCALHOST_ONLY=1 ROS_DOMAIN_ID=143
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp
cmake -S "$(dirname "$0")" -B "$where" -DSDK="$workspace/src/S10_sdk_deploy" -DCMAKE_BUILD_TYPE=Release > "$where-config.log"
cmake --build "$where" -j1 > "$where-build.log" 2>&1 || { grep -E 'error:|undefined reference|fatal:' "$where-build.log" | head -10;exit 2; }
timeout 30s "$where/test_link"
