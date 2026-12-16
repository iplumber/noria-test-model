# Noria Test Models

EPANET 算例与 Noria（`epanet3-macos-ios`）工程文件，与主代码仓库分离管理。

[斗水车给排水管网模型测试工程](testbed/README.md) · [八卦城 24 小时供水算例](testbed/bagua/README.md)

## 目录结构

```
testModel/
├── testbed/      # 虚拟城市：供排水共用资料、模型与复算工具
├── inp/          # .inp 输入（EPANET 2.2 / 3 文本格式）
│   ├── Epanet 管网/           # EPANET 官方示范（net1–net4、any1）
│   ├── 可计算 算例管网 inp/   # 可跑水力的大中型算例
│   └── 算例管网 inp/          # 规模/压力测试用例（部分仅适合载入与渲染）
├── enp/          # .enp 工程（Noria SQLite 项目）
└── resualttest/  # Windows 引擎对照用的 9 份 .inp
```

## 与主仓库配合

主仓库默认在**同级目录**查找本仓库（克隆后文件夹名须为 `testModel`）：

```
xcode-cursor/
├── epanet3-macos-ios/   # 主代码仓库
└── testModel/           # 本仓库（clone 到此路径）
```

```bash
cd xcode-cursor   # 与 epanet3-macos-ios 同级的父目录
git clone https://github.com/iplumber/noria-test-model.git testModel
```

远程仓库：<https://github.com/iplumber/noria-test-model>

若放在其他路径，在主仓库侧设置：

```bash
export EPANET3_TEST_MODEL=/path/to/testModel
```

切片语料 `tests/slice-corpus/manifest.json` 中 `standard/*`、`tiny/net4` 等条目使用 `testModel/inp/...` 路径；`tiny/net1` 等最小用例仍保存在主仓库 `tests/slice-corpus/tiny/` 内。

## 体积说明

仓库含部分大型 `.inp`（数十万节点级，合计约数百 MB）。首次 clone 会较慢；不需要全量算例时可在本地稀疏检出或只保留 `inp/Epanet 管网/` 等子目录（需自行与 manifest 对齐）。
