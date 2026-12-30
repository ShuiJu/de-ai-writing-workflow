## 00b 主动舍弃的无关支线

- 构建与复核脚本：`analyze.py`、`results.py`、`summary.py`、`combosum.py`、`tails.py`、`cbo.py`、NumPy 依赖、压缩包解压与 CSV 重新生成步骤。
- 采集实现细节：COM3、固件 2.1.2、ADC 基线/P98 阈值、HID 调用耗时、QPC 对齐、ETW 会话保留、CapFrameX 随附 PresentMon 路径。
- 启动与配置恢复：桌面 `CS2.lnk`、RTSS flags 恢复为 5、`cs2.exe.cfg` 逐字节恢复、NVAPI DRS 设置 ID 与重启生效/恢复 value 0、画质文件逐字节一致。
- 截图与试射记录：前后开镜截图、960×540 固定几何像素配准、`pilot`/额外试射、校准段、非前台探测段、`probe_nv240`、`ct_free_X`、1080p 非常高轮次暂停项。
- 不相关兼容性模块：Glasscap、FrameGrip 未测原因、未签名 DLL、`-insecure`、启动方式不改等条件。
- 与核心论点无直接关系的统计细目：最大/最小/跨度排名、缺失显示间隔计数、部分覆盖率细节、PC 延迟与硬件端到端延迟的展开说明。