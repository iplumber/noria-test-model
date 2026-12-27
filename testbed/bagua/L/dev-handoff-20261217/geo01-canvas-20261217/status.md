# L-GEO01 画布修订

实现已进入调试构建。桌面没有看到 F1、V1、F2 三条分开的路径，这一项不关闭。

## 调试构建

- 程序：`/tmp/NoriaL-geo01-derived/Build/Products/Debug/斗水车.app`
- 主程序 SHA-256：`f0bef3a2d8b1fd5f5cfeb39d73075bb7cc6165f180e52358d0c6144a10d84e95`
- `斗水车.debug.dylib` SHA-256：`befb3ec3b9460bf42c3d07c3cd0687c9bcf607b1c7a2b771a59fd4dc7ab03b61`

## 副本

`check.enp` 与 `check.enp-ts` 从 `retest-20261217/update/` 复制到本目录，复制时 SHA-256 与原件一致。本轮没有改这个副本，也没有改独立验收归档。

## 桌面

新构建能打开到起始页。把本目录的 `check.enp` 交给这个窗口后，工程没有装入，窗口里仍是起始页。窗口被挡住，没有截到三台水泵的画面。因此没有 F1、V1、F2 的局部截图。

## 自动检查

`ParallelPumpCanvasTests` 11 项通过，其中包括折线着色器创建。管道折点、定位和流向箭头的原有测试也通过。
