"""Curated natural-language eval questions (v3 — end-user perspective).

Rules:
- Questions a UFO/UAP-curious member of the public would ask.
- No internal filenames (aliens.md, bashar.md), doc_ids, or corpus jargon.
- Focus on events, sightings, official statements, and popular narratives.
"""

from __future__ import annotations

DOC_TITLES: dict[str, str] = {
    "059uap00011": "格鲁吉亚 UFO 外交电报",
    "059uap00013": "墨西哥政治周报（含国会外星生命听证）",
    "341_110448_records_relating_to_the_collection_and_dissemination_of_intelligence_1948-1955-ts_cont_no.2_2-5300-2-5399": "1948–1955 情报档案",
    "59_214434_sp_16_7.18.1963": "1963 外星种族政策备忘录",
    "59_214434_sp_16_[7.18.1963]": "1963 外星种族政策备忘录",
    "65_hs1-101634279_100-de-18221_serial_844": "解密序列 844 情报文件",
    "dos-uap-d1-cable-1-papua-new-guinea-january-1985": "巴布亚新几内亚飞越查询电报",
    "dos-uap-d2-cable-2-kazakhstan-january-1994": "塔吉克斯坦飞行员 UFO 目击电报",
    "dow-uap-d50-email-correspondence-indopacom-april-2025": "印太司令部 UAP 邮件",
    "dow-uap-d51-email-correspondence-pacific-time-zone-march-2023": "2023 年太平洋时区 UAP 邮件",
    "nasa-uap-d2-apollo-17-transcript-1972": "阿波罗 17 号任务转录稿",
    "nasa-uap-d4-apollo-11-technical-crew-debriefing-1969": "阿波罗 11 号任务汇报",
    "nasa-uap-d5-apollo-17-crew-debriefing-for-science-1973": "阿波罗 17 号科学汇报",
    "nasa-uap-d6-apollo-17-technical-crew-debriefing-1973": "阿波罗 17 号技术汇报",
    "nasa-uap-d7-skylab-technical-crew-debriefing-1973": "天空实验室汇报",
    "serial-3_redacted": "Western US UAP 目击证词（serial-3）",
    "serial-4-redacted_redacted": "Western US UAP 目击证词（serial-4）",
    "serial_5_redacted_redacted": "Western US UAP 目击证词（serial-5）",
    "usper-statement-redacted": "USPER 声明（解密）",
    "western_us_event_slides_5.08.2026": "Western US Orbs 解密幻灯",
    "af-roswell-report-web": "空军罗斯威尔事件官方网页说明（Case Closed）",
    "bashar": "巴夏讲座观点",
    "aliens": "外星人种族常见说法汇编",
}

