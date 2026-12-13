// 요약 Agent 평가 튜토리얼. 6단계를 순서대로 체험한다. 결과는 data.js 의 준비된 목데이터에서 계산한다.
(function () {
  "use strict";
  const D = window.TUT_DATA;
  const $ = (s, r = document) => r.querySelector(s);
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const KEY = "tut-datumo-summary-v2";
  const init = () => ({ step: 0, app: false, conn: false, uploaded: false, metrics: [], gate: false, ran: false, seen: {}, qtab: "정기 시황", qadd: {}, qoff: {} });
  let S = Object.assign(init(), JSON.parse(sessionStorage.getItem(KEY) || "{}"));
  const save = () => sessionStorage.setItem(KEY, JSON.stringify(S));

  const STEPS = [
    { nav: "Application", crumb: "Settings > Application", title: "1. 요약 Agent 등록하기", done: () => S.app && S.conn, hint: "Application을 만들고 연결을 확인하면 다음으로 갈 수 있어요." },
    { nav: "Criteria", crumb: "Criteria Setting > Task: Report Summarization > Benchmark Set Detail", title: "2. Benchmark Set 올리기", done: () => S.uploaded, hint: "평가에 쓸 보고서 묶음을 올려 주세요." },
    { nav: "Criteria", crumb: "Criteria > Detail", title: "3. Metric과 Release Gate 정하기", done: () => S.metrics.length === 3 && S.gate, hint: "Metric 3개를 추가하고 Release Gate를 저장해 주세요." },
    { nav: "Runs", crumb: "Runs > Run#1", title: "4. Run Evaluation", done: () => S.ran, hint: "평가를 실행해 주세요." },
    { nav: "Runs", crumb: "Runs > Run#1 > Eval History", title: "5. Eval History에서 결과 읽기", done: () => true, hint: "행을 눌러 점수와 사유를 확인해 보세요." },
    { nav: "Evaluation Dashboard", crumb: "Evaluation Dashboard > Run Report", title: "6. Run Report로 판정하기", done: () => true, hint: "" }
  ];
  const NAV = ["Criteria", "Runs", "Evaluation Dashboard"];
  const mean = (a) => a.reduce((x, y) => x + y, 0) / a.length;
  const f2 = (x) => x.toFixed(2);
  const cls = (x) => (x < D.gate.pass ? "lo" : x >= 0.75 ? "hi" : "mid");
  const sc = (x) => `<span class="sc ${cls(x)}">${f2(x)}</span>`;
  const MI = { faith: 0, summ: 1, kqa: 2 };
  const val = (r, v, m) => r.s[v][MI[m]];
  const failRate = (v, m, rows = D.rows) => rows.filter((r) => val(r, v, m) < D.gate.pass).length / rows.length;

  // ---------- 틀 ----------
  function frame() {
    const st = STEPS[S.step];
    $("#appsel").textContent = S.app ? D.app.name + " ▾" : "+ New Application";
    $("#nav").innerHTML = NAV.map((n) => `<div class="item ${st.nav === n ? "on" : ""}">${n}</div>`).join("") +
      `<div class="sep">SETTINGS</div><div class="item ${st.nav === "Application" ? "on" : ""}">Application Setting</div><div class="item">Workspace Gen &amp; Judge Model</div>`;
    $("#steps").innerHTML = STEPS.map((s, i) => {
      const open = i === 0 || STEPS.slice(0, i).every((x) => x.done());
      return `<div class="s ${i === S.step ? "on" : ""} ${i < S.step && s.done() ? "done" : ""} ${open ? "" : "lock"}" data-go="${open ? i : ""}"><span class="n">${i + 1}</span>${s.title.replace(/^\d\. /, "")}</div>`;
    }).join("");
    $("#crumb").textContent = st.crumb;
    $("#title").textContent = st.title;
    $("#prev").disabled = S.step === 0;
    const last = S.step === STEPS.length - 1;
    $("#next").textContent = last ? "완료" : "다음 단계";
    $("#next").disabled = !st.done() || last;
    $("#hint").textContent = st.done() ? "" : st.hint;
  }
  function render() {
    frame();
    $("#actions").innerHTML = "";
    VIEWS[S.step]();
    frame();
    save();
    if (!S.seen[S.step]) { S.seen[S.step] = 1; save(); guide(0); }
  }
  function go(i) { S.step = i; closeDialog(); endGuide(); render(); $("#content").scrollTop = 0; }

  // ---------- 1. Application ----------
  function vApp() {
    const a = D.app;
    $("#content").innerHTML = `
      <div class="card" id="app-card"><h2>New Application</h2><p class="sub">평가할 대상을 등록해요. 요약 Agent는 보고서 본문을 받아 요약을 돌려주므로 Input Key는 document, Output Key는 response로 둬요.</p>
        <div class="grid g2">
          <label class="f">Application Name<input id="f-name" placeholder="예: 리서치 보고서 요약 Agent" value="${S.app ? esc(a.name) : ""}"></label>
          <label class="f">Type<select id="f-type"><option></option><option ${S.app ? "selected" : ""}>Agent</option><option>RAG</option><option>LLM</option></select></label>
          <label class="f">Domain<select id="f-domain"><option></option><option ${S.app ? "selected" : ""}>Finance</option><option>Public</option><option>Commerce</option></select></label>
          <label class="f">Language<select id="f-lang"><option></option><option ${S.app ? "selected" : ""}>Korean (KR)</option><option>English (EN)</option><option>ETC</option></select></label>
          <label class="f">Input Key<input id="f-in" value="${S.app ? a.inputKey : "query"}"></label>
          <label class="f">Output Key<input id="f-out" value="${S.app ? a.outputKey : "response"}"></label>
        </div>
        <div style="display:flex;gap:8px;margin-top:14px"><button class="btn" id="fill">예시 값 채우기</button><button class="btn primary" id="create" ${S.app ? "disabled" : ""}>${S.app ? "생성됨" : "Create"}</button></div>
      </div>
      <div class="card" id="conn-card" ${S.app ? "" : "hidden"}><h2>Agent Connection <span class="tag blue">API Integration</span></h2>
        <p class="sub">같은 Agent의 두 Version을 연결해요. 지시문만 다르고 나머지는 같아요. 나중에 두 Version을 나란히 비교해요.</p>
        <div class="grid g2">
          <label class="f">API URL<input value="${esc(a.apiUrl)}" readonly></label>
          <label class="f">Output Mapping<input value="${esc(a.mapping)}" readonly></label>
        </div>
        <label class="f" style="margin-top:12px">Request Body<textarea readonly>${esc(a.body)}</textarea></label>
        <table style="margin-top:12px"><tr><th>Version</th><th>지시문</th><th>연결</th></tr>
          ${D.versions.map((v) => `<tr><td><b>${v.name}</b></td><td>${esc(v.prompt)}</td><td>${S.conn ? '<span class="tag ok">Connected</span>' : '<span class="tag gray">미확인</span>'}</td></tr>`).join("")}</table>
        <div style="margin-top:14px"><button class="btn primary" id="test" ${S.conn ? "disabled" : ""}>${S.conn ? "연결 확인됨" : "Test Connection"}</button></div>
      </div>`;
    $("#fill").onclick = () => {
      [["#f-name", a.name], ["#f-type", a.type], ["#f-domain", a.domain], ["#f-lang", a.language], ["#f-in", a.inputKey], ["#f-out", a.outputKey]].forEach(([s, v]) => { const e = $(s); e.value = v; e.classList.remove("filled"); void e.offsetWidth; e.classList.add("filled"); });
    };
    $("#create").onclick = () => {
      if (!$("#f-name").value.trim() || !$("#f-type").value || $("#f-in").value.trim() !== a.inputKey) return toast("예시 값 채우기를 누른 뒤 Create를 눌러 주세요. Input Key는 document여야 해요.");
      S.app = true; render(); $("#conn-card").scrollIntoView({ behavior: "smooth" });
    };
    $("#test").onclick = () => { S.conn = true; render(); };
  }

  // ---------- 2. Benchmark Set ----------
  function vBench() {
    $("#actions").innerHTML = `<button class="btn" disabled>AI Tools</button><button class="btn primary" id="upload">Upload File</button>`;
    $("#upload").onclick = mapDialog;
    if (!S.uploaded) { $("#content").innerHTML = `<div class="empty" id="bench-empty"><b>No data</b><br>Task에 Benchmark Set이 없어요. 오른쪽 위 Upload File로 csv 또는 xlsx 파일을 올려 주세요.</div>`; return; }
    $("#content").innerHTML = `<div class="note" style="margin-bottom:14px">Output(response)은 여기 저장하지 않아요. 평가를 실행할 때 Agent가 만들어요. 작성자 요약은 정답이 아니라 Reference로만 두고, 지표는 원문과 핵심 질문을 기준으로 채점해요.</div>
      <div class="card" id="bench-table" style="padding:0;overflow:auto"><table>
        <tr><th rowspan="2">ID</th><th class="grp">Input</th><th class="grp" colspan="2">Reference</th><th class="grp" colspan="3">Metadata</th></tr>
        <tr><th>document</th><th>key_questions</th><th>expected_response</th><th>report_type</th><th>year</th><th>category</th></tr>
        ${D.rows.map((r) => `<tr><td>${r.id}</td><td><b>${esc(r.title)}</b><div class="clip">${esc(r.doc)}</div></td><td class="clip">${r.t} 질문 ${r.t === "정기 시황" ? 11 : 10}개</td><td class="clip">${esc(r.ref)}</td><td><span class="tag gray">${r.t}</span></td><td>${r.y}</td><td>${r.c}</td></tr>`).join("")}
      </table></div>`;
  }
  function mapDialog() {
    openDialog(`<h2>Key Mapping</h2><p class="sub" style="color:var(--muted);margin:0 0 12px">${D.file.name} · ${D.file.rows}행. 파일의 열을 Task Key에 맞춰요.</p>
      <table id="map-table"><tr><th>Task Key</th><th>CSV Column</th><th>Key type</th></tr>
      ${D.file.columns.map(([c, t]) => `<tr><td><b>${c}</b></td><td>${c}</td><td><span class="tag ${t === "Input" ? "blue" : t === "Reference" ? "ok" : "gray"}">${t}</span></td></tr>`).join("")}</table>
      <label style="display:flex;gap:8px;margin-top:12px;color:var(--fg2)"><input type="checkbox" checked disabled>Unselect columns will be added as Metadata.</label>
      <div class="row"><button class="btn" data-close>Cancel</button><button class="btn primary" id="map-save">Save</button></div>`);
    $("#map-save").onclick = () => { S.uploaded = true; closeDialog(); render(); guide(1); };
    guide(0, [{ sel: "#map-table", title: "열의 역할을 정해요", body: "보고서 본문은 Input, 작성자 요약과 핵심 질문은 Reference, 유형·연도·분야는 Metadata예요. Metadata는 나중에 '어떤 유형에서 많이 틀리는가'를 나눠 볼 때 써요." }]);
  }

  // ---------- 3. Criteria ----------
  function vCriteria() {
    $("#actions").innerHTML = `<button class="btn" disabled>Export to PDF</button><button class="btn" disabled>Guide ⓘ</button>`;
    const mc = S.metrics.map((id) => D.metrics.find((m) => m.id === id));
    $("#content").innerHTML = `
      <div class="sect" id="gp"><div class="h"><span>General Performance</span><span><span class="tag ${S.gate ? "ok" : "gray"}" id="gate-tag">${S.gate ? `Release Gate · Pass score ${D.gate.pass} · Max failure rate ${D.gate.maxFail}%` : "Release Gate 미설정"}</span> <button class="btn sm" id="gate">Edit Release Gate</button></span></div>
        <div class="b"><div class="task"><b>Task: Report Summarization</b> <span class="tag gray">Benchmark ${D.rows.length}</span> ${mc.length ? "" : '<span class="tag warn">Metric setup required</span>'}
          <div class="mcards" id="mcards">${mc.map((m) => `<div class="mcard"><b>${m.name}</b><small>${m.type} · ${m.keys}</small></div>`).join("")}
          ${mc.length < 3 ? '<div class="mcard add" id="add">+ Add Metric</div>' : ""}</div></div></div></div>
      ${qsetHtml()}
      ${["Module Performance", "Policy & UX", "Safety"].map((n) => `<div class="sect dim"><div class="h"><span>${n}</span><span class="tag gray">이번 튜토리얼에서는 쓰지 않아요</span></div></div>`).join("")}`;
    if ($("#add")) $("#add").onclick = metricDialog;
    $("#gate").onclick = gateDialog;
    qsetBind();
  }
  function metricDialog() {
    let tab = "def";
    const draw = () => {
      const list = D.metrics.filter((m) => (tab === "def" ? m.type === "DATUMO Default" : m.type !== "DATUMO Default"));
      openDialog(`<h2>+ Add Metric</h2><div class="tabs" id="mtabs"><button class="${tab === "def" ? "on" : ""}" data-tab="def">DATUMO Default</button><button class="${tab === "gen" ? "on" : ""}" data-tab="gen">Generative Model (Custom)</button></div>
        ${tab === "def" ? '<p style="color:var(--muted);margin:0 0 10px">기본 제공 지표 중 요약에 맞는 두 가지예요.</p>' : ""}
        ${list.map((m) => `<label class="pick ${S.metrics.includes(m.id) ? "on" : ""}"><input type="checkbox" value="${m.id}" ${S.metrics.includes(m.id) ? "checked" : ""}><span><b>${m.name}</b> <span class="tag gray">${m.group}</span><br>${m.desc}<br><small style="color:var(--muted)">Required Keys: ${m.keys}</small></span></label>`).join("")}
        ${tab === "gen" ? `<div id="custom"><label class="f">Judgement Model<select><option>Workspace Model · Claude (Preset)</option></select></label>
          <label class="f" style="margin-top:10px">System Prompt<textarea readonly style="min-height:48px">${esc(D.metrics[2].system)}</textarea></label>
          <label class="f" style="margin-top:10px">User Prompt<textarea readonly style="min-height:150px">${esc(D.metrics[2].user)}</textarea></label>
          <p style="color:var(--muted);font-size:13px;margin:8px 0 0">Evaluation Result: <b>score</b> (Number), <b>reason</b> (text)</p></div>` : ""}
        <div class="row"><button class="btn" data-close>Cancel</button><button class="btn primary" id="m-save">Save</button></div>`);
      $("#mtabs").onclick = (e) => { if (e.target.dataset.tab) { keep(); tab = e.target.dataset.tab; draw(); if (tab === "gen") guide(0, [{ sel: "#custom", title: "직접 만드는 지표예요", body: "User Prompt에 {{key_questions}}, {{response}}처럼 Key를 넣으면 행마다 값이 들어가요. 점수와 함께 reason을 받도록 해 두면 나중에 '왜 낮은지'를 읽을 수 있어요." }]); } };
      $("#m-save").onclick = () => { keep(); closeDialog(); render(); if (S.metrics.length === 3 && !S.gate) guide(0, [{ sel: "#gate", title: "이제 합격 기준을 정해요", body: "Edit Release Gate를 눌러 Pass score와 Max failure rate를 저장해 주세요." }]); else if (S.metrics.length < 3) toast("Metric 3개를 모두 추가해 주세요. Generative Model 탭에 하나가 더 있어요."); };
    };
    const keep = () => { document.querySelectorAll("#dialog input[type=checkbox][value]").forEach((c) => { const i = S.metrics.indexOf(c.value); if (c.checked && i < 0) S.metrics.push(c.value); if (!c.checked && i >= 0) S.metrics.splice(i, 1); }); S.metrics.sort((a, b) => MI[a] - MI[b]); save(); };
    draw();
  }
  function gateDialog() {
    openDialog(`<h2>Edit Release Gate</h2><p style="color:var(--muted);margin:0 0 12px">General Performance 영역의 합격 기준이에요.</p>
      <div class="grid g2"><label class="f">Pass score (0 ~ 1)<input value="${D.gate.pass}" readonly></label><label class="f">Max failure rate (%)<input value="${D.gate.maxFail}" readonly></label></div>
      <div class="note" style="margin-top:12px">한 행의 점수가 Pass score보다 낮으면 그 행은 실패예요. 실패한 행의 비율이 Max failure rate를 넘는 Metric이 하나라도 있으면 영역 전체가 Fail이에요.</div>
      <div class="row"><button class="btn" data-close>Cancel</button><button class="btn primary" id="g-save">Save</button></div>`);
    $("#g-save").onclick = () => { S.gate = true; closeDialog(); render(); };
  }

  // ---------- 4. Run ----------
  function vRun() {
    $("#actions").innerHTML = `<button class="btn primary" id="run" ${S.ran ? "disabled" : ""}>Run Evaluation ▶</button>`;
    $("#run").onclick = runDialog;
    if (!S.ran) { $("#content").innerHTML = `<div class="empty" id="run-empty"><b>아직 Run이 없어요</b><br>오른쪽 위 Run Evaluation을 눌러 평가할 Version과 Task를 골라 주세요.</div>`; return; }
    progressView(true);
  }
  function runDialog() {
    const n = D.rows.length, v = D.versions.length, m = D.metrics.length;
    openDialog(`<h2>Select Tasks To Evaluate</h2>
      <p style="font-weight:600;margin:12px 0 6px">Versions</p>${D.versions.map((x) => `<label class="pick on"><input type="checkbox" checked disabled><span><b>${x.name}</b></span></label>`).join("")}
      <p style="font-weight:600;margin:12px 0 6px">Application Eval (End to End)</p><label class="pick on"><input type="checkbox" checked disabled><span><b>General Performance / Report Summarization</b><br><small style="color:var(--muted)">Faithfulness, Summarization, Key Question Answerability</small></span></label>
      <div class="card" id="confirm" style="margin:14px 0 0;background:var(--bg)"><h2>Confirm Evaluation Run</h2>
        <table><tr><td>Run Name</td><td><b>Run#1</b></td></tr><tr><td>Expected Output</td><td><b>${n * v}</b> (Task 데이터 ${n} × Version ${v})</td></tr><tr><td>Expected Eval Result</td><td><b>${n * v * m}</b> (Output ${n * v} × Metric ${m})</td></tr></table>
        <p style="color:var(--bad);font-size:13px;margin:10px 0 0">시작한 Run은 중간에 멈출 수 없어요.</p></div>
      <div class="row"><button class="btn" data-close>Cancel</button><button class="btn primary" id="r-go">Run Evaluation</button></div>`);
    $("#r-go").onclick = () => { closeDialog(); animateRun(); };
    guide(0, [{ sel: "#confirm", title: "실행 전에 양을 확인해요", body: "요약을 24개 만들고, 요약마다 지표 3개로 채점해 72개 결과가 나와요. Judge Model 호출이 그만큼 일어나요." }]);
  }
  function progressView(done, pf = 1, pe = 1) {
    const st = (p, a, b) => (p >= 1 ? `<span class="tag ok">${b}</span>` : p > 0 ? `<span class="tag blue">${a}</span>` : '<span class="tag gray">Waiting</span>');
    $("#content").innerHTML = `<div class="card" id="run-card"><h2>Run#1 ${done ? '<span class="tag ok">Run Completed</span>' : ""}</h2><p class="sub">먼저 Agent에서 Output을 받아오고(Fetching), 받은 Output을 지표별로 채점해요(Evaluating).</p>
      <table><tr><th>Version</th><th>Fetching Status</th><th>Faithfulness</th><th>Summarization</th><th>Key Question Answerability</th></tr>
      ${D.versions.map((v, i) => `<tr><td><b>${v.name}</b></td><td>${st(pf, "Fetching", "Fetched")}</td>${["faith", "summ", "kqa"].map((m) => `<td>${pe >= 1 ? sc(mean(D.rows.map((r) => val(r, i, m)))) : st(pe, "Evaluating", "")}</td>`).join("")}</tr>`).join("")}</table>
      <div style="margin-top:14px"><div class="prog"><i style="width:${Math.round(((pf + pe) / 2) * 100)}%"></i></div></div></div>
      ${done ? '<div class="note">평균 점수만 보면 두 Version 모두 무난해 보여요. 다음 단계에서 행 단위로 들여다봐요.</div>' : ""}`;
  }
  function animateRun() {
    let t = 0;
    $("#run").disabled = true;
    const id = setInterval(() => {
      t += 0.08;
      progressView(false, Math.min(1, t), Math.max(0, Math.min(1, t - 1)));
      if (t >= 2) { clearInterval(id); S.ran = true; render(); guide(0, [{ sel: "#run-card", title: "평가가 끝났어요", body: "Version별 평균 점수가 나왔어요. v2가 Key Question Answerability에서 더 높아요. 평균만으로는 어디서 틀렸는지 알 수 없으니 Eval History로 가요." }]); }
    }, 90);
  }

  // ---------- 5. Eval History ----------
  function vHistory() {
    $("#actions").innerHTML = `<button class="btn" disabled>Sort</button><button class="btn" disabled>Filter</button><button class="btn" disabled>Export</button>`;
    $("#content").innerHTML = `<div class="card" style="padding:0;overflow:auto"><table id="hist">
      <tr><th>ID</th><th>Input (document)</th><th>Metadata</th>${D.versions.map((v) => `<th class="grp" colspan="4">${v.id}</th>`).join("")}</tr>
      <tr><th></th><th></th><th>report_type</th>${D.versions.map(() => "<th>Average</th><th>Faithfulness</th><th>Summarization</th><th>Key Question</th>").join("")}</tr>
      ${D.rows.map((r) => `<tr class="click" data-row="${r.id}"><td>${r.id}</td><td class="clip"><b>${esc(r.title)}</b></td><td><span class="tag gray">${r.t}</span></td>${[0, 1].map((v) => `<td class="num">${sc(mean(r.s[v]))}</td>${r.s[v].map((x) => `<td class="num">${sc(x)}</td>`).join("")}`).join("")}</tr>`).join("")}
    </table></div><div class="note">빨간 칸은 Pass score ${D.gate.pass}보다 낮은 점수예요. 행을 누르면 Row Detail이 열려요.</div>`;
    $("#hist").onclick = (e) => { const tr = e.target.closest("[data-row]"); if (tr) rowDialog(+tr.dataset.row, 0); };
  }
  function rowDialog(id, v) {
    const r = D.rows.find((x) => x.id === id);
    openDialog(`<h2>Row Detail · ID ${r.id}</h2>
      <div class="grid g2" style="margin-top:10px"><div><p style="font-weight:600;margin:0 0 6px">Input</p><div class="mono">${esc(r.title)}\n${esc(r.doc)}</div>
        <p style="font-weight:600;margin:12px 0 6px">Reference (expected_response)</p><div class="mono">${esc(r.ref)}</div>
        <p style="font-weight:600;margin:12px 0 6px">Metadata</p><span class="tag gray">${r.t}</span> <span class="tag gray">${r.y}</span> <span class="tag gray">${r.c}</span></div>
      <div><div class="tabs" id="vtabs">${D.versions.map((x, i) => `<button class="${i === v ? "on" : ""}" data-v="${i}">${x.id}</button>`).join("")}</div>
        <p style="font-weight:600;margin:0 0 6px">Output (response_${D.versions[v].id})</p><div class="mono">${esc(r.out[v])}</div>
        <p style="font-weight:600;margin:12px 0 6px">Results by Metric</p>
        <table id="rbm"><tr><td>Faithfulness</td><td class="num">${sc(r.s[v][0])}</td><td>${r.f && r.f[v] ? esc(r.f[v]) : "요약의 사실이 원문과 일치해요."}</td></tr>
        <tr><td>Summarization</td><td class="num">${sc(r.s[v][1])}</td><td>${r.s[v][1] < 0.7 ? "주요 내용 일부가 빠졌어요." : "주요 내용을 대체로 담았어요."}</td></tr>
        <tr><td>Key Question Answerability</td><td class="num">${sc(r.s[v][2])}</td><td>${esc(r.r[v])}</td></tr></table>
        <p style="font-weight:600;margin:12px 0 6px">Key Questions (${esc(r.t)})</p>
        <table id="rq">${D.questionSets[r.t].q.map((q, i) => { const ok = answered(r, v)[i]; return `<tr><td class="num" style="width:28px">${i + 1}</td><td>${esc(q)}</td><td style="width:74px"><span class="tag ${ok ? "ok" : "bad"}">${ok ? "답함" : "답 없음"}</span></td></tr>`; }).join("")}</table></div></div>
      <div class="row"><button class="btn primary" data-close>닫기</button></div>`);
    $("#vtabs").onclick = (e) => { if (e.target.dataset.v) rowDialog(id, +e.target.dataset.v); };
  }

  // ---------- 6. Run Report ----------
  function vReport() {
    $("#actions").innerHTML = `<button class="btn" disabled>Share</button><button class="btn" disabled>Export to PDF</button>`;
    const ms = D.metrics, types = [...new Set(D.rows.map((r) => r.t))];
    const verdict = (v) => { const bad = ms.filter((m) => failRate(v, m.id) * 100 > D.gate.maxFail); return { pass: !bad.length, bad }; };
    const q = { a: 0, b: 0, both: 0, none: 0 };
    D.rows.forEach((r) => { const A = val(r, 0, "kqa") >= D.gate.pass, B = val(r, 1, "kqa") >= D.gate.pass; q[A && B ? "both" : A ? "a" : B ? "b" : "none"]++; });
    const bar = (label, x1, x2, pct) => `<div class="bar"><span>${label}</span><div class="t"><i class="c1" style="width:${x1 * 100}%"></i><span style="${x1 > 0.85 ? "color:#fff" : ""}">${pct ? Math.round(x1 * 100) + "%" : f2(x1)}</span></div><div class="t"><i class="c2" style="width:${x2 * 100}%"></i><span style="${x2 > 0.85 ? "color:#fff" : ""}">${pct ? Math.round(x2 * 100) + "%" : f2(x2)}</span></div></div>`;
    $("#content").innerHTML = `
      <div class="card" id="concl"><h2>Conclusion Summary</h2><p class="sub">General Performance · Correctness Threshold ${D.gate.pass} · Fail Threshold ${D.gate.maxFail}%</p>
        <div class="grid g2">${D.versions.map((v, i) => { const r = verdict(i); return `<div class="verdict ${r.pass ? "pass" : "fail"}"><span class="big">${r.pass ? "Pass" : "Fail"}</span><span><b>${v.name}</b><br>${r.pass ? "모든 Metric이 기준 안이에요." : `${r.bad.length} metrics not met: ${r.bad.map((m) => m.name).join(", ")}`}</span></div>`; }).join("")}</div></div>
      <div class="grid g2">
        <div class="card" id="fail-card"><h2>Metric Fail Rate Detail</h2><p class="sub">Metric별 실패한 행의 비율이에요.</p><div class="legend"><span><i class="c1"></i>v1</span><span><i class="c2"></i>v2</span></div>
          <div class="bars">${ms.map((m) => bar(m.name, failRate(0, m.id), failRate(1, m.id), true)).join("")}</div></div>
        <div class="card"><h2>Score Average</h2><p class="sub">Metric별 평균 점수예요.</p><div class="legend"><span><i class="c1"></i>v1</span><span><i class="c2"></i>v2</span></div>
          <div class="bars">${ms.map((m) => bar(m.name, mean(D.rows.map((r) => val(r, 0, m.id))), mean(D.rows.map((r) => val(r, 1, m.id))))).join("")}</div></div>
        <div class="card" id="meta-card"><h2>Metadata Incorrect Rate</h2><p class="sub">Key Question Answerability를 report_type으로 나눈 실패율이에요.</p><div class="legend"><span><i class="c1"></i>v1</span><span><i class="c2"></i>v2</span></div>
          <div class="bars">${types.map((t) => { const rs = D.rows.filter((r) => r.t === t); return bar(t, failRate(0, "kqa", rs), failRate(1, "kqa", rs), true); }).join("")}</div></div>
        <div class="card" id="cmp-card"><h2>Version Detail · Metric Comparison</h2><p class="sub">Key Question Answerability 기준으로 두 Version을 행 단위로 비교했어요.</p>
          <div class="quad"><div><b>${q.a}</b>Only A Correct (v1만 통과)</div><div><b>${q.b}</b>Only B Correct (v2만 통과)</div><div><b>${q.both}</b>Both Version Correct</div><div><b>${q.none}</b>Both Version Incorrect</div></div></div>
      </div>
      <div class="card" id="reason-card"><h2>Fail Reason Breakdown</h2><p class="sub">v1에서 Key Question Answerability가 낮았던 행의 reason을 묶었어요.</p>
        <table><tr><th>사유 묶음</th><th>행 수</th><th>해당 유형</th><th>다음 조치</th></tr>
        <tr><td>특집·포커스 이슈의 결론과 시사점을 담지 않음</td><td class="num">3</td><td>정기 시황</td><td>지시문에 유형별 핵심 질문을 명시 (v2에서 반영)</td></tr>
        <tr><td>시장 규모 통계와 변화율이 빠짐</td><td class="num">2</td><td>이슈 정리형</td><td>수치 질문을 필수 항목으로 지정 (v2에서 반영)</td></tr></table>
        <div class="note" style="margin-top:12px"><b>남은 확인 사항.</b> v2는 통과했지만 ID 4에서 Faithfulness가 0.82에서 0.71로 내려갔어요. 질문에 답하려다 원문에 없는 수치를 쓴 경우예요. 지표 하나만 올리는 개선은 다른 지표를 떨어뜨릴 수 있어서, 개선 전후를 여러 지표로 함께 봐요.</div></div>${qBreakdown()}`;
  }
  // 질문별 답변 여부 (목데이터): 행의 Key Question 점수만큼의 질문 수를, v1 은 v1order 순서로, v2 는 우선순위 순서로 답한 것으로 둔다
  function answered(r, v) {
    const set = D.questionSets[r.t], n = set.q.length, k = Math.round(r.s[v][2] * n);
    const order = v === 0 ? set.v1order : set.q.map((_, i) => i);
    return set.q.map((_, i) => order.indexOf(i) < k);
  }
  function qsetHtml() {
    const t = S.qtab, set = D.questionSets[t], add = S.qadd[t] || [];
    return `<div class="sect" id="qset"><div class="h"><span>Key Question Set <span class="tag blue">Reference Key: key_questions</span></span><span class="tag gray">유형별 질문 ${Object.values(D.questionSets).reduce((a, x) => a + x.q.length, 0)}개</span></div>
      <div class="b"><p style="color:var(--muted);margin:0 0 10px">보고서 유형마다 '요약이 답해야 하는 질문'을 관리해요. Benchmark Set의 report_type에 맞는 질문 묶음이 key_questions 열로 들어가고, Key Question Answerability가 이 질문으로 채점해요. 위에 있을수록 먼저 답해야 하는 질문이에요.</p>
      <div class="tabs" id="qtabs">${Object.keys(D.questionSets).map((k) => `<button class="${k === t ? "on" : ""}" data-q="${k}">${k} <small>${D.questionSets[k].q.length + (S.qadd[k] || []).length}</small></button>`).join("")}</div>
      <table id="qtable"><tr><th style="width:56px">우선순위</th><th>질문</th><th style="width:90px">구분</th><th style="width:70px">사용</th></tr>
      ${set.q.map((q, i) => `<tr><td class="num">${i + 1}</td><td>${esc(q)}</td><td><span class="tag ${i < 3 ? "blue" : "gray"}">${i < 3 ? "필수" : "선택"}</span></td><td><input type="checkbox" data-off="${t}|${i}" ${S.qoff[t + "|" + i] ? "" : "checked"}></td></tr>`).join("")}
      ${add.map((q, i) => `<tr><td class="num">${set.q.length + i + 1}</td><td>${esc(q)}</td><td><span class="tag warn">추가됨</span></td><td><button class="btn sm" data-del="${i}">삭제</button></td></tr>`).join("")}</table>
      <div style="display:flex;gap:8px;margin-top:10px"><input id="q-new" placeholder="이 유형의 요약이 답해야 하는 질문을 추가해 보세요" style="flex:1"><button class="btn" id="q-add">+ Add Question</button></div>
      <p style="color:var(--muted);font-size:13px;margin:8px 0 0">추가하거나 끈 질문은 다음 Run부터 반영돼요. 이 튜토리얼의 준비된 결과는 처음 질문 묶음으로 채점한 값이에요.</p></div></div>`;
  }
  function qsetBind() {
    $("#qtabs").onclick = (e) => { const b = e.target.closest("[data-q]"); if (b) { S.qtab = b.dataset.q; save(); render(); } };
    $("#q-add").onclick = () => { const v = $("#q-new").value.trim(); if (!v) return; (S.qadd[S.qtab] = S.qadd[S.qtab] || []).push(v); save(); render(); };
    $("#qtable").onclick = (e) => { if (e.target.dataset.del !== undefined) { S.qadd[S.qtab].splice(+e.target.dataset.del, 1); save(); render(); } };
    $("#qtable").onchange = (e) => { if (e.target.dataset.off) { S.qoff[e.target.dataset.off] = !e.target.checked; save(); } };
  }
  function qBreakdown() {
    const rows = [];
    Object.keys(D.questionSets).forEach((t) => { const rs = D.rows.filter((r) => r.t === t);
      D.questionSets[t].q.forEach((q, i) => { const p = [0, 1].map((v) => rs.filter((r) => answered(r, v)[i]).length / rs.length); rows.push([t, i + 1, q, p[0], p[1]]); }); });
    const cell = (x) => `<td class="num"><span class="sc ${x < 0.5 ? "lo" : x >= 0.75 ? "hi" : "mid"}">${Math.round(x * 100)}%</span></td>`;
    return `<div class="card" id="q-card"><h2>Key Question Breakdown</h2><p class="sub">질문마다 '그 질문에 답한 요약의 비율'이에요. 어떤 질문이 빠지는지 이름으로 보여요.</p>
      <table><tr><th>유형</th><th>우선순위</th><th>질문</th><th>v1</th><th>v2</th></tr>${rows.map((r) => `<tr><td>${r[0]}</td><td class="num">${r[1]}</td><td>${esc(r[2])}</td>${cell(r[3])}${cell(r[4])}</tr>`).join("")}</table></div>`;
  }
  const VIEWS = [vApp, vBench, vCriteria, vRun, vHistory, vReport];

  // ---------- 안내 말풍선 ----------
  const GUIDES = [
    [{ sel: "#app-card", title: "평가 대상을 먼저 등록해요", body: "Datumo Eval에서는 평가할 서비스를 Application이라고 불러요. '예시 값 채우기'를 누르고 Create를 눌러 주세요." },
     { sel: "#f-in", title: "요약 Agent의 입력은 보고서예요", body: "기본값은 query지만 요약은 질문이 아니라 문서를 받아요. 그래서 Input Key를 document로 바꿔요. 이 이름이 뒤에서 Benchmark Set의 열, 지표의 {{document}}와 이어져요." }],
    [{ sel: "#upload", title: "평가에 쓸 보고서를 올려요", body: "Task 하나에는 Benchmark Set 하나가 붙어요. Upload File을 눌러 준비된 12건을 올려 주세요." },
     { sel: "#bench-table", title: "세 가지 종류의 열이 있어요", body: "Input은 Agent에 들어가는 값, Reference는 채점할 때 참고하는 값, Metadata는 결과를 나눠 볼 때 쓰는 값이에요. report_type을 꼭 넣어 두세요. 유형마다 좋은 요약의 기준이 달라요." }],
    [{ sel: "#gp", title: "Criteria는 네 영역으로 나뉘어요", body: "General Performance, Module Performance, Policy & UX, Safety예요. 요약 품질은 General Performance에 Task로 둬요." },
     { sel: "#mcards", title: "Metric을 붙여요", body: "+ Add Metric을 눌러 기본 지표 두 개와 직접 만든 지표 한 개를 추가해 주세요. 기본 지표는 '사실이 맞는가'와 '전반적으로 잘 줄였는가'를 보고, 직접 만든 지표는 '핵심을 담았는가'를 봐요." },
     { sel: "#qset", title: "질문은 여기서 관리해요", body: "'핵심을 담았는가'는 유형별 질문 묶음으로 채점해요. 정기 시황, 이슈 정리형, 이슈 제언형 탭을 눌러 질문을 보고, 고객이 중요하게 보는 질문을 추가하거나 끌 수 있어요. 무엇이 핵심인지는 이 질문 목록으로 고객과 합의해요." }],
    [{ sel: "#run", title: "이제 실행해요", body: "Run Evaluation을 누르면 Version과 Task를 고르는 창이 열려요." }],
    [{ sel: "#hist", title: "평균 뒤에 숨은 행을 봐요", body: "v1의 Key Question 열에 빨간 칸이 모여 있어요. Faithfulness와 Summarization은 높은데 이 지표만 낮은 행이 있어요. 사실은 맞지만 핵심 질문에 답하지 않은 요약이에요." },
     { sel: "#hist tr[data-row='1']", title: "ID 1을 눌러 보세요", body: "Row Detail에서 Output과 Metric별 Score, Reason을 볼 수 있어요. v1과 v2 탭을 바꿔 가며 비교해 보세요." }],
    [{ sel: "#concl", title: "합격 여부부터 봐요", body: "v1은 평균 점수가 나쁘지 않았지만 Fail이에요. Key Question Answerability에서 실패한 행이 기준(10%)보다 많았기 때문이에요." },
     { sel: "#meta-card", title: "어떤 유형에서 틀렸나요", body: "v1의 실패는 정기 시황에 몰려 있어요. Metadata에 report_type을 넣어 둔 덕분에 바로 보여요." },
     { sel: "#cmp-card", title: "개선이 진짜인지 확인해요", body: "v2만 통과한 행이 5개, v1만 통과한 행은 0개예요. 좋아진 행만 있고 나빠진 행은 없다는 뜻이에요." },
     { sel: "#reason-card", title: "사유가 다음 개선의 재료예요", body: "reason을 묶으면 지시문을 어떻게 고칠지가 나와요. 다만 ID 4처럼 다른 지표가 내려간 곳도 함께 확인해요." },
     { sel: "#q-card", title: "빠진 질문을 이름으로 봐요", body: "v1은 정기 시황의 특집 질문 세 개에 거의 답하지 못했어요. 점수 하나가 아니라 질문 단위로 보면 지시문에 무엇을 넣을지가 바로 정해져요." }]
  ];
  let G = null;
  function guide(i, list) {
    const items = list || GUIDES[S.step];
    if (!items || !items[i]) return endGuide();
    G = { items, i };
    const el = $(items[i].sel);
    if (!el || !el.getClientRects().length) return endGuide();
    el.scrollIntoView({ block: "nearest" });
    const r = el.getBoundingClientRect(), ring = $("#ring"), b = $("#bubble");
    ring.hidden = b.hidden = false;
    Object.assign(ring.style, { left: r.left - 5 + "px", top: r.top - 5 + "px", width: r.width + 10 + "px", height: r.height + 10 + "px" });
    b.innerHTML = `<h3>${items[i].title}</h3><p>${items[i].body}</p><div class="row"><span>${i + 1} / ${items.length}</span><span><button class="btn sm ghost" id="g-skip">건너뛰기</button> <button class="btn sm primary" id="g-next">${i + 1 < items.length ? "다음" : "확인"}</button></span></div>`;
    const bw = 330, bh = b.offsetHeight, vw = innerWidth, vh = innerHeight;
    let top = r.bottom + 14, left = Math.min(Math.max(12, r.left), vw - bw - 12);
    if (top + bh > vh - 12) top = r.top - bh - 14;
    if (top < 12) { top = Math.min(Math.max(12, r.top), vh - bh - 12); left = r.right + 14 + bw < vw ? r.right + 14 : Math.max(12, r.left - bw - 14); }
    Object.assign(b.style, { top: top + "px", left: left + "px" });
    $("#g-next").onclick = () => guide(i + 1, items);
    $("#g-skip").onclick = endGuide;
    $("#g-next").focus();
  }
  function endGuide() { G = null; $("#ring").hidden = $("#bubble").hidden = true; }

  // ---------- 대화상자, 알림 ----------
  function openDialog(html) { endGuide(); $("#dialog").innerHTML = html; $("#dialog").hidden = $("#scrim").hidden = false; }
  function closeDialog() { endGuide(); $("#dialog").hidden = $("#scrim").hidden = true; }
  function toast(msg) { $("#hint").textContent = msg; $("#hint").style.color = "var(--bad)"; setTimeout(() => { $("#hint").style.color = ""; frame(); }, 3500); }

  document.addEventListener("click", (e) => {
    if (e.target.closest("[data-close]") || e.target.id === "scrim") closeDialog();
    const s = e.target.closest("[data-go]");
    if (s && s.dataset.go !== "") go(+s.dataset.go);
  });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") { if (G) endGuide(); else closeDialog(); } });
  addEventListener("resize", () => { if (G) guide(G.i, G.items); });
  $("#prev").onclick = () => go(S.step - 1);
  $("#next").onclick = () => go(S.step + 1);
  $("#help").onclick = () => guide(0);
  $("#restart").onclick = () => { S = init(); save(); go(0); };
  render();
})();
