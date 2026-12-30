## 00b 主动舍弃的无关支线

- 复核脚本与依赖：`analyze.py`、`results.py`、`summary.py`、`tails.py`、`cbo.py`、`combosum.py`、`verified-summary.csv` / `latency-chart.html` 生成流程、Python 标准库/NumPy 安装说明。
- 配置与文件恢复操作：RTSS 配置按原始字节恢复、全局 flags 恢复为 5、`cs2.exe.cfg` / CS2 画质文件逐字节一致核对、NVIDIA DRS 设置恢复 value 0、CS2 正常退出状态。
- 截图与波形细节：20 张/16 张开镜前后截图、960×540 配准位移 ≤1 像素、地图固定几何比对；ADC 基线 ≤120 counts、波形 P98 阈值（+700/+400 counts）、连续 8 样本 ≥基线+128、固件 2.1.2 / COM3 / 0.55 ms 采样起点等采集实现参数。
- 试射与无效段：每轮 8 发/4 发试射、`pilot-540` 单独试射目录、`pilot`、无法使用的首测、321 FPS 失效段、校准段、非前台探测段、`probe_nv240`（2.96 s）、`ct_free_X`（10 s 探测）。
- 第三方工具尝试：Glasscap 未签名 DLL 会在 CS2 触发 `-insecure`；FrameGrip 1.0.2 明确跳过 `cs2.exe`；按不改启动方式的条件下跳过，未测试。
- 采集管线与启动细节：桌面 `CS2.lnk` 启动、CapFrameX 随附 PresentMon 2.4.1、独立 ETW 会话保留原会话、只录 `cs2.exe`、画质设置页菜单路径。
- 视角/出生点随机差异、备份随机位置、问卷式播放/鼠标测试模块等与“短帧越界—限帧余量”论点无直接关系的记录。