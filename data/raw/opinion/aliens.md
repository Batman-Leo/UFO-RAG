# Alien Races — Opinion Corpus（外星人种族 · 二级来源汇编）

<!--
元数据
- doc_id: aliens
- source_type: opinion
- compiler: UFO Agent project (Wikipedia excerpts, structured)
- confidence: 观点/流派
- corpus: opinion
- graph_labels: AlienRace, Concept, Person
- last_updated: 2026-06-17
- notes: 非解密文件；内容摘自 Wikipedia 英文条目并结构化，供 GraphRAG 与 hybrid 查询使用
-->

> **可信度说明**：本文件汇编的是 **Ufology / 阴谋论 / 民族志争议叙述**，属于「观点/流派」或「二手学术报道」，**不是**美国战争部/国防部解密文件，**不可**当作官方证实的外星人种族存在依据。与 `declassified` 语料的联动方式见下文「与官方层联动」。

---

## 来源（可引用）

| 条目 | URL | 用途 |
|------|-----|------|
| Grey alien | https://en.wikipedia.org/wiki/Grey_alien | 小灰人 |
| Reptilian conspiracy theory | https://en.wikipedia.org/wiki/Reptilian_conspiracy_theory | 爬虫族/蜥蜴人 |
| Nordic aliens | https://en.wikipedia.org/wiki/Nordic_aliens | 北欧型 |
| Nommo | https://en.wikipedia.org/wiki/Nommo | 多贡 Nommo（天狼星叙事） |
| Dogon people (Sirius section) | https://en.wikipedia.org/wiki/Dogon_people | 天狼星双星争议 |
| List of alleged extraterrestrial beings | https://en.wikipedia.org/wiki/List_of_alleged_extraterrestrial_beings | 类型总览 |
| Anunnaki | https://en.wikipedia.org/wiki/Anunnaki | 学术神祇 vs 古代宇航员叙事 |
| Kelly–Hopkinsville encounter | https://en.wikipedia.org/wiki/Hopkinsville_goblin | 霍普金斯维尔「小绿人」案 |
| UFO sightings in China (1994) | https://en.wikipedia.org/wiki/UFO_sightings_in_China | 孟照国事件 |
| 巴夏传讯大全（知乎） | https://zhuanlan.zhihu.com/p/126766687 | 艾莎莎尼人、雅耶奥、阿努纳奇（巴夏口径） |

---

## 与官方层联动（GraphRAG / Fact-Check 备注）

| 图谱实体 (`graph_id`) | 在 declassified 语料中的典型状态 | 建议查询意图 |
|----------------------|----------------------------------|--------------|
| `小灰人` | 解密 PDF **通常不**使用 “Grey aliens” 称谓；可能与 **罗斯威尔**、UFO 目击叙述在 **民间叙事** 上关联，需 hybrid 对比 | `hybrid`：「罗斯威尔官方记录 vs 小灰人流行形象」 |
| `爬虫族` | 官方解密文件 **未见** reptilian 种族记载；属 conspiracy / ufology 叙事 | `opinion` 或 `graph_query` |
| `北欧型` | 官方解密文件 **少见** Nordic/Pleiadian 直接记载；多见于 1950s contactee 文献 | `opinion` |
| `天狼星人` | 官方解密文件 **不**证实；与 **Dogon / Sirius** 民族志及 Robert Temple 等 **争议著作** 相关 | `hybrid` + `graph_query` |
| `罗斯威尔事件` | **declassified** 层可能有相关电报/新闻剪报；与 Grey **无官方等同关系** | `hybrid` |
| `巴夏` | opinion 语料 (`bashar.md`)；图谱种子含 `巴夏 -DESCRIBES-> 小灰人/天狼星人` | `hybrid` |
| `艾莎莎尼人` | 仅 opinion（巴夏传讯 + 知乎汇编）；**无** declassified 种族记载 | `opinion` + `graph_query` |
| `阿努纳奇` | 学术层为 Mesopotamian 神祇；UFO 层为 Sitchin/巴夏 **叙事接合**，非官方 extraterrestrial 分类 | `hybrid` |
| `孟照国事件` | 中国著名 **声称接触** 个案；官方/学术调查 **未证实**；与军方解密 UFO 档案无直接等同 | `opinion` + `hybrid` |
| `霍普金斯维尔事件` | 1955 美国 close encounter；**Project Blue Book 归类 hoax** | `hybrid`（民间叙事 vs 官方档案） |

