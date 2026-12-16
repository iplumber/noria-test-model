# 八卦城 B 版泵站选型资料 · 2026-12-16

本批 [B、C 版](pumps/README.md) 采用 A2 配水管网。低用水量时全网需水流量约 95～417 m³/h，高用水量时约 295～989 m³/h。吸水侧总水头取 1227 m，B 版出水总水头按 1256.4～1257.95 m 分时设定，泵扬程约 29～31 m。以上为虚构的试验条件。

## 本批采用

采用 KSB 2025-04-04 版 50 Hz 曲线册 1311.45/12-EN。清水、基准转速 1450 r/min。每个泵型沿同一直径的流量—扬程和轴功率曲线取近似读数，曲线平坦的关死点附近按严格递减处理，仅用于计算。参考流量按运行流量除以相对转速换算，限于本算例取点区间，不代表厂家允许运行范围。

- V1 变频泵：第 99 页，Etanorm 200-150-400，叶轮直径 355 mm。参考流量 100～500 m³/h。例如 400 m³/h 时扬程约 35.7 m，轴功率约 46.3 kW。假设配 55 kW 电机和外置变频器。
- F1、F2 定速泵：第 98 页，Etanorm 200-150-315，叶轮直径 317 mm。参考流量 100～450 m³/h。例如 350 m³/h 时扬程约 29.4 m，轴功率约 33.4 kW。假设各配 37 kW 电机。

原始读数见 [生成脚本](../../../epanet3-macos-ios/scripts/bagua_pumps.py) 的 `POINTS`，顺序为 m³/h、m、kW。INP 的 HV、HF 横轴改用 L/s。变速扬程由相似定律推算，不是厂家的变速实测数据。只用于测试；未做汽蚀余量、吸水管路、变频适用性、备用能力或工程选型审核。

## 资料索引

- KSB Etanorm：[50 Hz 定速曲线册 1311.45/12-EN](https://live-commerce-proxy-e2e-sales.ksb.com/rest/v2/ksb/users/anonymous/odata/disfile?application=PDF&checksum=3edebf6257b72d2c563ccbccfca688b48dc7957df1954231089ee377162b2a76&documentNumber=1311.45&documentPart=EN&documentType=YTO&documentVersion=12&extension=PDF&mimetype=application%2Fpdf&salesOrg=5056)，按转速和叶轮直径给出流量—扬程、泵效率及轴功率。[变速曲线册 1311.452/03-EN](https://www.marval-srl.com/sito/wp-content/uploads/2023/02/Curva-Caratteristica-EN-KSB-Etanorm-Etabloc.pdf) 为第三方托管副本，采用前需与 [KSB EasySelect](https://www.ksb.com/en-nl/tools/planning-tools/ksb-easyselect) 核对。
- Grundfos：[NB/NBE/NK/NKE 50 Hz 厂家样本](https://api.grundfos.com/literature/Grundfosliterature-970667.pdf)，含流量—扬程、效率、P2 曲线及 NBE/NKE 变速范围说明。

本批未使用第三方变速曲线或 Grundfos 数据。后续可用同一流量、扬程条件做跨厂家选型对照。