CURATED_FACT_CHECK: list[tuple[str, str, list[str]]] = [
    (
        "1947 年罗斯威尔坠毁事件，美国空军官方怎么说？",
        "空军网页说明：残骸来自 MOGUL 高空气球研究；外星人尸体说法可能源于人体模型、1956 KC-97 坠机与 1959 气球事故等被合并叙事；Case Closed。",
        ["af-roswell-report-web"],
    ),
    (
        "空军认为罗斯威尔事件的残骸是什么？",
        "官方结论为 Army Air Forces MOGUL 气球研究项目残骸，非外星飞船。",
        ["af-roswell-report-web"],
    ),
    (
        "罗斯威尔「外星人尸体」在官方报告里如何解释？",
        "可能来自 anthropomorphic test dummies（人体模型）、KC-97 坠机与气球事故等，多年活动被压缩到 1947 年 7 月叙事。",
        ["af-roswell-report-web"],
    ),
    (
        "格鲁吉亚上空 UFO 的外交电报里主要说了什么？",
        "059uap00011 电报主题 UFOS OVER GEORGIA，涉及俄方表态与外交场合对 UFO 的提及。",
        ["059uap00011"],
    ),
    (
        "墨西哥国会外星生命听证在解密文件里如何被提及？",
        "059uap00013 政治周报转述墨西哥国会关于外星生命的听证/证言报道。",
        ["059uap00013"],
    ),
    (
        "1963 年国务院备忘录如何看待太阳系存在外星智慧生命的可能？",
        "备忘录认为按科学共识在太阳系遇到外星智慧种族概率极低，但不应完全忽视。",
        ["59_214434_sp_16_7.18.1963", "59_214434_sp_16_[7.18.1963]"],
    ),
    (
        "巴布亚新几内亚上空高速飞行物，美国使馆问了什么？",
        "dos-uap-d1 使馆电报询问 1985 年 1 月巴布亚新几内亚上空高速飞行器飞越情况。",
        ["dos-uap-d1-cable-1-papua-new-guinea-january-1985"],
    ),
    (
        "塔吉克斯坦飞行员报告的 UFO 目击发生在什么高度？",
        "dos-uap-d2 电报记录塔吉克航空首席飞行员等在 41000 英尺遭遇 UFO 的报告。",
        ["dos-uap-d2-cable-2-kazakhstan-january-1994"],
    ),
    (
        "阿波罗 17 号任务期间，有没有讨论过不明飞行物或异常观测？",
        "基于 d2 转录片段，未见明确 UFO 讨论；应如实说明语料是否命中相关内容。",
        ["nasa-uap-d2-apollo-17-transcript-1972"],
    ),
    (
        "Western US 地区 UAP 目击证词描述了什么样的物体？",
        "serial-3/4/5 证词描述线性/椭球/橙球体、金属色、强光等 UAP 特征。",
        ["serial-3_redacted", "serial-4-redacted_redacted", "serial_5_redacted_redacted"],
    ),
    (
        "2023 年 9 月美国西部 Orbs 事件在解密材料里涉及什么？",
        "western_us_event_slides 涉及 2023 年 9 月 Western US Orbs 相关 UAP 材料。",
        ["western_us_event_slides_5.08.2026"],
    ),
    (
        "印太司令部 2025 年 UAP 相关邮件讨论了什么？",
        "dow-uap-d50 为 INDOPACOM 2025 年 4 月 UAP 邮件通信解密记录。",
        ["dow-uap-d50-email-correspondence-indopacom-april-2025"],
    ),
    (
        "2023 年太平洋时区 UAP 相关邮件大致是什么内容？",
        "dow-uap-d51 为 2023 年 3 月太平洋时区 UAP 相关邮件解密记录。",
        ["dow-uap-d51-email-correspondence-pacific-time-zone-march-2023"],
    ),
    (
        "解密文件里有没有飞行员目击 UFO 的记录？",
        "有，如塔吉克斯坦飞行员 41000 英尺目击（dos-uap-d2）及 Western US 证词系列。",
        ["dos-uap-d2-cable-2-kazakhstan-january-1994", "serial-3_redacted"],
    ),
    (
        "国务院电报类解密文档主要涉及哪些地区？",
        "含格鲁吉亚、巴布亚新几内亚、哈萨克斯坦/塔吉克斯坦等使馆电报。",
        ["059uap00011", "dos-uap-d1-cable-1-papua-new-guinea-january-1985"],
    ),
    (
        "1963 年备忘录对「太空中的外星种族」持什么态度？",
        "认为在太阳系遇到外星智慧生命概率极低，但政策上不应完全排除。",
        ["59_214434_sp_16_7.18.1963"],
    ),
    (
        "USPER 声明解密文件大致讲什么？",
        "usper-statement-redacted 为解密后的 USPER 相关声明文本。",
        ["usper-statement-redacted"],
    ),
    (
        "1948–1955 情报档案涉及哪些冷战时期活动？",
        "341_110448 档案涉及 USAFE、情报收集与传播等记录。",
        ["341_110448_records_relating_to_the_collection_and_dissemination_of_intelligence_1948-1955-ts_cont_no.2_2-5300-2-5399"],
    ),
    (
        "解密序列 844 情报文件与 UFO 有关吗？",
        "65_hs1 属已入库 declassified 情报序列文件，需据正文说明与 UFO/UAP 关联程度。",
        ["65_hs1-101634279_100-de-18221_serial_844"],
    ),
    (
        "NASA 阿波罗任务解密材料里有没有 UAP 相关讨论？",
        "语料含 Apollo 11/17 汇报与转录；是否讨论 UAP 需据检索片段如实回答。",
        ["nasa-uap-d4-apollo-11-technical-crew-debriefing-1969", "nasa-uap-d2-apollo-17-transcript-1972"],
    ),
    (
        "天空实验室任务汇报解密文件与 UFO 有关系吗？",
        "nasa-uap-d7 为 Skylab 1973 技术汇报；是否提及 UAP 需据正文。",
        ["nasa-uap-d7-skylab-technical-crew-debriefing-1973"],
    ),
    (
        "1994 年 GAO 为什么要查罗斯威尔事件？",
        "应国会成员请求，查空军及其他机构是否掌握 1947 年罗斯威尔外星飞船与乘员信息。",
        ["af-roswell-report-web"],
    ),
    (
        "MOGUL 项目在罗斯威尔官方叙事里是什么？",
        "空军认定 1947 年残骸来自 MOGUL 高空气球研究项目。",
        ["af-roswell-report-web"],
    ),
    (
        "Western US Orbs 证词里物体有什么颜色和形状特征？",
        "证词描述金属色、椭球/线性、橙红光球等特征（serial 系列）。",
        ["serial-3_redacted", "western_us_event_slides_5.08.2026"],
    ),
    (
        "墨西哥政治周报除了 UFO 还涉及什么？",
        "059uap00013 为政治周报，含国会外星生命听证转述等条目。",
        ["059uap00013"],
    ),
    (
        "国防部解密邮件与国务院电报在主题上有什么不同？",
        "DoW 邮件（d50/d51）偏军方 UAP 通信；国务院电报偏外交/使馆查询。",
        ["dow-uap-d50-email-correspondence-indopacom-april-2025", "059uap00011"],
    ),
    (
        "罗斯威尔官方报告有没有说发现外星飞船？",
        "没有；空军结论为气球研究残骸，Case Closed。",
        ["af-roswell-report-web"],
    ),
    (
        "塔吉克斯坦 UFO 目击报告里涉及哪些航空人员？",
        "dos-uap-d2 记录塔吉克航空首席飞行员等在高空遭遇 UFO 的报告。",
        ["dos-uap-d2-cable-2-kazakhstan-january-1994"],
    ),
    (
        "1963 年备忘录是哪个部门发出的？",
        "国务院国际科学事务相关备忘录（59_214434 系列）。",
        ["59_214434_sp_16_[7.18.1963]"],
    ),
    (
        "阿波罗 11 号解密汇报与 UFO 目击有关吗？",
        "nasa-uap-d4 为 Apollo 11 技术汇报；是否提及 UAP 需据正文片段。",
        ["nasa-uap-d4-apollo-11-technical-crew-debriefing-1969"],
    ),
    (
        "Western US 2023 年 UAP 材料里有没有官方配图？",
        "western_us_event_slides 含 2023 年 9 月 Western US Orbs 相关解密幻灯与配图。",
        ["western_us_event_slides_5.08.2026"],
    ),
    (
        "罗斯威尔事件中「人体模型」说法是什么意思？",
        "空军称新墨西哥沙漠所见「外星人」实际为高空科学气球搭载的人体测试模型。",
        ["af-roswell-report-web"],
    ),
    (
        "格鲁吉亚 UFO 电报与俄方表态有什么关系？",
        "059uap00011 涉及俄方否认轰炸及外交场合 UFO 讽喻误报等。",
        ["059uap00011"],
    ),
    (
        "印太司令部 UAP 邮件是哪一年的？",
        "dow-uap-d50 为 2025 年 4 月 INDOPACOM UAP 邮件通信。",
        ["dow-uap-d50-email-correspondence-indopacom-april-2025"],
    ),
    (
        "1947 年罗斯威尔与 1956 年 KC-97 事故在官方报告里怎么联系？",
        "空军称「外星人尸体」叙事可能混入了 1956 KC-97 坠机致 11 人遇难等独立事件。",
        ["af-roswell-report-web"],
    ),
    (
        "巴布亚新几内亚飞越查询发生在哪年哪月？",
        "1985 年 1 月使馆电报查询高空高速飞越。",
        ["dos-uap-d1-cable-1-papua-new-guinea-january-1985"],
    ),
    (
        "解密文件里有没有关于「外星生命」的官方政策讨论？",
        "1963 年国务院备忘录讨论太阳系外星智慧生命可能性。",
        ["59_214434_sp_16_7.18.1963"],
    ),
    (
        "Western US 三名执法人员目击的事件发生在什么时候？",
        "2023 年 9 月 Western US Orbs 相关材料（western_us_event_slides）。",
        ["western_us_event_slides_5.08.2026"],
    ),
    (
        "罗斯威尔官方调查是否找到外星飞船记录？",
        "空军称 exhaustive search 未发现 extraterrestrial vehicle 记录；残骸为 MOGUL。",
        ["af-roswell-report-web"],
    ),
    (
        "哈萨克斯坦/塔吉克斯坦 UFO 目击与民航有什么关系？",
        "dos-uap-d2 记录塔吉克航空飞行员在 41000 英尺的 UFO 报告。",
        ["dos-uap-d2-cable-2-kazakhstan-january-1994"],
    ),
    (
        "美国解密 UAP 材料里有没有 NASA 任务相关的内容？",
        "有 Apollo 11/17、Skylab 等 NASA 任务汇报与转录解密文件。",
        ["nasa-uap-d4-apollo-11-technical-crew-debriefing-1969", "nasa-uap-d7-skylab-technical-crew-debriefing-1973"],
    ),
]

