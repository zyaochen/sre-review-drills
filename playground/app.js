/* ==========================================================================
   SRE 架构评审与故障推演 · 手绘交互游乐场 · Modules（50 题全量覆盖）
   8 个模块：
     01–05  五个评审阶段抽题台（每阶段 10 道题，覆盖 DRILL-01..DRILL-10 全部 50 题）
     06     全书 50 题随机抽题排练（跨 5 阶段模拟 60 分钟架构评审 / 技术面试）
     07     全书高频 10 类致命反模式总图谱（A1–A10，精确计数与题号反查）
     08     11 章全景剧场（5 阶段 × 11 章，点击节点直达对应阶段抽题台）
   全部 50 题简报、calc/01..10.py 定量口径、三档标尺与 A1–A10 反查均由
   tools/export_playground_data.py 确定性导出至 playground/data/drills_50.json。
   ========================================================================== */
(function () {
  "use strict";

  const PG = window.PG;
  const { appState, awardBadge } = PG;
  const {
    $, esc, toneVar,
    sketchLine, sketchArrow, sketchRect, sketchCircle,
    svgText, wrapSvg,
    renderStatusCard, renderExplainer,
    setCaption, setPlaybackUI, stopPlayback,
  } = PG;

  const STAGE_NAMES = [
    null,
    "全局容灾与边界",
    "数据面与有状态",
    "控制回路与运行时",
    "平台、安全与观测",
    "物理设施与 AI 基础设施",
  ];
  const STAGE_TONES = [null, "red", "purple", "amber", "teal", "green"];
  const STAGE_BADGES = [null, "stage1", "stage2", "stage3", "stage4", "stage5"];

  function getQuestions() {
    return (appState.traces && Array.isArray(appState.traces.questions)) ? appState.traces.questions : [];
  }

  function getAntiPatterns() {
    return (appState.traces && Array.isArray(appState.traces.anti_patterns)) ? appState.traces.anti_patterns : [];
  }

  function wrapLines(text, maxChars, maxLines) {
    const lines = [];
    let rem = String(text || "");
    while (rem.length > 0 && lines.length < maxLines) {
      if (rem.length <= maxChars) {
        lines.push(rem);
        break;
      }
      if (lines.length === maxLines - 1) {
        lines.push(rem.slice(0, maxChars - 1) + "…");
        break;
      }
      lines.push(rem.slice(0, maxChars));
      rem = rem.slice(maxChars);
    }
    return lines;
  }

  function questionCardSvg(q, revealR2) {
    const W = 780, H = 390;
    let svg = "";
    const stageTone = STAGE_TONES[q.stage] || "blue";
    svg += sketchRect(36, 38, W - 72, H - 72, {
      seed: `qc-${q.id}`, fill: "var(--paper-card)", stroke: toneVar(stageTone, "stroke"), width: 2.4, shadow: true, rx: 10,
    });
    // 左上章节 chip
    svg += sketchRect(56, 18, 152, 26, { seed: `qc-chip-${q.id}`, fill: toneVar(stageTone, "fill"), stroke: toneVar(stageTone, "stroke"), rx: 6 });
    svg += svgText(132, 36, `${q.chapter} · ${q.id.toUpperCase()}`, { size: 10.5, mono: true, weight: 800, fill: toneVar(stageTone, "text") });
    // 右上反模式 chip
    const apShort = q.antiPattern.length > 14 ? q.antiPattern.slice(0, 13) + "…" : q.antiPattern;
    svg += sketchRect(W - 236, 18, 180, 26, { seed: `qc-ap-${q.id}`, fill: "var(--red-fill)", stroke: "var(--red-stroke)", rx: 6 });
    svg += svgText(W - 146, 36, apShort, { size: 10.5, weight: 800, fill: "var(--red-text)" });
    // 标题
    const titleLines = wrapLines(q.title, 34, 2);
    titleLines.forEach((ln, i) => {
      svg += svgText(W / 2, 76 + i * 24, ln, { size: 17, weight: 900, fill: "var(--ink)" });
    });
    // 简报
    const briefLines = wrapLines(q.brief, 58, 3);
    briefLines.forEach((ln, i) => {
      svg += svgText(W / 2, 134 + i * 19, ln, { size: 11.5, fill: "var(--ink-muted)" });
    });
    // R2 快速量级估算盒
    svg += sketchRect(72, 206, W - 144, 114, {
      seed: `qc-r2-${q.id}`,
      fill: revealR2 ? "var(--green-fill)" : "var(--paper-bg)",
      stroke: revealR2 ? "var(--green-stroke)" : "var(--paper-border)",
      width: 2, dashed: true, rx: 8,
    });
    if (revealR2) {
      svg += svgText(92, 230, `R2 定量口径 · ${q.r2.label}`, { anchor: "start", size: 12, weight: 800, fill: "var(--green-text)" });
      const fLines = wrapLines(q.r2.formula, 68, 2);
      fLines.forEach((ln, i) => {
        svg += svgText(92, 250 + i * 17, ln, { anchor: "start", size: 10.5, mono: true, fill: "var(--green-text)" });
      });
      const cLines = wrapLines(`关键结论：${q.r2.correct}`, 56, 2);
      cLines.forEach((ln, i) => {
        svg += svgText(92, 286 + i * 17, ln, { anchor: "start", size: 11, fill: "var(--green-text)" });
      });
    } else {
      svg += svgText(W / 2, 252, "主持人追问（R1 止血 → R2 算术 → R3 根治）", { size: 12, weight: 800, fill: "var(--ink)" });
      const pLines = wrapLines(q.prompt, 56, 2);
      pLines.forEach((ln, i) => {
        svg += svgText(W / 2, 276 + i * 18, ln, { size: 11, fill: "var(--ink-muted)" });
      });
    }
    svg += svgText(W / 2, H - 46, `取数脚本：${q.calc}（${q.chapterTitle}）`, { size: 10, mono: true, fill: "var(--ink-muted)" });
    const apId = (q.antiPattern.match(/^A\d+/) || ["A1"])[0];
    svg += `<g class="svg-clickable" data-anti="${apId}"><rect x="${W - 236}" y="18" width="180" height="26" fill="transparent"/></g>`;
    return wrapSvg(W, H, svg);
  }

  function renderRubricBlock(q, revealed) {
    if (!revealed) {
      return `<div class="tla-diff-card" style="margin-top:12px;color:var(--ink-muted);font-size:12px">先口头推演 60 秒（5 分钟止血定界 + R2 信封背面算术），再点击右侧「翻开评分标尺与算术口径」自查 Pass / Strong / Staff 差距。</div>`;
    }
    const rows = [
      ["Pass", q.rubric.pass, "amber"],
      ["Strong", q.rubric.strong, "blue"],
      ["Staff", q.rubric.staff, "green"],
    ].map(([lvl, text, tone]) =>
      `<div class="rubric-row" style="display:flex;gap:8px;margin:7px 0;align-items:flex-start">
         <span class="stamp-badge" style="color:${toneVar(tone, "stroke")};min-width:56px;text-align:center">${lvl}</span>
         <span style="font-size:12px;color:var(--ink);flex:1;line-height:1.5">${esc(text)}</span>
       </div>`
    ).join("");
    return `<div class="tla-diff-card" style="margin-top:12px"><div class="panel-heading"><span>三档评估标尺（Pass / Strong / Staff）</span></div>${rows}<div style="font-size:11px;color:var(--ink-muted);margin-top:8px">一票降档红线：若命中 ${esc(q.antiPatterns.join(" / "))} 且经主持人一次提示仍坚持，不得评 Strong/Staff。</div></div>`;
  }

  /* -- Tabs 0..4: 五个评审阶段（每阶段 10 题，共 50 题全覆盖） -- */

  function buildStageTab(stageNum) {
    return {
      idx: 0,
      revealLevel: "q",
      render() {
        const stageQs = getQuestions().filter((q) => q.stage === stageNum);
        if (!stageQs.length) {
          $("stage-title").textContent = `阶段 ${stageNum} · ${STAGE_NAMES[stageNum]}`;
          $("stage-host").innerHTML = `<div class="event-strip alert">正在加载 50 题推演数据集 <code>./data/drills_50.json</code>…</div>`;
          return;
        }
        const curIdx = ((this.idx % stageQs.length) + stageQs.length) % stageQs.length;
        const q = stageQs[curIdx];
        const revealed = this.revealLevel === "rubric";

        $("stage-host").innerHTML = questionCardSvg(q, revealed) + renderRubricBlock(q, revealed);
        setCaption(`阶段 ${stageNum}（${STAGE_NAMES[stageNum]}）第 ${curIdx + 1}/${stageQs.length} 题 · 「${q.title}」`, false);
        setPlaybackUI(curIdx, stageQs.length, true);
        $("stage-title").textContent = `阶段 ${stageNum} · ${STAGE_NAMES[stageNum]}（10 题全量）`;
        $("stage-subtitle").textContent = `${q.chapter} · 共 ${stageQs.length} 道生产推演题，口径取自 calc/01–10.py`;
        $("stage-header-extra").innerHTML = `<span class="stamp-badge" style="color:${toneVar(STAGE_TONES[stageNum], "stroke")}">Q${curIdx + 1}/${stageQs.length}</span>`;

        $("invariant-panel").innerHTML = renderStatusCard(
          revealed ? "warn" : "ok",
          revealed ? "评分标尺与 R2 口径已揭晓" : "待推演（未翻答案）",
          q.id.toUpperCase(),
          [
            { label: "算术锚点", val: q.r2.value, cls: "green" },
            { label: "致命反模式", val: q.antiPattern, cls: "red" },
            { label: "阶段进度", val: `${curIdx + 1} / ${stageQs.length}`, cls: "blue" },
          ]
        );
        if (revealed) awardBadge(STAGE_BADGES[stageNum]);

        $("controls-panel").innerHTML = `
          <div class="panel-heading"><span>题目切换与标尺（10 题）</span></div>
          <div class="ctrl-group">
            <div class="btn-row" style="display:flex;gap:8px;flex-wrap:wrap">
              <button class="action-btn" data-dr-prev type="button">← 上一题</button>
              <button class="action-btn primary" data-dr-next type="button">下一题 →</button>
              <button class="action-btn" data-dr-rand type="button">本阶段随机</button>
            </div>
          </div>
          <div class="ctrl-group">
            <button class="action-btn ${revealed ? "primary" : ""}" data-dr-reveal type="button">${revealed ? "合上评分标尺" : "翻开评分标尺与算术口径"}</button>
          </div>
          <div class="ctrl-group">
            <div class="ctrl-label"><span>直达本阶段 10 道题</span></div>
            <div class="seg-control" style="flex-wrap:wrap">
              ${stageQs.map((sq, i) => `<button class="seg-btn ${i === curIdx ? "active" : ""}" data-dr-jump="${i}" type="button">${sq.id}</button>`).join("")}
            </div>
          </div>
        `;

        const aps = getAntiPatterns();
        const apObj = aps.find((a) => q.antiPattern.startsWith(a.id));
        $("explainer-panel").innerHTML = renderExplainer(
          "这道题考哪类致命反模式？",
          `<p><strong>${esc(q.antiPattern)}</strong>：${esc(apObj ? apObj.blurb : "见 DRILL-11 反模式总图谱")}</p>
           <p>主持人必杀追问：${esc(apObj ? apObj.probe : "请给出 5 分钟止血动作与 R2 定量估算。")}</p>`,
          q.chapterHref,
          `打开 ${q.chapterTitle} 原文`
        );

        $("controls-panel").querySelector("[data-dr-prev]").onclick = () => this.prev();
        $("controls-panel").querySelector("[data-dr-next]").onclick = () => this.next();
        $("controls-panel").querySelector("[data-dr-rand]").onclick = () => {
          this.idx = (curIdx + 3) % stageQs.length;
          this.revealLevel = "q";
          this.render();
        };
        $("controls-panel").querySelector("[data-dr-reveal]").onclick = () => {
          this.revealLevel = revealed ? "q" : "rubric";
          this.render();
        };
        $("controls-panel").querySelectorAll("[data-dr-jump]").forEach((b) => {
          b.onclick = () => { this.idx = Number(b.dataset.drJump); this.revealLevel = "q"; this.render(); };
        });
        $("stage-host").querySelectorAll("[data-anti]").forEach((el) => {
          el.onclick = () => {
            const idx = getAntiPatterns().findIndex((a) => a.id === el.dataset.anti);
            if (idx >= 0) { tabAnti.idx = idx; PG.switchTab(6); }
          };
        });
      },
      next() { const n = getQuestions().filter((q) => q.stage === stageNum).length || 10; this.idx = (this.idx + 1) % n; this.revealLevel = "q"; this.render(); },
      prev() { const n = getQuestions().filter((q) => q.stage === stageNum).length || 10; this.idx = (this.idx - 1 + n) % n; this.revealLevel = "q"; this.render(); },
      seek(i) { this.idx = i; this.revealLevel = "q"; this.render(); },
      reset() { stopPlayback(); this.idx = 0; this.revealLevel = "q"; this.render(); },
    };
  }

  const STAGE_TABS = [buildStageTab(1), buildStageTab(2), buildStageTab(3), buildStageTab(4), buildStageTab(5)];

  /* -- Tab 5: 全书 50 题跨域随机抽题台 -- */

  const tabWide = {
    idx: 0,
    showAnswer: false,
    render() {
      const qs = getQuestions();
      if (!qs.length) return;
      const curIdx = ((this.idx % qs.length) + qs.length) % qs.length;
      const q = qs[curIdx];

      $("stage-host").innerHTML = questionCardSvg(q, this.showAnswer) + renderRubricBlock(q, this.showAnswer);
      setCaption(`全书 50 题跨域抽题 #${curIdx + 1}/50 · [${q.chapter}] ${q.title}`, false);
      setPlaybackUI(curIdx, qs.length, true);
      $("stage-title").textContent = "全书 50 题跨域抽题排练";
      $("stage-subtitle").textContent = "打通全部 5 阶段 × 10 章 50 题，用于 60 分钟架构评审（ARB）或高级 SRE 面试模拟";
      $("stage-header-extra").innerHTML = `<span class="stamp-badge" style="color:var(--blue-stroke)">${curIdx + 1} / ${qs.length}</span>`;

      $("invariant-panel").innerHTML = renderStatusCard(
        this.showAnswer ? "warn" : "ok",
        this.showAnswer ? "三档标尺已揭晓" : "跨域盲抽推演中",
        q.id.toUpperCase(),
        [
          { label: "所属阶段", val: `阶段 ${q.stage} · ${STAGE_NAMES[q.stage]}`, cls: "blue" },
          { label: "对应反模式", val: q.antiPattern, cls: "red" },
          { label: "题库规模", val: `${qs.length} 题全量`, cls: "green" },
        ]
      );

      $("controls-panel").innerHTML = `
        <div class="panel-heading"><span>50 题抽题控制</span></div>
        <div class="ctrl-group">
          <div class="btn-row" style="display:flex;gap:8px;flex-wrap:wrap">
            <button class="action-btn" data-wdp type="button">← 上一题</button>
            <button class="action-btn primary" data-wdn type="button">下一题 →</button>
            <button class="action-btn" data-wdr type="button">跨域盲抽 ↻</button>
          </div>
        </div>
        <div class="ctrl-group">
          <button class="action-btn ${this.showAnswer ? "primary" : ""}" data-wda type="button">${this.showAnswer ? "合上标尺与答案" : "翻开三档标尺与 R2 口径"}</button>
        </div>
      `;

      $("explainer-panel").innerHTML = renderExplainer(
        "如何用这 50 题组织 60 分钟团队桌面推演？",
        `<p>按 DRILL-11 五段式切片：0–5 分钟给第一屏故障追问看止血动作，5–20 分钟用 R2 信封背面算术卡掉拍脑袋方案，20–45 分钟聊长期拓扑根治，最后对照三档评估标尺与 A1–A10 反模式清单复盘定级。</p>`,
        q.chapterHref,
        `阅读 ${q.chapterTitle} 全文`
      );

      $("controls-panel").querySelector("[data-wdp]").onclick = () => this.prev();
      $("controls-panel").querySelector("[data-wdn]").onclick = () => this.next();
      $("controls-panel").querySelector("[data-wdr]").onclick = () => {
        this.idx = (curIdx + 11) % qs.length;
        this.showAnswer = false;
        awardBadge("wide_shuffled");
        this.render();
      };
      $("controls-panel").querySelector("[data-wda]").onclick = () => {
        this.showAnswer = !this.showAnswer;
        if (this.showAnswer) awardBadge("wide_answer");
        this.render();
      };
      awardBadge("wide_shuffled");
    },
    next() { const n = getQuestions().length || 50; this.idx = (this.idx + 1) % n; this.showAnswer = false; this.render(); },
    prev() { const n = getQuestions().length || 50; this.idx = (this.idx - 1 + n) % n; this.showAnswer = false; this.render(); },
    seek(i) { this.idx = i; this.showAnswer = false; this.render(); },
    reset() { stopPlayback(); this.idx = 0; this.showAnswer = false; this.render(); },
  };

  /* -- Tab 6: 10 类致命反模式卡池（A1–A10 精确计数） -- */

  const tabAnti = {
    idx: 0,
    render() {
      const aps = getAntiPatterns();
      if (!aps.length) return;
      const curIdx = ((this.idx % aps.length) + aps.length) % aps.length;
      const a = aps[curIdx];
      const W = 780, H = 370;
      let svg = "";
      svg += sketchRect(46, 38, W - 92, H - 76, { seed: `ap-${a.id}`, fill: "var(--paper-card)", stroke: "var(--red-stroke)", width: 2.4, shadow: true, rx: 10 });
      svg += sketchRect(66, 18, 96, 28, { seed: `ap-chip-${a.id}`, fill: "var(--red-fill)", stroke: "var(--red-stroke)", rx: 6 });
      svg += svgText(114, 37, `反模式 ${a.id}`, { size: 11, mono: true, weight: 900, fill: "var(--red-text)" });
      svg += svgText(W / 2, 86, a.name, { size: 22, weight: 900, fill: "var(--ink)" });
      svg += svgText(W / 2, 120, `全书 50 题命中 ${a.count} · 涉及题号：${a.qids.join(", ")}`, { size: 10.5, mono: true, fill: "var(--red-stroke)" });
      wrapLines(a.blurb, 54, 3).forEach((ln, i) => {
        svg += svgText(W / 2, 158 + i * 21, ln, { size: 12.5, fill: "var(--ink)" });
      });
      svg += sketchRect(82, 230, W - 164, 68, { seed: `ap-pr-${a.id}`, fill: "var(--amber-fill)", stroke: "var(--amber-stroke)", dashed: true, rx: 8 });
      svg += svgText(W / 2, 250, "评审必杀追问", { size: 11.5, weight: 800, fill: "var(--amber-text)" });
      wrapLines(a.probe, 56, 2).forEach((ln, i) => {
        svg += svgText(W / 2, 270 + i * 17, ln, { size: 11, fill: "var(--amber-text)" });
      });
      $("stage-host").innerHTML = wrapSvg(W, H, svg);

      setCaption(`致命反模式 ${a.id}「${a.name}」在全书 50 题中共命中 ${a.count}`, false);
      setPlaybackUI(curIdx, aps.length, true);
      $("stage-title").textContent = "全书高频 10 类致命反模式总图谱（A1–A10）";
      $("stage-subtitle").textContent = "精确对齐 DRILL-11 索引总表，点下方题号可直达对应推演题";
      $("stage-header-extra").innerHTML = `<span class="stamp-badge" style="color:var(--red-stroke)">${a.id} · ${curIdx + 1}/10</span>`;

      $("invariant-panel").innerHTML = renderStatusCard(
        "warn",
        `反模式 ${a.id} · ${a.name}`,
        a.count,
        [
          { label: "命中题数", val: a.count, cls: "red" },
          { label: "代表题号", val: a.example, cls: "blue" },
          { label: "总览进度", val: `${curIdx + 1} / 10`, cls: "" },
        ]
      );

      $("controls-panel").innerHTML = `
        <div class="panel-heading"><span>切换反模式与反查题目</span></div>
        <div class="ctrl-group"><div class="seg-control" style="flex-wrap:wrap">${aps.map((p, i) => `<button class="seg-btn ${i === curIdx ? "active danger-active" : ""}" data-ap-jump="${i}" type="button">${p.id}</button>`).join("")}</div></div>
        <div class="ctrl-group">
          <div class="ctrl-label"><span>直达命中本反模式的题目</span></div>
          <div class="seg-control" style="flex-wrap:wrap">${a.qids.map((qid) => `<button class="seg-btn" data-go-qid="${qid}" type="button">${qid}</button>`).join("")}</div>
        </div>
      `;

      $("explainer-panel").innerHTML = renderExplainer(
        `为什么 ${a.id} 是架构评审一票降档红线？`,
        `<p>${esc(a.blurb)}</p>
         <p>DRILL-11 校准规则规定：候选人若连续在同类反模式上踩坑，说明缺的不是某条工具命令，而是容量、状态粘滞或故障域隔离的系统心智模型，主持人应按标尺降档并在复盘中逐项拆解。</p>`,
        "../11-rubric-calibration-index/",
        "阅读 DRILL-11 反模式总图谱"
      );

      $("controls-panel").querySelectorAll("[data-ap-jump]").forEach((b) => {
        b.onclick = () => { this.idx = Number(b.dataset.apJump); this.render(); };
      });
      $("controls-panel").querySelectorAll("[data-go-qid]").forEach((b) => {
        b.onclick = () => {
          const qid = b.dataset.goQid;
          const all = getQuestions();
          const target = all.find((x) => x.id === qid);
          if (!target) return;
          const stageQs = all.filter((x) => x.stage === target.stage);
          const pos = stageQs.findIndex((x) => x.id === qid);
          STAGE_TABS[target.stage - 1].idx = Math.max(0, pos);
          STAGE_TABS[target.stage - 1].revealLevel = "q";
          PG.switchTab(target.stage - 1);
        };
      });
      awardBadge("anti_cards");
    },
    next() { this.idx = (this.idx + 1) % 10; this.render(); },
    prev() { this.idx = (this.idx + 9) % 10; this.render(); },
    seek(i) { this.idx = Math.max(0, Math.min(9, i)); this.render(); },
    reset() { stopPlayback(); this.idx = 0; this.render(); },
  };

  /* -- Tab 7: 11 章全景剧场 -- */

  const THEATER_ITEMS = [
    { icon: "🧱", name: "DRILL-01", tab: 0, idx: 0, tone: "red", line: "三活余量、Cell 洗牌分片与单 AZ 灰故障（5 题）" },
    { icon: "🌐", name: "DRILL-02", tab: 0, idx: 5, tone: "red", line: "全球边缘、多 CDN 逃逸与弱网重试（5 题）" },
    { icon: "🗄", name: "DRILL-03", tab: 1, idx: 0, tone: "purple", line: "数据库高可用、双写迁移与冷备 RTO（5 题）" },
    { icon: "🔥", name: "DRILL-04", tab: 1, idx: 5, tone: "purple", line: "缓存击穿、Kafka 重平衡与流式反压（5 题）" },
    { icon: "🌀", name: "DRILL-05", tab: 2, idx: 0, tone: "amber", line: "亚稳态重试、HPA 滞后振荡与熔断器（5 题）" },
    { icon: "🧬", name: "DRILL-06", tab: 2, idx: 5, tone: "amber", line: "语言运行时、内核混部与优雅停机（5 题）" },
    { icon: "🏗", name: "DRILL-07", tab: 3, idx: 0, tone: "teal", line: "IaC 爆炸半径、舰队升级与零依赖冷启动（5 题）" },
    { icon: "🔒", name: "DRILL-08", tab: 3, idx: 5, tone: "teal", line: "证书自锁、洁净室恢复与观测失明（5 题）" },
    { icon: "⚡", name: "DRILL-09", tab: 4, idx: 0, tone: "green", line: "供电倒计时、热失控降频与物理共因（5 题）" },
    { icon: "🤖", name: "DRILL-10", tab: 4, idx: 5, tone: "green", line: "万卡训练 ETTR、推理显存与 Ops Agent 熔断（5 题）" },
    { icon: "📚", name: "DRILL-11", tab: 6, idx: 0, tone: "slate", line: "50 题能力矩阵、60 分钟主持剧本与 A1–A10 标尺" },
  ];

  const tabTheater = {
    sel: 0,
    render() {
      const items = THEATER_ITEMS;
      this.sel = Math.max(0, Math.min(this.sel, items.length - 1));
      const W = 780, H = 450;
      let svg = "";
      const x0 = 64, x1 = W - 48, y = 118;
      svg += sketchLine(x0, y, x1, y, { seed: "dr-spine", stroke: "var(--ink)", width: 2.6, single: true });
      svg += sketchArrow(x1 - 24, y, x1, y, { seed: "dr-spine-a", stroke: "var(--ink)", width: 2, single: true });
      const stageSpans = [
        { s: 0, e: 1, label: "一、全局与边界", tone: "red" },
        { s: 2, e: 3, label: "二、数据面", tone: "purple" },
        { s: 4, e: 5, label: "三、控制与运行", tone: "amber" },
        { s: 6, e: 7, label: "四、平台与安全", tone: "teal" },
        { s: 8, e: 10, label: "五、物理与 AI", tone: "green" },
      ];
      stageSpans.forEach((sp) => {
        const xs = x0 + (sp.s / (items.length - 1)) * (x1 - x0);
        const xe = x0 + (sp.e / (items.length - 1)) * (x1 - x0);
        svg += sketchLine(xs, y - 92, xe, y - 92, { seed: `dr-sp-${sp.s}`, stroke: toneVar(sp.tone, "stroke"), width: 2.2 });
        svg += svgText((xs + xe) / 2, y - 104, sp.label, { size: 10.5, weight: 800, fill: toneVar(sp.tone, "text") });
      });
      items.forEach((it, i) => {
        const x = x0 + (i / (items.length - 1)) * (x1 - x0);
        const up = i % 2 === 0;
        const yy = up ? y - 46 : y + 46;
        const active = i === this.sel;
        svg += sketchLine(x, y, x, yy + (up ? 12 : -12), { seed: `dr-l-${i}`, stroke: active ? toneVar(it.tone, "stroke") : "var(--paper-border)", width: active ? 2.6 : 1.4 });
        svg += sketchCircle(x, yy, active ? 16 : 11, { seed: `dr-c-${i}`, fill: active ? toneVar(it.tone, "fill") : "var(--paper-card)", stroke: toneVar(it.tone, "stroke"), width: active ? 2.8 : 2, shadow: active });
        svg += svgText(x, yy + 3, it.icon, { size: active ? 14 : 10 });
        svg += `<g class="svg-clickable" data-th="${i}"><circle cx="${x}" cy="${yy}" r="20" fill="transparent"/></g>`;
        svg += svgText(x, yy + (up ? -22 : 26), it.name, { size: 9.5, weight: 700, mono: true, fill: active ? toneVar(it.tone, "text") : "var(--ink-muted)" });
      });
      const m = items[this.sel];
      svg += sketchRect(66, 240, W - 132, 160, { seed: "dr-th-card", fill: toneVar(m.tone, "fill"), stroke: toneVar(m.tone, "stroke"), width: 2.4, shadow: true });
      svg += svgText(W / 2, 278, `${m.icon} ${m.name}`, { size: 21, hand: true, weight: 800, fill: toneVar(m.tone, "text") });
      svg += svgText(W / 2, 314, m.line, { size: 13.5, fill: "var(--ink)" });
      svg += svgText(W / 2, 350, "点击上方章节节点或右侧按钮直达对应 5 题抽题台", { size: 11, mono: true, fill: toneVar(m.tone, "stroke") });
      svg += svgText(W / 2, 380, `${this.sel + 1} / ${items.length} · 全书 50 题 100% 已入库`, { size: 10.5, mono: true, fill: "var(--ink-muted)" });

      $("stage-host").innerHTML = wrapSvg(W, H, svg);
      setCaption(`选中 ${m.name}：${m.line}`, false);
      setPlaybackUI(this.sel, items.length, true);
      $("stage-title").textContent = "11 章全景剧场 · 50 题全覆盖地图";
      $("stage-subtitle").textContent = "按 5 大阶段串联全部 10 章 50 道推演题与 DRILL-11 标尺总表";
      $("stage-header-extra").innerHTML = `<span class="stamp-badge" style="color:${toneVar(m.tone, "stroke")}">${m.name}</span>`;

      $("invariant-panel").innerHTML = renderStatusCard(
        "ok",
        `${m.name} 章节导航`,
        `${this.sel + 1}/11`,
        [
          { label: "主题", val: m.line.slice(0, 20), cls: "" },
          { label: "全库覆盖", val: "50 / 50 题", cls: "green" },
        ]
      );

      $("controls-panel").innerHTML = `
        <div class="panel-heading"><span>直达抽题台</span></div>
        <div class="ctrl-group">
          <button class="action-btn primary" id="dr-th-go" type="button">打开「${esc(m.name)}」对应抽题台 →</button>
        </div>
        <div class="ctrl-group">
          <div class="btn-row" style="display:flex;gap:8px">
            <button class="action-btn" id="dr-th-prev" type="button">← 上一章</button>
            <button class="action-btn" id="dr-th-next" type="button">下一章 →</button>
          </div>
        </div>
      `;

      $("explainer-panel").innerHTML = renderExplainer(
        "12 层基础设施如何映射到 5 大评审阶段？",
        `<p>每阶段对应 2 章共 10 道开放推演题，从全局切流与边缘 DNS，到数据面双写/消息反压、控制环/运行时、平台/安全/观测，最终收束于物理机房供配电与万卡 AI 集群。全部 50 题均可通过本游乐场抽题排练。</p>`,
        "../11-rubric-calibration-index/",
        "DRILL-11 50 题矩阵与主持手册"
      );

      $("stage-host").querySelectorAll("[data-th]").forEach((g) => {
        g.onclick = () => { this.sel = Number(g.dataset.th); this.render(); };
      });
      $("dr-th-go").onclick = () => {
        if (m.tab < 5) {
          STAGE_TABS[m.tab].idx = m.idx;
          STAGE_TABS[m.tab].revealLevel = "q";
        }
        PG.switchTab(m.tab);
      };
      $("dr-th-prev").onclick = () => this.prev();
      $("dr-th-next").onclick = () => this.next();
    },
    next() { this.sel = Math.min(THEATER_ITEMS.length - 1, this.sel + 1); this.render(); },
    prev() { this.sel = Math.max(0, this.sel - 1); this.render(); },
    seek(i) { this.sel = Math.max(0, Math.min(THEATER_ITEMS.length - 1, i)); this.render(); },
    reset() { stopPlayback(); this.sel = 0; this.render(); },
  };

  const BADGES = {
    stage1: { icon: "🧱", name: "全局边界过关", desc: "在阶段 1（DRILL-01/02）翻开任意一题标尺" },
    stage2: { icon: "🗄", name: "数据面过关", desc: "在阶段 2（DRILL-03/04）翻开任意一题标尺" },
    stage3: { icon: "🌀", name: "控制与运行时过关", desc: "在阶段 3（DRILL-05/06）翻开任意一题标尺" },
    stage4: { icon: "🏗", name: "平台安全观测过关", desc: "在阶段 4（DRILL-07/08）翻开任意一题标尺" },
    stage5: { icon: "🤖", name: "设施与 AI 过关", desc: "在阶段 5（DRILL-09/10）翻开任意一题标尺" },
    wide_shuffled: { icon: "🎲", name: "50 题盲抽", desc: "在全书 50 题跨域抽题台抽取一道题" },
    wide_answer: { icon: "✅", name: "标尺自检", desc: "在跨域抽题台翻开三档评分标尺与 R2 口径" },
    anti_cards: { icon: "🚨", name: "反模式识破", desc: "浏览 A1–A10 致命反模式总图谱" },
  };

  const TABS = [...STAGE_TABS, tabWide, tabAnti, tabTheater];
  const TAB_STATE_FIELDS = {
    0: ["idx", "revealLevel"],
    1: ["idx", "revealLevel"],
    2: ["idx", "revealLevel"],
    3: ["idx", "revealLevel"],
    4: ["idx", "revealLevel"],
    5: ["idx", "showAnswer"],
    6: ["idx"],
    7: ["sel"],
  };

  function onDataLoaded() {
    const cur = appState && typeof appState.tab === "number" ? TABS[appState.tab] : TABS[0];
    if (cur && typeof cur.render === "function") {
      try { cur.render(); } catch (_) { /* ignored */ }
    }
  }

  PG.boot({
    book: {
      slug: "sre-review-drills",
      title: "SRE 架构评审与故障推演",
      siteTitle: "SRE 架构评审与故障推演 · 手绘交互游乐场",
      home: "../",
    },
    tabs: TABS,
    badges: BADGES,
    stateFields: TAB_STATE_FIELDS,
    tracesUrl: "./data/drills_50.json",
    onTraces: onDataLoaded,
  });
})();
