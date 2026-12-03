# 验证方法与本机结果

## 思路

"看起来不乱码"不是标准。真正的标准是：**AE 27 显示的东西，应该和 AE 26 显示的一模一样**。
AE 26 在用户这台机器上是正常的基准（用原版 AE-UTF-8-Fixer，GBK → UTF-8 方向）。

所以做法是：同一份探针脚本，在两个版本里各跑一遍，把每个效果暴露出来的每个属性名抓下来，逐条 diff。

## 具体步骤

1. 打开 `tools/family_probe.jsx`，按需要改 `PROBE_LIST`（每项是 `['标签', 'matchName']`）；
2. 在 **AE 26** 的空白、未命名且未修改的工程中运行，默认输出到临时目录的 `ae_probe_26.json`。
3. 在 **AE 27** 同样的空白工程中运行，默认输出 `ae_probe_27.json`。对同一个 AE 版本做两次采集时，请设置不同的 `$.global.PROBE_OUT` 或先保存第一份结果。
4. 比对：

   ```bash
   python tools/compare_probe.py ae_probe_26.json ae_probe_27.json --verbose
   ```

   退出码 0 为可比项相同，1 为存在差异，2 为读取或身份依据不足，3 为两种情况同时存在。旧版报告标记为 LEGACY，仅能按原有前两层序号对照。

探针使用临时空工程，递归读取各层级原生属性名后关闭临时工程。它会拒绝在已保存、非空、有修改或有渲染队列项的项目上运行。脚本不能读取的自绘区域、弹窗与菜单候选文字需打开真实界面检查。

## 本机结果（2026-11-18）

环境：Windows 11 26200 / AE 2026 26.5.0.89 / AE 2027 27.0.0.78 / 系统 ANSI 代码页 936。

```
Adobe GradientWipe         9 names    OK
Adobe LinearWipe           7 names    OK
Trapcode 3DStroke         94 names    OK
Trapcode Shine            61 names    OK
Trapcode Starglow         71 names    OK
Trapcode Geo             422 names    OK
Trapcode Form           3022 names    OK
Trapcode Particular     2008 names    OK
Trapcode Tao             288 names    OK
Trapcode Mir             169 names    OK
Trapcode Lux              32 names    OK
Trapcode SoundKeys        68 names    OK
Trapcode Echospace        28 names    OK
Trapcode Horizon          75 names    OK
RG VFX Bang               96 names    OK
MB Looks                   9 names    OK
MB Colorista              52 names    OK
Universe ChromaticGlow    56 names    OK
Boris BCC3Blur            90 names    OK
Sapphire S_Glow           58 names    OK
PluginEverything DeepGlow2 162 names  OK
Aquon                     45 names    OK

22 effects, 6922 names, 0 with differences
```

## 两个关键的反例（说明为什么方向不能统一）

| 反例 | 现象 | 原因 |
|---|---|---|
| 早期版本把 **Adobe 渐变擦除** 也转了 | 参数名整排空白 | Adobe 自带效果是"新式"（UTF-8 直通），不需要转 |
| 早期版本把 **Universe** 也转了 | 参数名整排空白 | `Red Giant Universe\...` 匹配了太宽的 `\red giant`，Universe 同样是"新式" |
| 早期版本漏了 **Shine / Starglow / 3DStroke / SoundKeys** | `路径` → `·`、`预设` → `Ԥ`（截断） | 它们是"新式 + GBK"，需要反方向（ANSI → UTF-8） |

这三条就是"按厂商白名单"改成"按模块 + 按方向"的直接原因。

## BCC（Boris Continuum Complete）

BCC 2025 版自带 UTF-8 中文，属"老式模块 + UTF-8"，与 Trapcode 同一类问题。

| 效果 | AE 26 名字数 | AE 27 差异 | 备注 |
|---|---|---|---|
| BCC+Glow Darks | 218 | 0 | 入口 `PluginMain` |
| BCC+Glow | 293 | 0 | 入口 `PluginMain` |
| BCC+Glow Edges | 280 | 0 | 入口 `PluginMain` |
| BCC+Blur | 268 | 0 | 入口 `PluginMain` |
| BCC+Looks | 281 | 0 | 入口 `PluginMain` |
| BCC+Colorize Glow | 214 | 0 | 入口 `main`（经典系列） |
| BCC Blur（经典） | 90 | 0 | 入口 `main`（经典系列） |

合计 **1644 个名字，0 处差异**（2026-11-24 实机验证）。

两个踩坑点，都已修：

1. 规则加了 `\borisfx\continuum` 仍然乱码 → 因为只挂钩 `EntryPointFunc` / `EffectMain`，
   而 BCC+ 用 `PluginMain`、经典 BCC 只导出 `main`，整片 BCC 从未被钩到；
2. 经典 BCC 的 `main` 导出不在少数（`BCCBlur.aex`、`BCCColorizeGlow.aex` 等），需要单独覆盖。

## v1.1.1 的本机读回

测试环境为中文版 Windows、ANSI 代码页 936 和 AE 27.0x78。先在专用空工程读取参数，再仅启用待验证模块的规则，重启后按原生属性标识及完整路径逐项比对。

| 模块 | 对照结果 |
| --- | --- |
| AE Clouds | 107 个属性或组中，95 个中文名称从错误解码恢复，全部与模块内的 UTF-8 原文相符。8 个空名、4 个 AE 宿主字段前后一致。 |
| Meander | 171 个属性或组中，145 个中文名称恢复并与原文相符。1 个英文名称、21 个空名、4 个 AE 宿主字段前后一致。 |
| Adobe 线性擦除与高斯模糊 | 两个效果各 7 项。在新增规则前后保持一致。 |
| MSFX-VST | 本次安装的模块已经返回正常中文；两次各 64 项一致，默认没有为该模块添加规则。 |

再次打开修复前保存的工程，在两个现存 AE Clouds 效果中各核对了 95 个中文参数名。效果控件面板显示“创建空对象”，实际展开的预设、输出、形态三个菜单共 14 项，均与原文一致。质量与色彩空间两个菜单的 6 个候选项仅核过模块原文和选项数，尚无展开画面的确认。

### 使用边界

- 外部规则按文件内顺序匹配路径片段。不要用整个 MediaCore 目录替代某一已验证模块。实际装载目录、模块版本和宿主代码页都影响结论。
- 规则注释放在单独的行；内联注释和行末空格可能被解释为路径的一部分。
- 自绘界面、独立对话框和动态更新的选项文字需分别观察。某些插件只更新二级菜单或按钮文字时，通用二次扫描还取决于该参数公共名称是否需要转换。这部分不能仅以参数探针读回判定。