CURATED_OPINION: list[tuple[str, str, list[str]]] = [
    (
        "巴夏是谁？主要讲什么？",
        "巴夏（Bashar/Darryl Anka）传讯体系，属观点/流派，非官方证实。",
        ["bashar"],
    ),
    (
        "网上常说的「小灰人」外星人一般长什么样？",
        "常见描述：灰色皮肤、大头、黑色杏仁眼、瘦小身材；属 ufology 流行叙述。",
        ["aliens"],
    ),
    (
        "爬虫族外星人在流行说法里有什么特征？",
        "人形爬虫外貌，常与阴谋论关联；非官方证实。",
        ["aliens"],
    ),
    (
        "北欧型外星人和 Pleiadians 是什么关系？",
        "ufology 中北欧型常关联 Pleiades 与 contactee 传统；金发蓝眼人形描述。",
        ["aliens"],
    ),
    (
        "天狼星人与 Dogon 部落传说有什么联系？",
        "流行叙述将 Nommo/Dogon 与天狼星叙事并置；官方解密文件不证实。",
        ["aliens"],
    ),
    (
        "艾莎莎尼人在巴夏叙事里是什么来历？",
        "被描述为人类与灰人混血文明，属巴夏观点叙事。",
        ["bashar", "aliens"],
    ),
    (
        "霍普金斯维尔「小绿人」事件讲了什么？",
        "1955 年 Kelly–Hopkinsville 目击叙事，属 ufology/流行文化条目。",
        ["aliens"],
    ),
    (
        "孟照国事件在中文 UFO 社区里怎么说？",
        "1994 年中国声称第三类接触的叙述，属二手/观点来源。",
        ["aliens"],
    ),
    (
        "阿努纳奇在古代宇航员叙事里指什么？",
        "区分学术 Mesopotamian 研究与古代宇航员阴谋叙事；属观点/争议。",
        ["aliens"],
    ),
    (
        "巴夏对 2026 或 2027 年有什么预言式说法？",
        "bashar 语料含 2026–2027 时间窗口与集体意识转变叙述（观点/流派）。",
        ["bashar"],
    ),
    (
        "「开放接触」在巴夏说法里是什么意思？",
        "含开放接触、意识进化等灵性叙事，非官方政策。",
        ["bashar"],
    ),
    (
        "雅耶奥（Yahyel）是什么外星文明？",
        "巴夏叙事中的混血文明之一，属观点来源。",
        ["bashar", "aliens"],
    ),
    (
        "小灰人和罗斯威尔事件在流行文化里怎么关联？",
        "ufology 常将 Grey 形象与 Roswell 叙事挂钩；官方解密层无等同关系。",
        ["aliens"],
    ),
    (
        "Reptilians 和爬虫族是同一个概念吗？",
        "流行语料中常指同一 ufology 种族类型（reptoid/reptilians）。",
        ["aliens"],
    ),
    (
        "北欧型外星人典型外貌是什么？",
        "金发蓝眼、人形外貌，常见于 contactee 叙述。",
        ["aliens"],
    ),
    (
        "巴夏提到的外星种族有哪些名字？",
        "含艾莎莎尼、雅耶奥等，与常见种族条目交叉。",
        ["bashar", "aliens"],
    ),
    (
        "这些灵性频道或 UFO 传说能当作政府解密证据吗？",
        "不能；应标注为观点/流派，与 declassified 官方层级分离。",
        ["bashar", "aliens"],
    ),
    (
        "Essassani 星球在传讯叙事里是什么？",
        "艾莎莎尼（Essassani）为巴夏叙事中的混血文明来源。",
        ["bashar", "aliens"],
    ),
    (
        "霍普金斯维尔和孟照国事件属于同一类叙述吗？",
        "均属接触/目击类流行叙事，标注为观点/二手来源。",
        ["aliens"],
    ),
    (
        "网上关于外星种族的汇总可信吗？",
        "多为 Wikipedia/ufology 摘录，文件声明非国防部证实，属观点/流派。",
        ["aliens"],
    ),
    (
        "巴夏关于凤凰城之光有什么说法？",
        "bashar 传讯提及凤凰城之光等事件，属观点层非官方记录。",
        ["bashar"],
    ),
    (
        "小灰人形象是从什么时候开始流行的？",
        "流行叙述常指向 1960 年代 Hill 绑架案等节点；属 ufology 史学。",
        ["aliens"],
    ),
    (
        "天狼星人说法有官方解密文件支持吗？",
        "官方解密文件通常不证实；多与民族志/争议著作相关。",
        ["aliens"],
    ),
    (
        "巴夏叙事和 Wikipedia 式 UFO 条目有什么区别？",
        "bashar 为讲座/传讯；种族条目为结构化 ufology 汇编；均属 opinion。",
        ["bashar", "aliens"],
    ),
    (
        "如果问「外星人是否存在」，系统里的观点层会怎么回答？",
        "应区分官方解密（政策/目击记录）与观点/流派（巴夏、流行种族叙述）。",
        ["bashar", "aliens"],
    ),
]

