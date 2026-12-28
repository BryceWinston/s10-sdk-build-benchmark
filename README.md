# S10 SDK 编译优化与复现实验

适用于 [DeepRoboticsLab/sdk_deploy 的固定版本](https://github.com/DeepRoboticsLab/sdk_deploy/tree/603206852b92bdc9c7214ce55c9b5b28efe434b5)，对应[云深处开源悬赏 2](https://developer.deeprobotics.cn/community/t/2-10-000-s10-sdk/337)。

**提交状态为离线验证，尚待 S10 实机复测。** 这里提供 36 个源文件的完整补丁、原始构建记录和复现程序。Codex 参与代码编写、调优、测试和整理。未连接机器人，未在任何实机上运行控制程序。所有参数改动都只用于离线对照。

## 主要结果

同一台 x86_64 主机上的 WSL2，限定相同的 8 个逻辑 CPU，构建目录从空开始。以每轮原版的计时作为这一轮的分母。A 为首次完整构建，B 为保留构建目录后只改一组增益的重新构建。

|环境和组数|原版 A → 优化版，秒|全量比例|原版 B → 优化版，秒|增量比例|两项均达线|
|---|---:|---:|---:|---:|---:|
|Ubuntu 24.04 / ROS 2 Jazzy，5 对|30.598 → 5.517|17.980%|20.608 → 0.524|2.554%|5/5|
|Ubuntu 22.04 / ROS 2 Humble，3 对|28.324 → 5.043|18.175%|19.362 → 0.503|2.593%|3/3|

每一列的秒数单独取中位数。比例先逐对计算，再取中位数。两种方法的结果会有少许差别。8 对都符合本地全量不高于 20%、增量不高于 10% 的阈值。两组全量比例范围分别为 17.366% 到 18.356% 和 17.560% 到 19.135%，增量比例范围分别为 2.447% 到 2.568% 和 2.566% 到 2.597%。[查看全部八对数据](results/pairs.csv)。

这组记录对应补丁 v13 的固定 5 对 Jazzy、3 对 Humble 对照。开发时还做过其他版本和不同负载的试验。比如旧版 v12 在这两组中分别有 4/5 和 2/3 对达线。主机为共享的桌面环境，CPU 频率、内存和文件页缓存可能波动。不能以本机比例推算 S10 实机耗时或认定官方验收。

## 改动如何减少编译工作

1. 将策略增益从包含 Eigen 和 ONNX 头文件的策略实现移入单独的 `run_policy/policy_gains.cpp`。策略初始化仍读取这些数值。改动后只编译这个文件并重新链接。仅对可执行文件强制安装，防止一秒内两次构建时因时间戳相同而沿用旧的安装文件。
2. 新增 `s10_compile_core` 包，将状态机、手柄、JSON 解码、策略初始化和 ROS 适配拆开。它与 `drdds` 同时构建。从同一批消息文件用安装好的 ROS 生成器生成内部所需的 C++ 头文件。最终可执行文件仍依赖完整的 `drdds` 和核心库。对外接口集保留 20 个消息和 1 个服务。
3. 对多个小文件按目标启用 CMake Unity Build，单独编译存在同名静态量的 Jazzy 描述源文件。为 C++ introspection 先生成特化声明。对可识别的 Python 生成步骤只提前其源码生成阶段，动态库依赖保持原有关系。保留原始生成器。重复的 EmPy 模板解析在进程内复用，按 IDL 内容和解析器版本区分的语法树以 JSON 存在本次构建目录，干净构建时从空开始。未更改系统 ROS 文件。
4. ROS 收发共享底层实现，继续用 rclcpp 结点与标准类型支持。输入仍为类型化回调，发送经 PublisherBase 和 rcl_publish。另拆分了手柄解码和 UDP 对象的生命周期管理。变化集中在构建依赖、边界和适配层。未替换 ONNX 模型或降低 Release 优化选项。全量运行语义仍需官方核验。

5. 最终可执行目标只编译不依赖 ROS 头文件的增益常量。Linux 原生构建优先用 CMake 在当前 overlay 中查找直接链接所需库，找不到完整集合或交叉编译时走已安装包的导出接口。核心代码仍使用 rclcpp 的原始编译依赖。JSON 编码与解码由一个翻译单元处理，矩阵求逆所需的 Eigen/LU 头移到实际使用它的策略文件。

## 快速检查

在本包根目录用 Python 3.10 或更新版本执行。只核对随包材料不需要 ROS。

```bash
python3 -B tools/audit.py
```

脚本检查 SHA256SUMS、重新计算两组汇总，检查每次安装文件摘要变化、编译对象和离线输出。文件摘要仅用于排查传输或解压错误。

## 从干净源码复现

需要原版支持的 Linux 环境、Git、G++、CMake、colcon、ROS 2、rosidl 默认生成器、rclcpp、std_msgs、geometry_msgs 和 sensor_msgs。测试用官方 ROS 基础镜像摘要在 [images.json](results/images.json)。Jazzy 使用 GCC 13.3 和 CMake 3.28.3，Humble 使用 GCC 11.4 和 CMake 3.22.1。准备好足够空间，使用 Linux 文件系统。使用未加载其他工作区的 shell。每个发行版和每次试验均需全新的工作目录。

```bash
set -e
kit="$PWD"
area="$(mktemp -d)"
base=603206852b92bdc9c7214ce55c9b5b28efe434b5
git clone -c core.autocrlf=false https://github.com/DeepRoboticsLab/sdk_deploy.git "$area/ref"
git -C "$area/ref" checkout --detach "$base"
git -C "$area/ref" worktree add --detach "$area/opt" "$base"
python3 -B "$kit/tools/check_patch.py" "$area/opt" --apply
source /opt/ros/jazzy/setup.bash
python3 -B "$kit/tools/run_pairs.py" "$area/ref" "$area/opt" "$area/session" --jobs 8 --platform x86 --pairs 5
cat "$area/session/stats/pairs.csv"
bash "$kit/tools/check_behavior.sh" "$area/ref" "$area/opt" "$area/session" "$area/policy"
```

Humble 版换为 `source /opt/ros/humble/setup.bash`，使用新的目录和 `--pairs 3`。如需严格固定核，在上述 Python 计时命令前加 `taskset -c` 和本机可用的相同 CPU 列表。本次列表为 0,2,4,6,8,10,12,14。基线与补丁使用同一设置。不要在 ARM 上照抄 x86 的 CPU 编号。

计时程序复制输入源码，每一组分开建目录。依次执行原版及补丁版，偶数轮反向。计时从启动 colcon 前到它退出后，包含配置、生成、编译、链接和安装，排除输入复制和事后的程序检查。双方均关闭 ccache，CMAKE_BUILD_PARALLEL_LEVEL 和 MAKEFLAGS 都指定 8，colcon 允许 8 个包级工作线程。包结构变化允许两个包并行，因此同时活跃的编译进程数量可能不同，CPU 亲和性及各级并行上限相同。工作区没有预编译缓存，没有清空系统文件页缓存。

```bash
colcon build --packages-up-to s10_sdk_deploy --parallel-workers 8 --event-handlers console_direct+ --cmake-args -DBUILD_PLATFORM=x86 -DCMAKE_EXPORT_COMPILE_COMMANDS=ON
```

首次构建后，计时程序只在副本中调整一个 kp 和一个 kd 的首项。基线编辑 `s10_policy_runner.hpp`，候选编辑 `policy_gains.cpp`。[原版差异](results/builds/J13-1-ref/gains.diff)与[优化版差异](results/builds/J13-1-opt/gains.diff)可逐项对照。二者均为已知离线标记，仅用于检查变更是否真正进入程序。不要将试验目录的二进制拷到机器人上。

## 功能覆盖和仍需复核的项目

- [生成文件](results/smoke/J13-generated.log)对比按相对路径和内容进行。Jazzy 的 542 个生成文件和 Humble 的 502 个生成文件逐字节一致。两边 drdds 安装路径集各为 553 和 511，排除 pyc 与 local_setup.sh。各版本的 66 个 SDK 内部 C++ 头与标准生成器输出也一致。二进制库只检查种类和数量。
- [策略回放](results/smoke/J13-policy.log)在相同模型上逐步比较 165 帧、16 个关节的 5 项输出。默认和测试改值分别比较，原版与候选输出逐字节相同，两种参数得到的轨迹不同。仅检查固定的合成输入。
- [收发回环](results/smoke/J13-transport.log)用测试专用话题验证 5 类订阅、队列深度和一次类型化发布。只在无设备、无主机网络、仅有独立回环网卡的隔离容器中运行下面这一步。Humble 在隔离环境有网卡白名单提示，Jazzy 有 localhost 选项弃用提示，原始输出已保留。另在隔离空间做了空闲进程启动与退出检查，两版都收到了反馈并以 0 退出。没有验证物理手柄或真实网络时延。
- [ARM64 链接](results/smoke/aarch64-link.log)使用 Jazzy 生成源码、ARM64 目标 sysroot 和对应 ONNX Runtime，交叉编译 40 个翻译单元，检查程序和 11 个共享库的 ELF 架构。[补充回放](results/smoke/aarch64-policy.log)在 QEMU 用户态执行四个 AArch64 策略测试。未在 ARM 上原生执行完整 colcon，也未在 QEMU 中运行整套机器人。
- 仍需在同一台 S10 上确认原版和本版的全量、增量墙钟时间，复核 CPU、并行度、内存峰值、温控和缓存条件。请官方在隔离的受控测试环境用 `--platform arm` 跑成对计时，独立验证安装后启动、策略输出、实际中间件、手柄及状态机。x86 辅助脚本 `probe.sh` 使用 x86 库，不适用于 ARM。控制安全检查和上机操作交由官方完成。

```bash
bash "$kit/tools/test_link/run.sh" "$area/session/B-1-opt/case" "$area/loopback"
```

## 额外的失效检查和链接核对

[接口变更测试](results/smoke/interface-change.log)在新的隔离副本里给 Steer.msg 增加一个仅供编译的常量，保留两边的构建目录并重新构建。两边公开头的摘要都变化且变化后完全一致，内部头同步更新，542 个生成源文件再次匹配。该常量不在提交的补丁中。可以在上文同一个 Jazzy x86 测试环境另选空目录复现。

```bash
python3 -B "$kit/tools/new_idl.py" "$area/ref" "$area/opt" "$area/idl-test"
python3 -B "$kit/tools/elfcheck.py" "$area/session/B-1-ref/case" "$area/session/B-1-opt/case"
```

[Humble](results/smoke/H13-elf.log) 和 [Jazzy](results/smoke/J13-elf.log) 的 ELF 直接依赖列表均有变化。统计收集库、统计消息类型支持、rmw 和 tracetools 这 4 个库转为间接依赖。在各自隔离环境加载安装路径后，依赖闭包分别有 36 和 51 项，原版及优化版的名称集合相同。drdds 各库导出的公开 C 入口分别核对 539 和 671 个，无增减。这里核对的是名称和可解析性，不能代替 ABI、运行时统计、跟踪事件、不同 RMW 或全部异常路径的实测。

## ARM 核对的范围

编译使用 Jazzy 的原生 CMake 输出与未修改的架构无关生成源码，对应 Linux ARM64 ROS sysroot、交叉编译器和板端库。编译和链接参数保存在 [aarch64-commands.json](results/smoke/aarch64-commands.json)，工具版本在 [aarch64-tools.json](results/smoke/aarch64-tools.json)。[cross_compile.py](tools/cross_compile.py) 是本次验证所用脚本，目录前缀对应一次性环境，运行前应提供 /work/cross 下的 ARM 工具链、/work/arm-linux 中的目标根文件系统及 /work/probe.cpp。工具链、模拟器和系统镜像不随包分发。额外测试不会自动连接任何设备。原生 S10 复核仍应在官方环境按同一并行度直接运行两次 colcon 对照。

## 如何查原始材料

[源代码补丁](s10.patch)与[改动范围](changes.txt)适用于以上固定版本。每个测试目录有全量和增量日志、耗时记录、编译对象、安装文件指纹、环境与参数差异。每个发行版首组另有编译命令与 colcon 事件文件。工具不需要下载其它模型，也不包含厂商 SDK 二进制。上游版权及 BSD 3-Clause 许可见 [LICENSE](LICENSE)。
