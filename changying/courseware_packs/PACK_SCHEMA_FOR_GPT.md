# 长缨辅学全套互动课件包标准规范（GPT 批量生产投喂手册）

> **用途**：本规范专门用于让 **GPT（含图像生成能力）** 批量生产高质量的语/数/英学期 6/7 阶互动课件整包。
> 产出文件放入 `changying/courseware_packs/<pack_code>/` 并通过 `python scripts/validate_courseware_pack.py <pack_code>` 校验后，老师在 `/v1/store` 输入 16 位卡密即可**一键装课直接上大屏**！

---

## 一、目录结构规范

每个课件包独占一个文件夹（文件夹名必须与 `packCode` 一致）：

```text
changying/courseware_packs/
└── single-subject-semester/          # 与货架 packCode 一致（如 g5-math-2026-fall）
    ├── manifest.json                 # 必填：课件包清单（可内嵌 lessons 或引用 lessons/*.json）
    ├── lessons/                      # 推荐：按课时拆分的独立 JSON（GPT 逐课生成最稳）
    │   ├── lesson_01.json
    │   ├── lesson_02.json
    │   └── ...
    └── assets/                       # 可选：GPT 生成的高清配图（PNG/JPG/WebP）
        ├── l01_scene1.png
        └── l01_geo_triangle.png
```

---

## 二、JSON Schema 字段说明

### 1. `manifest.json`
```json
{
  "packCode": "single-subject-semester",
  "title": "五年级数学上册 16 节 6 阶互动课件整包",
  "subject": "数学",
  "grade": 5,
  "semester": "2026秋",
  "priceCents": 29900,
  "freeDemo": false,
  "summary": "16 节完整互动大屏课件 + 几何/情景配图 + 随堂例题，一键装课直接开讲。",
  "lessons": [
    "lessons/lesson_01.json",
    "lessons/lesson_02.json"
  ]
}
```

### 2. 单课时文件 `lessons/lesson_01.json`
```json
{
  "subject": "数学",
  "lessonNo": 1,
  "unit": "第一单元 · 小数乘法",
  "title": "第 1 课 · 小数乘整数的算理与竖式",
  "coreTarget": "理解小数乘整数转化为整数乘法的算理，掌握积的小数点定位方法。",
  "durationMin": 120,
  "teacherPlan": "1阶情景导入 → 2阶算理探究 → 3阶典型例题 → 4阶易错辨析 → 5阶分层练习 → 6阶总结复盘。",
  "pptOutline": ["情景导入", "算理探究", "例题精讲", "易错辨析", "分层巩固", "课堂总结"],
  "examples": [
    {
      "number": 1,
      "title": "例1 · 买风筝算总价",
      "problem": "每个蝴蝶风筝 3.5 元，买 3 个一共需要多少元？",
      "answer": "10.5 元",
      "steps": [
        "把 3.5 元化成 35 角。",
        "计算 35 × 3 = 105 角。",
        "再把 105 角化回元：10.5 元。"
      ]
    }
  ],
  "coursewarePages": [
    {
      "stageNo": 1,
      "page": 0,
      "title": "情景导入 · 公园买风筝",
      "goal": "从生活购物场景引出小数乘整数",
      "steps": [
        "观察单价 3.5 元，思考买 3 个怎么列式。",
        "尝试用连加与单位换算两种方式算出结果。"
      ],
      "answer": "3.5 × 3 = 10.5（元）"
    }
  ]
}
```

---

## 三、合规与质量红线（必须告知 GPT）

1. **严禁敏感词**：不得出现“应试专项”“强应试”“押题”“保分”“冲刺提分”等词，统一使用“素养阶段自测”“单元综合限时挑战”“薄弱点巩固”“掌握度提升”。
2. **配图说明**：由 GPT 生成的插画/配图需清晰无乱码中文文字（画面中尽量少文字，文字由大屏 HTML 渲染），建议 16:9 横图、单图压缩至 250KB 以内（WebP/JPG），以便老旧 iPad 秒开。
3. **答案与步骤分离**：每道例题的 `steps` 必须为 2–5 步启发式引导，不得把最终答案直接剧透在第一步。

---

## 四、直接复制给 GPT 的标准生产 Prompt

```text
你是长缨辅学小学互动课件总设计师。请根据我提供的教材/讲义内容，严格输出符合以下 JSON Schema 的单课时文件（UTF-8 纯 JSON，不要夹杂多余解释）：
- 必填字段：subject（数学/语文/英语）、lessonNo（整数）、unit、title、coreTarget、durationMin（90或120）、pptOutline（5-6项）、examples（2-4道典型例题，含 number/title/problem/answer/steps）、coursewarePages（按 stageNo 1~6 编排，每页含 stageNo/page/title/goal/steps/answer，例题页另含 problem）。
- 合规要求：严禁出现“应试”“提分”“押题”“保分”等敏感词，改用“素养自测”“薄弱点巩固”。
- 同时请为本课生成 1~2 张 16:9 温暖明亮儿童绘本/教学插画（画面不要出现中文文字，避免字体乱码），命名为 l{lessonNo:02d}_scene1.png。
```

---

## 五、入库前一键校验命令

将 GPT 生成的文件放入 `changying/courseware_packs/<pack_code>/` 后，在项目根目录运行：

```bash
python scripts/validate_courseware_pack.py starter-demo-pack
```

返回 `OK` 即可直接推送上线，老师在 `/v1/store` 输入卡密就能一键装课！