CORPUS_META_QUESTIONS: list[tuple[str, str, list[str]]] = [
    (
        "你能帮我查哪些类型的 UFO 资料？",
        "本系统覆盖三类语料：一是美国官方解密文件（战争部/国防部邮件、国务院电报、NASA 阿波罗任务材料、"
        "Western US 执法人员目击证词、空军罗斯威尔《Case Closed》网页说明等）；二是观点/流派文本"
        "（巴夏讲座传讯记录、常见外星种族说法汇编），属非官方证实来源；三是 war.gov / NASA / FBI 发布的"
        "官方 UAP 图片，可做多模态检索。系统会按「官方解密」与「观点/流派」标注可信度层级。",
        ["inventory_declassified", "inventory_opinion"],
    ),
    (
        "系统里有哪些美国官方解密文档？",
        "declassified 语料包含：国务院外交电报（格鲁吉亚 UFO、巴布亚新几内亚飞越查询、塔吉克/哈萨克斯坦飞行员"
        "目击、墨西哥政治周报中的外星生命听证）、1963 年国务院《太空外星种族问题》政策备忘录、NASA 阿波罗 11/17 与"
        "天空实验室任务汇报与转录、国防部（DoW）2023–2025 年 UAP 邮件通信、Western US Orbs 执法人员证词，以及"
        "美国空军《罗斯威尔报告：结案》网页说明。这些均为官方发布或解密的一手记录。",
        ["inventory_declassified"],
    ),
    (
        "除了政府文件，还有没有别的信息来源？",
        "有。除官方解密文件外，系统还收录了「观点/流派」语料，包括巴夏（Darryl Anka 传讯）讲座记录，以及"
        "汇编自 Wikipedia/ufology 的常见外星种族说法（小灰人、爬虫族、北欧型、天狼星人等）。这些内容属民间叙述与"
        "争议观点，非美国战争部/国防部证实，不能当作官方证据。此外还有 war.gov/NASA/FBI 发布的官方 UAP 解密图片。",
        ["inventory_opinion", "inventory_multimodal"],
    ),
    (
        "你能回答关于外星文明的问题吗？",
        "可以。系统既能检索观点/流派层的外星种族与文明条目（如小灰人、爬虫族、艾莎莎尼人、雅耶奥等，多为 ufology"
        "或传讯叙述），也能检索官方解密记录（如 1963 年国务院备忘录对太阳系外星智慧生命概率的政策评估、墨西哥国会"
        "外星生命听证的外交转述）。回答时会明确区分「官方解密」与「观点/流派」两个可信度层级，避免把民间说法当成官方结论。",
        ["inventory_opinion", "inventory_declassified"],
    ),
    (
        "有没有美国官方发布的 UAP 照片可以查？",
        "有。系统收录了 war.gov/NASA/FBI 发布的官方 UAP 解密图片，包括 2023 年 9 月椭球体 UAP 现场合成图（FBI 实验室"
        "渲染叠加）、FBI 对 2022 年科罗拉多斯普林斯夏延山土豆形乳白色 UAP 的法医数字渲染图，以及 NASA 阿波罗 12（1969）"
        "与阿波罗 17（1972）任务的真实太空摄影，可通过多模态 CLIP 检索按形状、年代与机构查询。",
        ["inventory_multimodal"],
    ),
]

