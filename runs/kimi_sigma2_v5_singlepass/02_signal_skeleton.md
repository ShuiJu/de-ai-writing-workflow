# LattePanda Sigma 2 纯干货要点大纲

## 1. 产品与硬规格
- 售价：2,799 美元；含 1 TB SSD；另有官方机壳 49 美元。
- 尺寸：146 × 102 mm。
- 处理器/核显：Intel Core Ultra X7 358H + Arc B390。
- 内存：64 GB LPDDR5X-8533，板载焊接。
- 系统：出厂预装 Ubuntu，支持 Windows 11。
- 网络：双 10GbE。
- 扩展/接口：2 × Thunderbolt 4；3 × M.2 NVMe SSD 槽；OCuLink 为 PCIe 4.0 ×2（常见 ×4 实现的一半带宽）。
- 板级控制：RP2350 微控制器，支持 GPIO；RS-232/485 串口。
- 目标场景：小机箱内同时需要高速双网口、板级控制、较大内存与本地推理。

## 2. 跑分对照
- 对照样机 ASUS NUC 16 Pro：同款 X7 358H、64 GB LPDDR5X-8533、Arc B390。
- Cinebench 2024 多核：Sigma 2 1,022；NUC 16 Pro 1,091；Sigma 2 低 6.3%。
- Geekbench 多核：差距 1.1%。
- Geekbench GPU OpenCL：Sigma 2 59,818；NUC 16 Pro 59,023；Sigma 2 高 1.3%。
- 跨平台对照 ACEMAGIC Tank M1A+ Pro：Ryzen AI Max+ 395，Cinebench 2024 多核 1,838；Sigma 2 低 44.4%。

## 3. 本地 AI 实测与容量账
- NPU：OpenVINO、FP16，Procyon 计算机视觉 1,299 分；YOLO V3 单次推理平均约 5.15 ms。
- 同评测 CPU：125 分（Windows ML/FP32）。
- 宣传 180 TOPS：CPU + GPU + NPU 的 INT8 峰值之和。
- 厂商解码对照（厂商直流自测）：核显 + OpenVINO，Qwen3.5-4B INT4：
  - Sigma 2：32 token/s，平均直流输入 38 W。
  - 初代 Sigma：17 token/s，平均直流输入 35 W。
  - 指定用例每焦耳解码量提升约 73%。
- 64 GB 统一内存：
  - 厂商称特定条件下约 59 GB 可分配给 GPU。
  - 32B 模型 4-bit 权重约 16 GB；按 15% 量化存储开销估算约 18.4 GB。
  - 未计入上下文缓存、运行时和并发开销。
  - 容量账只说明可放入；首 token 延迟、持续解码、并发需用目标模型实测。

## 4. 价格、工时与市场位置
- GEEKOM A9 Max 2026：Ryzen AI 9 HX 470、32 GB、2 TB SSD，美国官网 1,599 美元（2026-12-27，无优惠码）。
- GEEKOM Cinebench 2024 多核 1,084 分，每千美元约 678 分；Sigma 2 约 365 分，低 46.1%。
- 加 49 美元机壳后，Sigma 2 与 GEEKOM 标价差 1,249 美元。
- 若备选方案每台另需 500 美元补齐内存、网络、控制和配件，剩余差额 749 美元。
- 按 100 美元/小时工程成本，需每台再省约 7.5 小时集成或维护工时。
- 市场位置：
  - 一般办公、开发、渲染：先比 NUC 或 GEEKOM。
  - 板级控制为刚需、模型较小、双 2.5GbE 够用：对照 32 GB 初代 Sigma 套装，标价 928 美元。
  - 更看重模型容量、并发或 CUDA：询价并实测 128 GB 工作站或专用 GPU 方案。
  - Sigma 2 最难替代：小机箱、高速双网口、板级控制、较大内存同时受约束。

## 5. 物料成本与存储行情敏感性
- 硬件物料成本基准：1,355 美元；加组装、测试、包装后直接成本基准 1,425 美元（拆解估算）。
- 直接成本区间：约 1,005–1,895 美元（拆解估算）。
- 基准构成：64 GB 内存 390 美元；1 TB SSD 95 美元；合计约占直接成本 34%。
- 价格弹性：内存采购价每变动 1%，单台成本约变动 3.90 美元；SSD 约 0.95 美元；同等百分比波动下内存影响约为 SSD 的 4.1 倍。
- 焊接内存更换封装或料号可能触发重新验证；SSD 相对易换。
- TrendForce NAND 合约价预测：
  - 2026 年 Q4：环比 +15%–20%（9 月底预测）。
  - 2026 年 Q4：下修为 +8%–13%（11 月 19 日）。
  - 2027 年 Q1：持平至 -5%。
  - 同期移动 DRAM：高位持平至小涨。
- 压力情景：内存 +40%、SSD +30% → 单台直接成本 +184.50 美元，升至 1,609.50 美元。
- 标价 2,799 美元不变时，扣除直接成本后的剩余占比由 49.1% 降至 42.5%。
- 等额转嫁成本 → 标价约 2,984 美元；维持原剩余比例 → 标价约 3,161 美元。
- 下行压力：GEEKOM 1,599 美元降价 20%、Sigma 2 裸板套装不变，价差由 1,200 美元扩大到约 1,520 美元。

## 6. 样机与批量采购
- 样机预算：2 台 + 官方机壳，合计 5,696 美元（未税未运标价）。
- 验收项：
  - 固定目标模型、量化格式、上下文长度、并发数。
  - 记录首 token 延迟、持续解码速度、墙插功耗。
  - 跑通两路网络与外设。
  - 至少 24 小时稳定性检查。
- 批量订单谈：报价有效期、关键零件替代验证、交付周期、返修条款。

## 7. 数据口径
- 标价核对日期：2026-12-27；美元计价；不含税费、运输、进口成本。
- 独立评测、厂商自测、行业预测、成本情景分别标注。

## 8. 参考 URL
- TechPowerUp：LattePanda Sigma 2 Review，2026-12-16  
  https://www.techpowerup.com/review/lattepanda-sigma-2/
- LattePanda 产品页  
  https://www.lattepanda.com/lattepanda-sigma-2
- DFRobot 主板/机壳/初代产品页  
  https://www.dfrobot.com/product-3164.html  
  https://www.dfrobot.com/product-3165.html  
  https://www.dfrobot.com/product-2748.html
- GEEKOM 美国官网 A9 Max 2026  
  https://www.geekompc.com/geekom-a9-max-mini-pc/
- TrendForce：2026 Q4 存储合约价预测、NAND 预测修正、移动 DRAM 合约价摘要  
  https://www.trendforce.com/presscenter/news/20260930-13258.html  
  https://www.trendforce.com/presscenter/news/20261119-13314.html  
  https://www.trendforce.com/price/dram/mobileDram_contract