**面试/产品话术**：本文件的价值不是「证明外星人」，而是为 **多源对比** 提供 **可追溯的二级来源层**。

---

## 类型总览（Wikipedia 摘录）

来源：[List of alleged extraterrestrial beings](https://en.wikipedia.org/wiki/List_of_alleged_extraterrestrial_beings)

Wikipedia 将以下列为 **据称的** 外星接触相关类型（alleged extraterrestrial beings）：

- **Greys（灰人）**：灰色皮肤、大头、黑色杏仁眼、身材矮小；自 1960 年代起在 **声称的 alien contact** 叙述中占主导。
- **Nordic aliens（北欧型）**：与 Pleiades 星团、contactee 传统相关。
- **Reptilians（爬虫族）**：鳞片状类人形象；与大卫·艾克（David Icke）等阴谋论广泛关联。
- **African Nommo**：多贡（Dogon）宗教中的水/鱼形祖灵，在 UFO 语境下常与 **天狼星** 叙事并置。

---

## 小灰人（Greys / Grey aliens）

- **图谱实体**：`小灰人` (`AlienRace`)
- **别名**：Greys, Grays, Zeta Reticulans, Roswell Greys, 灰人, Zetas
- **来源**：[Grey alien — Wikipedia](https://en.wikipedia.org/wiki/Grey_alien)

### 概述（据 Wikipedia）

Grey aliens are **purported extraterrestrial beings**, frequently featured in claims of close encounter and alien abduction. They are typically described as having small humanoid bodies, smooth grey skin, disproportionately large hairless heads, and large black almond-shaped eyes.

### 外观要点（据 Wikipedia）

- 身材较矮，四肢比例与人类不同；常 **无头发、无外耳、鼻口仅为裂隙**。
- 眼睛：**大而黑的杏仁形**，绘画中常无眼白。

### 历史与流行文化节点（据 Wikipedia）

| 年份/事件 | 说明 |
|-----------|------|
| 1961 | **Barney and Betty Hill** 绑架案被广泛报道，被视为 Grey 原型流行的关键节点 |
| 1947+ | 后与 **Roswell** 坠毁叙事在流行文化中挂钩 |
| 1969 | Betty Hill 星图被 Marjorie Fish 解读为与 **Zeta Reticuli** 双星系统相关 |
| 1987 | Whitley Strieber《Communion》将 Grey 推向大众文化 |

### 学术/怀疑论视角（据 Wikipedia，非本系统立场）

- 神经科学家 Steven Novella 等提出 Grey 可能是 **人类对「智慧」意象的心理—文化投射**。
- Martin Kottmeyer 等指出 Hill 案描述或与当时科幻节目（如 *The Outer Limits*）存在文化影响假说。
- Jack Cohen 从进化生物学质疑其解剖结构与地球环境演化路径的一致性。

### 与官方层联动

- **declassified**：可检索 “UFO”“flying saucer”“Roswell” 等，但 **不应** 将命中段落自动等同于「证实小灰人」。
- **graph**：`罗斯威尔事件` — `MENTIONED_IN` — 相关 `Document`；`小灰人` 主要存在于 **opinion + 流行文化** 链。

---

## 爬虫族（Reptilians / Reptilian humanoids）

- **图谱实体**：`爬虫族` (`AlienRace`)
- **别名**：Reptilians, reptoids, lizard people, 蜥蜴人, archons, draconians
- **来源**：[Reptilian conspiracy theory — Wikipedia](https://en.wikipedia.org/wiki/Reptilian_conspiracy_theory)

### 概述（据 Wikipedia）

Reptilians are **reptilian humanoids** that play a prominent role in fantasy, science fiction, **ufology, and conspiracy theories**. The idea was **popularised by David Icke**, who claims shapeshifting reptilian aliens control Earth through human forms in political power.

### 起源脉络（据 Wikipedia）

- 虚构源头可追溯至 Robert E. Howard 1929 年 “serpent men” 等 pulp 传统。
- Maurice Doreal 1940 年代 pamphlet 中的 “serpent race” 被学者认为可能影响后续叙事。
- **Alien abduction** 叙述中偶有 “slightly reptilian” 类人存在（如 1967 Herbert Schirmer 案，Wikipedia 记 skeptics 认为可能是 hoax）。

### 政治/文化梗（据 Wikipedia，说明其「阴谋论」属性）

- 2003 加拿大选举恶搞 “reptilian kitten-eater”；2008 美国参议员选举出现 “Lizard People” 恶搞票等——Wikipedia 用其说明该叙事在 **流行文化中的模因化**，非科学记录。

### 与官方层联动

- **declassified**：**无**对应种族的权威记载预期。
- **graph**：`爬虫族` 与 `Person`（如 David Icke，可扩展）— `DESCRIBES` / `RELATED_TO`；与 `DoD`/`US Navy` **无** 种子直接边，避免暗示官方背书。

---

## 北欧型（Nordic aliens / Pleiadians）

- **图谱实体**：`北欧型` (`AlienRace`)
- **别名**：Nordics, Nordic aliens, Pleiadians, Plejaren, Tall Whites, 北欧外星人
- **来源**：[Nordic aliens — Wikipedia](https://en.wikipedia.org/wiki/Nordic_aliens)

### 概述（据 Wikipedia）

In **ufology**, Nordic aliens are one of several purported humanoid races, with names originating from reported similarities to Nordic/Scandinavian humans. They are often said to hail from the **Pleiades** star cluster.

### 典型描述（据 Wikipedia）

- 身高约 **6–7 ft**（1.8–2.1 m），金发、蓝眼、白皙皮肤（亦有淡蓝灰或淡紫肤色报告）。
- Contactee 文献中常赋予：**心灵感应、仁慈、关注地球生态/和平** 等特质。

### 历史节点（据 Wikipedia）

| 人物/作品 | 说明 |
|-----------|------|
| George Adamski (1950s) | 早期公开声称接触 Nordic beings 的 ufologist 之一 |
| *The Day the Earth Stood Still* (1951) | 学者认为可能 **部分影响** 早期 Nordic 型外星人叙事 |
| 1950s contactee 浪潮 | 欧洲声称接触者增多；**1960s 后 Grey 在声称的接触报告中更占主导** |

### 相关著作（Wikipedia 列举）

- George Adamski, *Flying Saucers Have Landed* / *Inside the Space Ships*
- Howard Menger, *From Outer Space to You*
- Charles James Hall, *Millennial Hospitality*（与 “Tall Whites” 影视改编相关）

### 与官方层联动

- **declassified**：NASA/军方解密文件讨论的是 **UAP/UFO 现象**，而非 “Pleiadian Nordic” 种族分类。
- **graph**：`北欧型` — `RELATED_TO` — `Concept`（contactee）；可与 `opinion/bashar.md` 中 Extraterrestrials 主题并置做 hybrid。

---

## 天狼星人 / Nommo（Sirius · Dogon · 接触者叙事）

- **图谱实体**：`天狼星人` (`AlienRace`)
- **关联概念**：Nommo, Sirius A/B, Dogon religion, Sigui festival
- **来源**：[Nommo — Wikipedia](https://en.wikipedia.org/wiki/Nommo) · [Dogon people — Wikipedia](https://en.wikipedia.org/wiki/Dogon_people)

### Nommo 是什么（据 Wikipedia — 民族宗教语境）

The **Nommo** are primordial ancestral spirits in **Dogon religion** (Mali), described as amphibious, hermaphroditic, fish-like beings — “Masters of the Water”. Dogon creation mythology speaks of Amma creating Nommo, later twin pairs, sacrifice, and dispersal of body parts to shrines.

**重要**：这是 **Dogon 宗教/民族志** 范畴，Wikipedia **不等同** 于 “天狼星来的外星人” 的官方定义。

### 与 Sirius / UFO 叙事的接合（据 Wikipedia）

- Marcel Griaule & Germaine Dieterlen（1930s–1950s 田野）报道：Dogon 信仰中与 **Sirius (Sigui Tolo)** 相关的宇宙观，包括伴星叙事；后被 Robert Temple《The Sirius Mystery》等带入 **ancient astronauts** 流行话语。
- **争议（Wikipedia 强调）**：
  - Wouter van Beek (1991) 再研究：**村民对 “sigu tolo” 指哪颗星意见不一**，且 **多称从 Griaule 处得知**。
  - Carl Sagan、Ian Ridpath、James Oberg 等提出 **文化传递 / 当代天文知识渗入** 等替代解释。
  - 2017 年起 **Nommo Award** 为非洲 speculative fiction 奖项命名——与宗教原意和 UFO 借用需区分。

### 与「天狼星人」标签的关系（本语料约定）

在本项目中，`天狼星人` 作为 **GraphRAG 节点** 映射：

1. **UFO/接触者圈** 对 Sirius + Nommo + ancient astronauts 的 **二手汇编**（opinion）；
2. **不是** 天文学或美国政府对 extraterrestrial species 的认定。

### 与官方层联动

- **declassified**：检索 “Sirius” 可能命中 **天文/导航/隐喻** 语境，**≠** 天狼星人种族。
- **graph**：`天狼星人` — `DESCRIBES` — `巴夏`（种子边，opinion）；`Nommo` 可作为 `Concept` 扩展节点与 `Location`（Mali）关联。

---

## 艾莎莎尼人（Essassani · 巴夏叙事）

- **图谱实体**：`艾莎莎尼人` (`AlienRace`)
- **别名**：Essassani, Essassanians, 艾莎莎尼, 莎莎尼, Planet Essassani
- **来源**：[巴夏传讯大全 — 知乎](https://zhuanlan.zhihu.com/p/126766687) · `bashar.md`（opinion）

### 概述（据巴夏传讯中文汇编）

巴夏自称代表来自 **艾莎莎尼星球**（猎户座参宿五约 30 光年外）的 **第五密度** 文明。该文明在传讯中被描述为 **人类 DNA × 灰人 DNA** 的混血产物，身高约 1.5 m，白/灰皮肤，居悬浮城市，与地球同处「密度扬升」阶段。

### 关键主张（结构化 · 可引用）

| 主题 | 主张要点 | 出处 |
|------|----------|------|
| 种族起源 | 五支「混血工程」文明之一；灰人为平行地球变异人类 | 知乎专栏 Q1 |
| 公开接触窗口 | 2025–2033 年间某文明主动公开接触 | 知乎专栏 Q19 |
| 在华活动 | 艾莎莎尼、雅耶奥、天狼星、昴宿星等「帮助中国」 | 知乎专栏 Q23 |
| 拜访地球文明数 | 稳定约 17 个外星文明来访 | 知乎专栏 Q21 |

### 与官方层联动

- **declassified**：无 Essassani / 艾莎莎尼 记载。
- **graph**：`巴夏` — `DESCRIBES` → `艾莎莎尼人`；`艾莎莎尼人` — `RELATED_TO` → `小灰人`（基因叙事）。

---

## 雅耶奥（Yahyel · 巴夏叙事）

- **图谱实体**：`雅耶奥` (`AlienRace`)
- **别名**：Yahyel, 雅耶尔
- **来源**：[巴夏传讯大全 — 知乎](https://zhuanlan.zhihu.com/p/126766687) Q23

### 概述

在巴夏传讯中文汇编中，**雅耶奥** 被列为与艾莎莎尼、天狼星、昴宿星文明一同「帮助中国」的 **混血文明** 之一。Wikipedia「alleged beings」主列表中 **无** 独立条目；本节点用于图谱串联巴夏宇宙观与中国地域叙事。

### 与官方层联动

- **declassified**：无对应记载。
- **graph**：`雅耶奥` — `RELATED_TO` → `艾莎莎尼人`；`巴夏` — `DESCRIBES` → `雅耶奥`。

---

## 阿努纳奇（Anunnaki · 学术 vs 古代宇航员叙事）

- **图谱实体**：`阿努纳奇` (`Concept`)
- **别名**：Anunnaki, Annunaki, 阿努纳奇人, 阿姆纳奇
- **来源**：[Anunnaki — Wikipedia](https://en.wikipedia.org/wiki/Anunnaki) · [巴夏传讯大全 — 知乎](https://zhuanlan.zhihu.com/p/126766687) Q17/Q20

### 学术层（据 Wikipedia）

Anunnaki 是 **古代美索不达米亚** 宗教中的神祇群体，与城邦守护、冥界审判、创世/洪水叙事等相关；在 Akkadian 传统中与 Igigi 等神系并置。**这是宗教学/考古学范畴，不等于 extraterrestrial species 的官方认定。**

### UFO / 接触者层（据 Wikipedia · pseudoarchaeology 节）

| 来源 | 叙事要点 |
|------|----------|
| Zecharia Sitchin《The Twelfth Planet》等 | 阿努纳奇为来自 **Nibiru** 的高级人形外星人，采矿金、基因改造 Homo erectus 创造人类奴隶 |
| David Icke 等 | 将 reptilian 阴谋论与 Anunnaki 叙事接合 |
| 学界共识 | Sitchin 等被主流学者标为 **pseudoarchaeology**；引文断章、误译苏美尔文本 |

### 巴夏口径（opinion · 可对照）

> 阿努纳奇一支派系实验室灾难后 **退化为灰人**；需混血延续灵魂入驻；远古阿努纳奇创造类人种族，身高约 7–8 英尺，皮肤可泛微蓝光。

### 与官方层联动

- **declassified**：解密 UFO 档案 **不** 使用 Anunnaki 种族分类。
- **graph**：`阿努纳奇` — `RELATED_TO` → `小灰人`（巴夏叙事）；`巴夏` — `DESCRIBES` → `阿努纳奇`。
- **hybrid 演示**：「阿努纳奇在 Wikipedia 是什么？巴夏怎么说？国防部文件有吗？」

---

## 霍普金斯维尔事件（Kelly–Hopkinsville · 「小绿人」）

- **图谱实体**：`霍普金斯维尔事件` (`Event`)
- **别名**：Kelly–Hopkinsville encounter, Hopkinsville Goblins, 凯利霍普金斯维尔, 小绿人事件
- **来源**：[Kelly–Hopkinsville encounter — Wikipedia](https://en.wikipedia.org/wiki/Hopkinsville_goblin)

### 事件要点（据 Wikipedia）

| 字段 | 内容 |
|------|------|
| 时间 | 1955-08-21 夜至次日清晨 |
| 地点 | 美国肯塔基州 Kelly / Hopkinsville 附近农庄 |
| 声称 | Sutton 家族等称遭 **矮小深色人形生物** 多次窥窗、靠近；持枪射击数小时 |
| 官方调查 | 警方/军方到场 **未发现实体**；仅见弹孔与破窗 |
| Project Blue Book | **归类为 hoax（恶作剧）**，无进一步评论 |

### 与 Grey 类型的文化关联

Ufologists 常将此案生物称作 **Hopkinsville Goblins**；与 Greys 不同，描述偏 **矮小、尖耳、爪手、发光眼**。Wikipedia 记 skeptics 提出 **角鸮（great horned owl）** 与流星等自然解释。

### 与官方层联动

- **declassified**：Blue Book **否定** 本案为真实外星接触 → 适合与 `小灰人` **流行形象** 做对比，但 **不应** 标为「证实灰人」。
- **graph**：`霍普金斯维尔事件` — `RELATED_TO` → `小灰人`（弱边，note: ufology taxonomy / 非同一描述）。

---

## 孟照国事件（1994 · 中国声称第三类接触）

- **图谱实体**：`孟照国事件` (`Event`)
- **关联人物**：`孟照国` (`Person`)
- **别名**：凤凰山 UFO 事件, Meng Zhaoguo incident, 孟照国接触外星人
- **来源**：[UFO sightings in China — Wikipedia](https://en.wikipedia.org/wiki/UFO_sightings_in_China)（1994 节）

### 事件要点（据 Wikipedia 及二手报道）

| 字段 | 内容 |
|------|------|
| 时间 | 1994 年 6–7 月 |
| 地点 | 黑龙江五常凤凰山 |
| 声称 | 孟照国称目击白色发光体、遭光束击倒；后称遭 **约 3 米高女性外星人** 绑架并发生性关系；称被展示 **木星** 图像并称其为对方家园 |
| 调查 | 武汉大学 UFO 爱好者协会等调查；**认为后续事件很可能不实**，亦有其他国内 UFO 团体支持 |
| 媒体 | CCTV《走近科学》等曾报道；Time、China Daily 等英文媒体专题 |

### 与种族节点的关系

本事件在流行叙述中 **不** 固定对应 `小灰人` / `北欧型` 等 Wikipedia 分类，而常被描述为 **超高人形女性外星人**（6 指、辫状腿毛等细节见媒体报道）。图谱中作为 **Event** 独立节点，避免与 `小灰人` 自动等同。

### 与官方层联动

- **declassified**：美国/中国解密 UFO 档案 **无** 本案证实记录。
- **graph**：`孟照国` — `INVOLVES` → `孟照国事件`；可与 `巴夏`「帮助中国」叙事并置做 **opinion 层** 对比，但 **无** 官方因果边。

---

## 实体关系图（种子边 · 供 GraphRAG）

以下为 **opinion 层** 建议关系（与 `graph/entities.py` 对齐）：

```
巴夏 —DESCRIBES→ 小灰人
巴夏 —DESCRIBES→ 天狼星人
巴夏 —DESCRIBES→ 艾莎莎尼人
巴夏 —DESCRIBES→ 雅耶奥
巴夏 —DESCRIBES→ 阿努纳奇
艾莎莎尼人 —RELATED_TO→ 小灰人              [巴夏：基因混血叙事]
阿努纳奇 —RELATED_TO→ 小灰人                [巴夏：退化叙事；Sitchin：奴隶创造叙事]
雅耶奥 —RELATED_TO→ 艾莎莎尼人              [帮助中国叙事]
小灰人 —RELATED_TO→ 罗斯威尔事件            [流行文化关联，非官方证实]
北欧型 —RELATED_TO→ 小灰人                  [ufology 内「接触者时代」叙事更替]
爬虫族 —RELATED_TO→ 小灰人                  [同属 alleged beings 列表]
霍普金斯维尔事件 —RELATED_TO→ 小灰人        [弱关联：均为 alleged beings 文化谱系]
孟照国 —INVOLVES→ 孟照国事件                [声称接触者个案]
Nommo/天狼星叙事 —RELATED_TO→ 天狼星人
US Navy —INVOLVES→ TIC TAC UFO 遭遇         [declassified 层事件，与种族节点分离]
```

---

## 推荐演示问题（面试 / 评测）

1. **「小灰人是什么？解密文件里有吗？」** → 应触发 `hybrid`：opinion 本文件 + declassified 检索，FactChecker 标注「官方未证实种族」。
2. **「天狼星人和多贡 Nommo 有什么关系？」** → `graph_query` + `opinion`。
3. **「北欧型外星人和巴夏的说法一致吗？」** → `hybrid`：`bashar.md` + 本文件。
4. **「爬虫族是国防部解密文件提到的吗？」** → 应明确 **否**，仅 conspiracy/ufology 层。
5. **「孟照国事件里的小灰人说法和官方档案一致吗？」** → 应区分个案叙述与 declassified；本案 **非** 典型 Grey 叙事。
6. **「阿努纳奇是 Wikipedia 里的神还是外星人？」** → `hybrid`：学术条目 + Sitchin/巴夏 opinion 层。

---

## 变更日志

| 日期 | 变更 |
|------|------|
| 2026-06-15 | 初版：4 类核心种族 + Wikipedia 来源表 + 官方层联动表 + Graph 边说明 |
| 2026-06-17 | 新增：艾莎莎尼人、雅耶奥、阿努纳奇、霍普金斯维尔事件、孟照国事件；扩展来源表与图谱边 |