MULTIMODAL_QUESTIONS: list[tuple[str, str, list[str]]] = [
    (
        "有没有椭球形的官方 UAP 图片？",
        "有。2024-04-30 合成示意图（source: western_us_event_slides）呈现 2023 年 9 月多名目击者报告的"
        "青铜色金属椭球体 UAP：物体从天空强光中显现，长约 130–195 英尺，随即瞬间消失。该图为战争部官方 UAP 解密素材，"
        "由 FBI 实验室在实景照片上叠加渲染，manifest 形状标注为 ellipsoid（椭球体）。",
        ["western_us_event_slides_5.08.2026"],
    ),
    (
        "有没有近几年拍的现代官方 UAP 图像？不要阿波罗那种老照片",
        "有两张较新的官方素材：一是 2023 年 9 月椭球体 UAP 合成示意图（战争部/FBI 实验室渲染，青铜色金属椭球体，"
        "130–195 英尺）；二是 FBI 对 2022 年科罗拉多斯普林斯夏延山附近目击的数字渲染图（静止的土豆形乳白色 UAP，"
        "表面鳞片状面板缓慢波动，约两分钟后无阴影消失）。相比之下 NASA 阿波罗 12/17 影像为 1969–1972 年的旧照片。",
        ["western_us_event_slides_5.08.2026", "FBI-UAP-D002_FD-1057_Unresolved-UAP-Report_ColoradoSprings_2022"],
    ),
    (
        "2023 年 9 月那次 UAP 目击有相关图片吗？",
        "有。图片为现场实景照片叠加 FBI 实验室渲染的合成示意图，依据 2023 年 9 月多名目击者的一致描述绘制：一个青铜色"
        "金属椭球体从天空强光中材料化般显现，长约 130–195 英尺，随后瞬间消失。属战争部官方 UAP 解密材料，"
        "对应 Western US Orbs 幻灯语料。",
        ["western_us_event_slides_5.08.2026"],
    ),
    (
        "科罗拉多斯普林斯 2022 年那次 UAP 目击有官方图像吗？",
        "有。FBI 出具了法医数字渲染图（编号 D003），配合 FD-1057 报告（D002）：一名前美军情报军官及同组人员在晴朗天气"
        "（约 50°F）目击夏延山附近一个静止的土豆形、乳白色 UAP；其表面面板以缓慢、非对称的波状移动，约两分钟后消失且不留阴影。"
        "该图基于 2024 年 7 月法医素描访谈重建，属 FBI/战争部官方解密素材。",
        ["FBI-UAP-D002_FD-1057_Unresolved-UAP-Report_ColoradoSprings_2022"],
    ),
    (
        "官方 UAP 图片都来自哪些机构？",
        "主要来自美国战争部（Department of War）联合 NASA 与 FBI 发布：2023 椭球体合成图由战争部发布、FBI 实验室做图形叠加；"
        "2022 科罗拉多斯普林斯渲染图由 FBI 法医绘制；阿波罗 12/17 太空摄影由战争部/NASA 发布。均属官方解密层素材，"
        "可在 war.gov UAP 披露页查得来源链接。",
        ["western_us_event_slides_5.08.2026"],
    ),
    (
        "有没有阿波罗任务的官方太空照片？",
        "有。manifest 收录了战争部/NASA 发布的阿波罗 12 号任务真实太空摄影（1969，多张 vm1–vm5）与阿波罗 17 号任务"
        "月球任务摄影（1972，vm6），均为 UAP 解密材料中的真实航天影像，而非艺术合成或示意图。",
        ["nasa-uap-d4-apollo-11-technical-crew-debriefing-1969"],
    ),
    (
        "有没有雪茄形状的 UFO 官方照片？",
        "目前 manifest 中没有任何标注为「雪茄形（cigar）」的官方图片。已有形状标注仅包括 2023 年的椭球体（ellipsoid）"
        "与 2022 年 FBI 渲染的土豆形（potato）；阿波罗 12/17 影像为真实太空摄影，未标注特定飞行器形状，也不是雪茄形示意图。",
        ["western_us_event_slides_5.08.2026"],
    ),
    (
        "NASA 阿波罗任务的解密图像是真实摄影还是示意图？",
        "是真实摄影。manifest 明确说明阿波罗 12（1969）与阿波罗 17（1972）图像为战争部/NASA 发布的真实阿波罗计划航天"
        "摄影（authentic Apollo program spaceflight image），并非艺术家合成图或雪茄形飞行器插画。",
        ["nasa-uap-d4-apollo-11-technical-crew-debriefing-1969"],
    ),
    (
        "美国官方解密图片里出现过哪些 UAP 形状？",
        "按 manifest 标注，官方 UAP 图片出现过两种明确形状：2023 年 9 月的椭球体（ellipsoid，青铜色金属，130–195 英尺）"
        "与 2022 年科罗拉多斯普林斯的土豆形（potato，乳白色，表面鳞片状面板波动）。阿波罗 12/17 影像为真实太空摄影，"
        "未标注具体飞行器形状。当前没有雪茄形等其他形状的官方标注图。",
        ["western_us_event_slides_5.08.2026", "FBI-UAP-D002_FD-1057_Unresolved-UAP-Report_ColoradoSprings_2022"],
    ),
    (
        "FBI 有没有参与制作官方 UAP 图像？",
        "有。FBI 在两处参与：其一，在 2023 年 9 月椭球体 UAP 的现场实景照片上，由 FBI 实验室（FBI Laboratory）叠加图形渲染，"
        "还原目击者描述；其二，FBI 法医绘制了 2022 年科罗拉多斯普林斯夏延山土豆形乳白色 UAP 的数字渲染图（D003），"
        "配合 FD-1057 报告。两者均为官方解密素材。",
        ["western_us_event_slides_5.08.2026", "FBI-UAP-D002_FD-1057_Unresolved-UAP-Report_ColoradoSprings_2022"],
    ),
]

