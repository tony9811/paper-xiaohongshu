# 论文读成小红书 · paper-xiaohongshu

把科研 PDF 读成有原图、有逻辑、能看懂的中文图文笔记。

A reusable agent skill for Chinese Xiaohongshu-style paper explainers: a full first-page screenshot, selected original figures and tables, numbered explanations, and discussion even when there are no images.

## 输出长什么样

1. **完整首页 + P1 简介**：说明论文研究什么、提出什么方法、得到了什么证据。
2. **原图表 + P2、P3……逐图讲解**：解释面板、颜色、坐标、单位、比较条件，以及具体发现。密集大图可分开讲，保留原图编号。
3. **无图讨论也保留**：应用、机制解释、取舍、局限和实际使用细节，例如施加时机、响应延迟、佩戴与校准。
4. **可用的配图包**：高清 PNG，按阅读顺序编号，附来源说明和 ZIP。

文字通俗，但会分清事实与推测、统计显著与实际意义、样本数与重复记录、当前实现与未来展望。

图片数量由论文内容决定。不会给每篇论文强套相同的用途数量，也不会虚构 Day 编号。

## 安装

### Codex

可在支持 skill-installer 的 Codex 中直接说：

```text
用 $skill-installer 安装 https://github.com/tony9811/paper-xiaohongshu/tree/main/skills/paper-xiaohongshu
```

也可以将本仓库的 `skills/paper-xiaohongshu` 文件夹复制到 Codex 的 skills 目录，保留整个文件夹：

- macOS / Linux：`~/.codex/skills/paper-xiaohongshu`
- Windows：`%USERPROFILE%/.codex/skills/paper-xiaohongshu`
- 设置了 `CODEX_HOME` 时使用其下的 `skills` 目录。

安装后按宿主提示刷新或重启会话。

### 其他支持 SKILL.md 的工具

把同一文件夹放入对应工具的技能目录。核心流程不依赖 Codex 专有插件；文件引用与图片展示方式遵循所在工具的约定。

## 使用

附上 PDF 后直接说：

```text
用 $paper-xiaohongshu 解读这篇论文。
第一张放完整首页，之后裁切有价值的原图表逐图解释。
保留没有图片的讨论、局限和实际使用细节。
```

也支持自然语言触发，例如「按小红书图文方式逐图讲这篇论文」。仅追问某个指标或术语时，会直接解释，不重发整篇帖子。

## 可选的配图脚本

已有 PDF 工具的 agent 可以直接使用它们。仓库另附离线脚本，支持文本提取、完整页预览、按计划裁切与打包。脚本不会自动判断图表价值，也不生成论文解读文案。

Python 3.10+：

```bash
python -m pip install -r requirements.txt
python skills/paper-xiaohongshu/scripts/paper_assets.py --help
```

渲染自动优先使用已安装的 Poppler；没有 Poppler 时使用 pypdfium2，无需额外安装系统命令。完整命令和坐标定义见 [图像处理说明](skills/paper-xiaohongshu/references/figure-workflow.md)。

```bash
python -m unittest discover -s tests -v
```

测试使用代码生成的虚构 PDF，覆盖完整首图、裁切位置、旋转页面、两种渲染后端及 ZIP 文件范围。

## 仓库结构

```text
skills/paper-xiaohongshu/
  SKILL.md                 核心流程和交付要求
  agents/openai.yaml       Codex 展示名称和默认调用提示
  references/              按需阅读的写作与配图说明
  scripts/paper_assets.py  离线 PDF 配图工具
tests/                     自制 PDF 的功能验证
```

## 来源与许可

本仓库仅包含通用流程、代码与虚构测试素材，不附带任何用户论文、聊天截图或个人文件。

仓库代码与文字采用 [MIT License](LICENSE)。原论文及原图表仍适用各自许可；图像输出保留来源、署名与许可说明。生成图文不会自动发布到小红书或其他平台。
