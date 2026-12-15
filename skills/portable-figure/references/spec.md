# 普通 AI / 无工具也能执行的规格

这套工具不是调用模型的 SDK。固定 JSON → SVG 是确定性绘制；从论文抽取、选择结构、安排视觉重点仍靠使用者。不要在会话中宣称已经切换模型。只在本地处理获准素材。

## 最低门槛

1. 只读到文字的模型：先输出一句“入口→处理→汇合→输出”，一条旁路单列。列出变量、公式、图中实际可见的每种标签及重数，再按这些事实填 assets/ledger.md。没有看过原图就明确说“仅按文字重构”。
2. 只支持文本粘贴时，打开 assets/template.svg 的纯文本。复制完整图，不要包成 base64，不要另加网络资源。仅替换标题、说明、短标签；改图形时按端口重算前后路径，不能只移动框。将正文中的 &、<、> 分别写成 XML 实体。不要伪造执行记录。给用户一个不需模型的检查命令。
3. 支持生成 JSON 时，**复制** assets/template.json，先改 metadata，再改组中的节点和连线，最后对照 annotations 和预期表。若无法一次完成复杂图，分面板交接，每个子图交出 view、端口、对象组和文字清单；合并后重新测量。复杂到会压缩正文时，保留说明版，另做小尺寸重排，不删核心分支。
4. 可运行脚本时，按 SKILL.md 最短命令生成、测量、回看。无安装权限时不要自动安装。提供原生 SVG、JSON、独立预期表和不能实测的项目。没有 Inkscape 时仍可在两个可信查看器分别检查自己的静态图，但标清是人工复核。

## 交给任意 AI 的简短提示

> 先读本目录 SKILL.md、policy.json、references/spec.md。用我提供的内容独立填写科学表、视觉表与权利记录。不要调用特定模型、嵌入参考图、编造缺失内容或冒充实跑。先列预期图谱和标签，再沿模板生成 portable-figure/1；依次做布局、锚点、字形和两种栏宽。能运行就提交 SVG、源规格、实测报告；不能运行就给可复制的完整 SVG、核验清单和明确缺口。现有稿不覆盖。

## 文件格式

spec.schema.json 为 JSON Schema 2020-12。始终使用 UTF-8，数字是视图单位，不含 px、pt 或百分号。画布从左上 (0,0) 开始，x 向右，y 向下。mm 是最终纸面宽度，height = mm × H/W。一个嵌套短数组只表示一个图元。先读模板，再按下表替换；不要加注释、尾逗号或自定义字段。

| 类别 | 必填内容 |
|---|---|
| 顶层 | schema 固定 portable-figure/1；title、source、rights、change 为单行文字；mode 为 original、measured-redraw、visual-redraw 或 readable-reflow；view=[W,H]；mm 正数；groups 为绘制顺序数组 |
| 静态组 | [id, role, [图元…]]；role 为 node、ink、guide、caption、legend 或 tiles（1.2 新增，仅不描边、不圆角、实填充的矩形，用 crispEdges 缓解相邻格抗锯齿缝；PDF 和小尺寸须再查）。node 是可连端点，其他是辅助说明 |
| 连线组 | [id, role, [线段及箭尖…], sourceId, targetId]；role 为 data、control、residual、axis、leader、undirected。端点必须是 node。元组次序代表方向，无向角色保留指定顺序供复核 |
| 坐标 | 圆心、拐点和锚点均按 view 单位。颜色为 #RRGGBB 六位或 none；自 1.2 起仅非文字图元的 stroke 还可用 #RRGGBBAA（AA=01..FF，转为 SVG 独立 stroke-opacity）。多重轨迹背景可用 20% 不透明度（33），提示重叠而不声称次数；突出线不靠透明度单独传意，文本/填充仍限六位色。1.1 旧工具不接受八位输入。stroke 为 none 时笔宽可用 0。无虚线为 []，有虚线为 [实长,空长,…]，元素正数 |
| 标识 | 每组 ID 唯一，以英文字母开头，后续可用英文字母、数字、点、横线和下划线，不超过 96 字符。元素 ID 为 item-组名-组内序号（从 1 开始） |

~~~text
["r", x, y, w, h, cornerRadius, fill, stroke, width, dash]
["c", cx, cy, radius, fill, stroke, width, dash]
["l", [[x0,y0],[x1,y1],...], "none", stroke, width, dash]
["p", [[x0,y0],[x1,y1],[x2,y2],...], fill, stroke, width, dash]
["b", [[startX,startY],[c1x,c1y],[c2x,c2y],[endX,endY],...], "none", stroke, width, dash]
["t", x, baselineY, "Label", fontSize, "Arial, Liberation Sans, sans-serif", 400, "#172A3A", "middle", "normal"]
~~~

b 每段恰好 3 对控制/终点，首点只写一次。t 可以增加第 11 项 ±90 或 180，在当前锚点旋转。锚点 start、middle 或 end，斜体 italic，权重 100–900 整百。数学脚标分独立 t，保持同组并记录字体，勿用零宽空白对齐。先画纸面和底层，再画连接和主节点，最后图例。paper 是可选的全画布实底；若用了这个组名，其第一个图元必须是覆盖整个 view 的无描边背景矩形。

### 预期表和反例

assets/template-truth.json 示范 portable-truth/1：nodes 为节点 ID 列表，edges 为 [role,sourceId,targetId] 的列表，labels 是活字段列表，**允许重复**。indices 可选，列实际的上下标元素 ID；不要把过小的正文改标脚注。inside 可选，每项 [文字元素ID,矩形元素ID,最小内边距]，自动计入半个框线宽；圆角和非矩形仍需目看。ID 映射可随重排变动，科学预期不能随实际错误一起改。

反例：两个同起终点的分支去重后一个，方向反了但节点数仍相等；文字框不越画布却越出自己的小框；端点在正确位置但箭头切穿公式；截图放大可读、85 mm 缩小却失败。不要靠仅检查全局元素数、改低最小字号或隐藏问题元素过关。

scripts/legacy_preflight.py 只用于已有的**原创练习窄格式**。它一次汇总 data-kind、evidence、稳定 ID、色值、路径子集、纸面尺寸和来源问题，不写回。灰色 white 或 #fff 若是白色应显式写 #FFFFFF；曲线 path 属于本工具扩展，不是旧子集。内部原创样例不需要谎报外部出处或伪造 DOI；如无原始公开指针，留在本 portable 规格并标明自有示例。这个预检不是旧检查器的通过证明，更不是安全扫描。