GRAPH_QUESTIONS: list[tuple[str, str, list[str]]] = [
    (
        "哪些解密文件提到过格鲁吉亚 UFO 事件？",
        "059uap00011 国务院电报记录 UFOS OVER GEORGIA。",
        ["059uap00011"],
    ),
    (
        "罗斯威尔事件在官方解密材料里对应哪份文档？",
        "af-roswell-report-web 空军 Case Closed 网页说明。",
        ["af-roswell-report-web"],
    ),
    (
        "Western US Orbs 事件对应哪些解密材料？",
        "western_us_event_slides 等 DoW 解密材料。",
        ["western_us_event_slides_5.08.2026"],
    ),
    (
        "墨西哥国会外星生命听证涉及哪些文档？",
        "059uap00013 政治周报。",
        ["059uap00013"],
    ),
    (
        "巴布亚新几内亚飞越查询对应哪份电报？",
        "dos-uap-d1 1985 年 1 月使馆电报。",
        ["dos-uap-d1-cable-1-papua-new-guinea-january-1985"],
    ),
    (
        "1963 外星种族政策备忘录是哪份文件？",
        "59_214434 国务院备忘录系列。",
        ["59_214434_sp_16_7.18.1963"],
    ),
    (
        "印太司令部 UAP 邮件在哪份文档？",
        "dow-uap-d50 2025 年 4 月邮件。",
        ["dow-uap-d50-email-correspondence-indopacom-april-2025"],
    ),
    (
        "塔吉克斯坦飞行员 UFO 目击对应哪份电报？",
        "dos-uap-d2 1994 年 1 月使馆电报。",
        ["dos-uap-d2-cable-2-kazakhstan-january-1994"],
    ),
    (
        "小灰人这种说法和哪些文档或条目相关？",
        "观点层 aliens/bashar 条目；官方层罗斯威尔网页（无 Grey 证实）。",
        ["aliens", "af-roswell-report-web"],
    ),
    (
        "NASA 阿波罗解密文档有哪些已入库？",
        "nasa-uap-d4/d5/d6/d2 等 Apollo 11/17 材料。",
        ["nasa-uap-d4-apollo-11-technical-crew-debriefing-1969"],
    ),
]

