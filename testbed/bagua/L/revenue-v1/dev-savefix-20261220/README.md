# L-REV01 保存修复｜开发自验，待独立回验

2026-12-20 · 斗水车 Mac 开发 · 不关闭该项  
失败报告：[verified-20261220](../verified-20261220/README.md) · 原需求：[L-REV01](../L-REV01.md)

独立复验确认营收水量和用水模式正确，但确认写入后按原路径保存会改写水池、水泵和阀门。本次只修 ENP 保存。请用下面的新构建，从基本水量为零的工程重新操作桌面。不要导入 `after.inp`，不要用外部脚本或直接改库代替「营收水量分配」。不要覆盖 `verified-20261220` 或 `dev-20261220`。

## 开发构建

- 程序：`/tmp/NoriaL-rev01-savefix-derived/Build/Products/Debug/斗水车.app`
- 主程序 SHA-256：`cbe551fff69e7c0d5089e2bd06adc63895b73b48ba06cd860170d8454e7b612d`
- `斗水车.debug.dylib` SHA-256：`105c053142874d6497d0ba744014f9dce34d37c52288e9bd45ac688da6a6a0fe`
- 产品仓 HEAD：`f6a08ee`，工作区含未提交的 L-DIST01、L-REV01 和本次保存修复。未打包，未改版本号。
- 指纹另见 [app.txt](app.txt)

入口仍是 `模型 → 营收水量分配`。`模型 → 水量调配` 未改。

## 建议回验

1. 复制 [high-cancel.enp](../verified-20261220/isolation/high-cancel.enp) 与 [low-cancel.enp](../verified-20261220/isolation/low-cancel.enp) 到新目录，打开后确认写入一次，再按原路径保存、关闭、重开、复算、再保存。
2. 另从各档 `before.inp` 另存 ENP，声明 EPSG:32644 和 L/s，导入同档 `revenue.csv`，确认写入后同样原路径保存、重开、复算。
3. 保存后核对 T1 初始水深：高档 3.44838687 m，低档 4.28731644 m，池底高程 1253 m。水泵 V1/F1/F2 仍为曲线 HV/HF/HF 和模式 RUNV1/RUNF1/RUNF2。阀门局部损失 PRV_N/PRV_S 为 0.10，GV103/GV104 为 0.15，BV120 为 0.30。控制、漏点和 OTHER 应保留。
4. 两档 91 个节点的模式、日量与 expected.csv 一致，误差小于 1e-8 L/s。取消、确认后未保存、重复确认不叠加、异常整批拦截仍须成立。
5. 重开后的 EPANET 2.2 导出须能在官方 2.2 和本地 3.0 完成 97 时刻复算，压力或池深、流量相对同引擎参考分别小于 0.01 m 和 0.01 L/s。保存时序也应符合参考。

## 开发侧已跑结果

同路径保存后，两档起点副本和 before.inp 另存再导入的工程都保留了上述设备参数。91 个节点、OTHER、漏点和控制均在。`verify.py --enp` 四份工程通过。重开后导出的 2.2 文件在官方 2.2 和本地 3.0 均完成 97 时刻，最大差小于 0.01 m 和 0.01 L/s。保存时序相对同档 3.0 参考也小于该限值。明细见 [selfcheck.txt](selfcheck.txt)。

这不能代替桌面按钮验收。

| 路径 | 工程 | 时序 | EPANET 2.2 导出 |
|---|---|---|---|
| 高档 before.inp 另存后导入 | [L-high-15000/network.enp](L-high-15000/network.enp) | [L-high-15000/network.enp-ts](L-high-15000/network.enp-ts) | [L-high-15000/network_epanet22.inp](L-high-15000/network_epanet22.inp) |
| 低档 before.inp 另存后导入 | [L-low-6000/network.enp](L-low-6000/network.enp) | [L-low-6000/network.enp-ts](L-low-6000/network.enp-ts) | [L-low-6000/network_epanet22.inp](L-low-6000/network_epanet22.inp) |
| 高档 cancel 副本原路径保存 | [L-high-15000-cancel/network.enp](L-high-15000-cancel/network.enp) | [L-high-15000-cancel/network.enp-ts](L-high-15000-cancel/network.enp-ts) | [L-high-15000-cancel/network_epanet22.inp](L-high-15000-cancel/network_epanet22.inp) |
| 低档 cancel 副本原路径保存 | [L-low-6000-cancel/network.enp](L-low-6000-cancel/network.enp) | [L-low-6000-cancel/network.enp-ts](L-low-6000-cancel/network.enp-ts) | [L-low-6000-cancel/network_epanet22.inp](L-low-6000-cancel/network_epanet22.inp) |

指纹见 [SHA256SUMS](SHA256SUMS)。