HYBRID_QUESTIONS: list[tuple[str, str, list[str]]] = [
    (
        "罗斯威尔官方说法和网上小灰人形象有什么不同？",
        "官方：MOGUL 气球+人体模型误认；流行文化：Grey 外星人叙事；不可等同。",
        ["af-roswell-report-web", "aliens"],
    ),
    (
        "墨西哥国会听证与北欧型外星人流行说法有何不同？",
        "官方为政治周报转述；北欧型为 ufology 观点叙述。",
        ["059uap00013", "aliens"],
    ),
    (
        "解密文件中的 UFO 目击与巴夏说法有何差异？",
        "declassified 为外交/解密记录；巴夏为灵性讲座观点。",
        ["059uap00011", "bashar"],
    ),
    (
        "1963 国务院备忘录与「小灰人」流行形象如何对照？",
        "备忘录讨论外星生命政策；小灰人为 ufology 条目，非官方种族证实。",
        ["59_214434_sp_16_7.18.1963", "aliens"],
    ),
    (
        "Western US Orbs 官方材料与巴夏说法有何不同？",
        "DoW 解密幻灯 vs 巴夏讲座观点，语料层级不同。",
        ["western_us_event_slides_5.08.2026", "bashar"],
    ),
    (
        "空军罗斯威尔结论和阴谋论里的外星人尸体说法一样吗？",
        "不一样；空军 Case Closed 否认外星飞船/尸体，解释为人类模型与事故混淆。",
        ["af-roswell-report-web", "aliens"],
    ),
    (
        "官方 Apollo 影像与 UFO 阴谋论说法一致吗？",
        "Apollo 为任务摄影解密；阴谋论属 opinion，不可等同。",
        ["nasa-uap-d4-apollo-11-technical-crew-debriefing-1969", "bashar"],
    ),
    (
        "天狼星人流行说法有国务院解密文件 backing 吗？",
        "官方解密通常不证实；天狼星叙事多在观点/民族志条目。",
        ["aliens", "59_214434_sp_16_7.18.1963"],
    ),
]


def doc_title(doc_id: str, metadata: dict | None = None) -> str:
    if doc_id in DOC_TITLES:
        return DOC_TITLES[doc_id]
    if metadata and metadata.get("subject"):
        subj = str(metadata["subject"])
        if len(subj) > 60:
            subj = subj[:57] + "…"
        return subj
    return doc_id
