/* 약속 잡아줘 — 한 페이지 앱 */
(() => {
  "use strict";
  const $app = document.getElementById("app");
  const $toast = document.getElementById("toast");
  const WEEK = "일월화수목금토";
  const COLORS = ["#5b45f0", "#ff7a59", "#12a26b", "#e0559a", "#2f80ed", "#d98a00", "#8e44ad", "#00a3a3"];
  const ICON = {
    mic: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 14a3 3 0 0 0 3-3V5a3 3 0 0 0-6 0v6a3 3 0 0 0 3 3zm5-3a5 5 0 0 1-10 0H5a7 7 0 0 0 6 6.92V21h2v-3.08A7 7 0 0 0 19 11z"/></svg>',
    share: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 12v7a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-7"/><path d="M12 3v13"/><path d="M7 8l5-5 5 5"/></svg>',
    copy: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h10"/></svg>',
    spark: '<svg class="spark" viewBox="0 0 24 24" fill="#ffc94d"><path d="M12 2l2.2 6.3L20.5 10l-6.3 2.2L12 18.5l-2.2-6.3L3.5 10l6.3-1.7z"/><circle cx="19" cy="19" r="2"/></svg>',
    cal: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="5" width="18" height="16" rx="3"/><path d="M8 3v4M16 3v4M3 10h18"/></svg>',
    check: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>',
    step: {
      view_people: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><circle cx="9" cy="8" r="3.2"/><path d="M3.5 19c.8-3 3-4.6 5.5-4.6s4.7 1.6 5.5 4.6"/><circle cx="17" cy="9" r="2.4"/><path d="M16 14.6c2 .2 3.6 1.6 4.3 4.4"/></svg>',
      rank_dates: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><rect x="3" y="5" width="18" height="16" rx="3"/><path d="M8 3v4M16 3v4M3 10h18"/></svg>',
      rank_places: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M12 21s-6.5-5.6-6.5-11a6.5 6.5 0 0 1 13 0c0 5.4-6.5 11-6.5 11z"/><circle cx="12" cy="10" r="2.4"/></svg>',
      search_food: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M7 3v8M5 3v5a2 2 0 0 0 4 0V3M7 11v10M17 3c-2 1.5-3 4-3 7h3v11"/></svg>',
      ask_person: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M4 5h16v11H9l-5 4z"/><path d="M10 9.5a2 2 0 1 1 2.8 1.8c-.5.3-.8.7-.8 1.2"/></svg>',
      propose: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>',
    },
  };
  const EXAMPLES = [
    "금요일은 야근이라 안 돼요. 판교에서 출발하고 고기는 별로예요",
    "회사가 을지로예요. 수요일 빼고 다 돼요! 매운 건 못 먹어요",
    "노원 살아요. 목요일이 제일 좋고 술 한잔하고 싶어요",
    "아무 날이나 괜찮아요. 홍대 근처고 3만 원 넘으면 부담돼요",
  ];

  // ---------- 작은 도구 ----------
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const color = (name) => { let h = 0; for (const c of name) h = (h * 31 + c.charCodeAt(0)) >>> 0; return COLORS[h % COLORS.length]; };
  const avatar = (name) => `<span class="avatar" style="background:${color(name)}">${esc(name.slice(0, 1))}</span>`;
  const won = (n) => n ? `${Math.round(n / 1000) >= 10 ? (n / 10000).toLocaleString("ko-KR") + "만" : n.toLocaleString("ko-KR")}원` : "";
  const dlabel = (d) => { const x = new Date(d + "T00:00:00"); return `${x.getMonth() + 1}/${x.getDate()}(${WEEK[x.getDay()]})`; };
  const timeLabel = (t) => { if (!t) return ""; const [h, m] = t.split(":").map(Number); const ap = h < 12 ? "오전" : (h < 18 ? "오후" : "저녁"); const hh = h > 12 ? h - 12 : h; return `${ap} ${hh}시${m ? " " + m + "분" : ""}`; };

  function toast(msg, ms = 2600) {
    $toast.textContent = msg; $toast.hidden = false;
    clearTimeout(toast.t); toast.t = setTimeout(() => ($toast.hidden = true), ms);
  }

  async function api(path, body) {
    const res = await fetch(path, body === undefined ? {} : {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    });
    let data = {};
    try { data = await res.json(); } catch (_) { /* 빈 응답 */ }
    if (!res.ok) throw new Error(data.error || "잠깐 문제가 생겼어요. 다시 해 주세요.");
    return data;
  }

  const me = {
    get: (id) => { try { return JSON.parse(localStorage.getItem("yaksok:" + id) || "null"); } catch (_) { return null; } },
    set: (id, v) => localStorage.setItem("yaksok:" + id, JSON.stringify(v)),
  };
  const lastName = { get: () => localStorage.getItem("yaksok:name") || "", set: (n) => localStorage.setItem("yaksok:name", n) };

  function go(path) { history.pushState({}, "", path); route(); }
  window.addEventListener("popstate", route);
  document.addEventListener("click", (e) => {
    const a = e.target.closest("a[data-go]");
    if (a) { e.preventDefault(); go(a.getAttribute("href")); }
  });

  // 입력 중인 글이 다시 그릴 때 날아가지 않게
  function keepInputs(fn) {
    const saved = {};
    $app.querySelectorAll("[data-keep]").forEach((el) => (saved[el.dataset.keep] = el.value));
    const act = document.activeElement;
    const focusKey = act && act.dataset ? act.dataset.keep : null;
    const sel = focusKey ? [act.selectionStart, act.selectionEnd] : null;
    fn();
    $app.querySelectorAll("[data-keep]").forEach((el) => { if (saved[el.dataset.keep] !== undefined) el.value = saved[el.dataset.keep]; });
    if (focusKey) {
      const el = $app.querySelector(`[data-keep="${focusKey}"]`);
      if (el) { el.focus(); try { el.setSelectionRange(sel[0], sel[1]); } catch (_) { /* 선택 범위 없음 */ } }
    }
  }

  // 음성으로 말하기 (지원하는 브라우저만)
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  function bindMic(root) {
    root.querySelectorAll(".mic").forEach((btn) => {
      if (!SR) { btn.hidden = true; return; }
      btn.addEventListener("click", () => {
        const ta = btn.parentElement.querySelector("textarea");
        if (btn.rec) { btn.rec.stop(); return; }
        const rec = new SR();
        rec.lang = "ko-KR"; rec.interimResults = true; rec.continuous = false;
        const base = ta.value ? ta.value.trimEnd() + " " : "";
        rec.onresult = (ev) => { ta.value = base + Array.from(ev.results).map((r) => r[0].transcript).join(""); };
        rec.onend = () => { btn.classList.remove("is-on"); btn.rec = null; };
        rec.onerror = () => toast("음성을 듣지 못했어요. 글로 써 주셔도 돼요.");
        btn.rec = rec; btn.classList.add("is-on"); rec.start();
      });
    });
  }

  async function shareLink(doc) {
    const url = `${location.origin}/m/${doc.id}`;
    const text = `[${doc.title}] 약속 잡을게요!\n링크 눌러서 되는 날·출발지·먹고 싶은 거 편하게 한마디만 남겨 주세요. 나머지는 AI가 정해 줘요 🙌`;
    if (navigator.share) {
      try { await navigator.share({ title: doc.title, text, url }); return; } catch (e) { if (e.name === "AbortError") return; }
    }
    try { await navigator.clipboard.writeText(`${text}\n${url}`); toast("링크와 안내 문구를 복사했어요. 단톡방에 붙여 넣어 주세요."); }
    catch (_) { prompt("이 주소를 복사해 단톡방에 붙여 주세요", url); }
  }

  // ---------- 처음 화면 ----------
  function viewHome() {
    document.title = "약속 잡아줘";
    $app.innerHTML = `
      <section class="hero">
        <h1>단톡방 약속,<br><em>링크 하나</em>로 끝내요</h1>
        <p>각자 되는 날·출발지·먹고 싶은 걸 편하게 말하면<br>AI가 날짜, 모두에게 공평한 장소, 식당까지 정해 드려요.</p>
        <div class="demo-chat" aria-hidden="true">
          <span class="bubble"><b>민수</b>금요일 야근… 판교에서 가요</span>
          <span class="bubble"><b>지은</b>수요일 빼고 다 돼! 매운 건 못 먹어</span>
          <span class="bubble"><b>현우</b>노원 살아, 목요일 최고 🍻</span>
          <span class="bubble"><b>서연</b>아무 날이나! 홍대 근처예요</span>
          <span class="bubble bubble--ai"><b>AI</b>12/17(목) 저녁 7시, 건대입구 어때요? 모두 35분 안이에요</span>
        </div>
      </section>

      <form class="card" id="create" autocomplete="off">
        <p class="eyebrow">새 약속 만들기</p>
        <h2 class="card__title">어떤 모임이에요?</h2>
        <p class="card__sub">만들면 단톡방에 보낼 링크가 생겨요. 로그인은 필요 없어요.</p>
        <div class="field">
          <label for="f-title">모임 이름</label>
          <input class="input" id="f-title" data-keep="title" maxlength="40" placeholder="예: 연말 동기 모임" required>
        </div>
        <div class="field">
          <label for="f-when">언제쯤 만날까요?</label>
          <input class="input" id="f-when" data-keep="when" maxlength="80" placeholder="예: 다음 주 평일 저녁">
          <div class="chips examples" id="when-chips">
            ${["다음 주 평일 저녁", "이번 주말 점심", "12월 셋째 주", "앞으로 2주 안"].map((t) => `<button type="button" class="chip">${t}</button>`).join("")}
          </div>
        </div>
        <div class="field">
          <label for="f-name">내 이름(닉네임)</label>
          <input class="input" id="f-name" data-keep="name" maxlength="12" placeholder="예: 민수" required value="${esc(lastName.get())}">
        </div>
        <div class="field">
          <label for="f-said">내 조건도 지금 말해 둘까요? <span class="muted">(나중에 해도 돼요)</span></label>
          <div class="say">
            <textarea class="textarea" id="f-said" data-keep="said" maxlength="400" placeholder="예: 금요일은 안 되고, 판교에서 출발해요. 고기는 별로예요"></textarea>
            <button type="button" class="mic" aria-label="말로 입력">${ICON.mic}</button>
          </div>
        </div>
        <button class="btn btn--block" type="submit">링크 만들기</button>
        <p class="error" id="create-err" hidden></p>
      </form>

      <section class="card card--flat">
        <h2 class="card__title" style="margin-bottom:14px">이렇게 써요</h2>
        <ol class="steps">
          <li><span class="num">1</span><div><b>링크를 단톡방에 올려요</b><span>앱 설치도 로그인도 없어요.</span></div></li>
          <li><span class="num">2</span><div><b>각자 편하게 한마디</b><span>"금요일 안 돼, 판교에서 가, 회는 못 먹어" — 말로 해도 돼요.</span></div></li>
          <li><span class="num">3</span><div><b>AI가 정하고, 다 같이 👍</b><span>날짜·중간 지점·식당을 정하고, 엇갈리면 AI가 대신 물어봐요.</span></div></li>
        </ol>
      </section>
      <p class="footer"><a href="/m/demo" data-go>예시 약속 구경하기 →</a><br><br>2026 세종사이버대학교 AI응용소프트웨어공학과 공모전 출품작</p>`;

    const form = $app.querySelector("#create");
    form.querySelectorAll("#when-chips .chip").forEach((c) => c.addEventListener("click", () => { form.querySelector("#f-when").value = c.textContent; }));
    bindMic(form);
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const btn = form.querySelector('button[type="submit"]');
      const err = form.querySelector("#create-err");
      const body = {
        title: form.querySelector("#f-title").value.trim(),
        when: form.querySelector("#f-when").value.trim(),
        name: form.querySelector("#f-name").value.trim(),
        said: form.querySelector("#f-said").value.trim(),
      };
      btn.disabled = true; btn.innerHTML = '<span class="spinner"></span> 만드는 중'; err.hidden = true;
      try {
        const r = await api("/api/meetings", body);
        me.set(r.id, { person_id: r.person_id, token: r.token, name: body.name });
        lastName.set(body.name);
        sessionStorage.setItem("yaksok:new", r.id);
        go(`/m/${r.id}`);
      } catch (ex) {
        err.textContent = ex.message; err.hidden = false;
        btn.disabled = false; btn.textContent = "링크 만들기";
      }
    });
  }

  // ---------- 약속 화면 ----------
  let state = { id: null, doc: null, editing: false, timer: null, sig: "" };

  async function viewMeeting(id) {
    state = { id, doc: null, editing: false, timer: null, sig: "" };
    $app.innerHTML = '<div class="loading"><span class="spinner"></span></div>';
    await refresh(true);
  }

  async function refresh(first = false) {
    if (!state.id) return;
    clearTimeout(state.timer);
    try {
      const doc = await api(`/api/m/${state.id}`);
      const sig = JSON.stringify(doc);
      if (sig !== state.sig) {
        const wasRunning = state.doc && state.doc.planning && state.doc.planning.running;
        state.doc = doc; state.sig = sig;
        keepInputs(renderMeeting);
        if (wasRunning && !doc.planning.running && doc.plan) {
          const top = $app.querySelector(".plan");
          if (top) top.scrollIntoView({ behavior: "smooth", block: "start" });
        }
      }
    } catch (ex) {
      if (first) { $app.innerHTML = `<div class="card"><h2 class="card__title">약속을 찾지 못했어요</h2><p class="card__sub">${esc(ex.message)}</p><a class="btn btn--block" href="/" data-go>새 약속 만들기</a></div>`; return; }
    }
    const fast = state.doc && state.doc.planning && state.doc.planning.running;
    state.timer = setTimeout(() => refresh(), fast ? 1000 : 3500);
  }

  function renderMeeting() {
    const doc = state.doc;
    const mine = me.get(doc.id);
    const myP = mine && doc.people.find((p) => p.id === mine.person_id);
    const answered = doc.people.filter((p) => p.parsed);
    document.title = `${doc.title} · 약속 잡아줘`;
    const isNew = sessionStorage.getItem("yaksok:new") === doc.id;

    const myQuestions = myP ? doc.questions.filter((q) => q.to === myP.id && !q.answer) : [];
    const planStale = doc.plan && answered.some((p) => p.updated && p.updated > doc.plan.made);

    $app.innerHTML = `
      <section class="mhead">
        <span class="when">${ICON.cal.replace("<svg", '<svg width="15" height="15"')} ${esc(doc.range.label)}</span>
        <h1>${esc(doc.title)}</h1>
        <div class="people">
          ${doc.people.map((p) => `<span class="who ${p.parsed ? "" : "is-wait"}">${avatar(p.name)}${esc(p.name)}${p.host ? ' <span class="tag">방장</span>' : ""}${p.parsed ? "" : " · 답 기다리는 중"}</span>`).join("")}
          <button class="who invite" id="invite" type="button">+ 친구 부르기</button>
        </div>
      </section>

      ${isNew ? shareCard(doc) : ""}
      ${doc.planning.running ? thinkingCard(doc) : ""}
      ${myQuestions.map(questionCard).join("")}
      ${doc.plan && !doc.planning.running ? planCard(doc, myP) : ""}
      ${doc.planning.error && !doc.planning.running ? `<div class="card card--flat"><p class="error" style="margin:0">${esc(doc.planning.error)}</p></div>` : ""}
      ${doc.id === "demo" ? demoCard() : myCard(doc, myP)}
      ${othersCard(doc, myP)}
      ${doc.status === "confirmed" ? settleCard(doc, myP) : ""}
      <p class="footer"><a href="/" data-go>새 약속 만들기</a></p>
      ${doc.id === "demo" ? "" : dock(doc, answered, planStale)}`;

    bindMeeting(doc, mine, myP);
  }

  function demoCard() {
    return `<section class="card" style="border:2px solid var(--brand-soft)">
      <p class="eyebrow">예시 약속이에요</p>
      <h2 class="card__title">네 사람 일정이 하루씩 다 엇갈렸던 회식</h2>
      <p class="card__sub" style="margin-bottom:14px">AI가 도윤 님에게 대신 물어보고, 답을 받아 다시 정한 결과예요. 구경만 할 수 있어요.</p>
      <a class="btn btn--block" href="/" data-go>내 약속 만들어 보기</a>
    </section>`;
  }

  function shareCard(doc) {
    const url = `${location.origin}/m/${doc.id}`;
    return `<section class="card" id="share">
      <p class="eyebrow">링크가 만들어졌어요 🎉</p>
      <h2 class="card__title">단톡방에 이 링크를 올려 주세요</h2>
      <p class="card__sub">친구들이 링크를 눌러 한마디씩 남기면, 여기에서 다 같이 볼 수 있어요.</p>
      <div class="linkbox"><span>${esc(url.replace(/^https?:\/\//, ""))}</span><button class="btn btn--sm btn--ghost" id="copy" type="button">${ICON.copy}복사</button></div>
      <button class="btn btn--yellow btn--block" id="share-btn" type="button">${ICON.share}단톡방에 보내기</button>
      <div class="preview">[${esc(doc.title)}] 약속 잡을게요!
링크 눌러서 되는 날·출발지·먹고 싶은 거 편하게 한마디만 남겨 주세요 🙌
${esc(url)}</div>
    </section>`;
  }

  function thinkingCard(doc) {
    const steps = doc.planning.steps || [];
    return `<section class="card thinking">
      <h2 class="card__title">${ICON.spark} AI가 약속을 정하고 있어요</h2>
      <p class="card__sub">${doc.people.filter((p) => p.parsed).length}명의 조건을 맞춰 보는 중이에요. 보통 20~30초 걸려요.</p>
      <ol class="tl">
        ${steps.map((s) => `<li><span class="dot">${ICON.step[s.kind] || ICON.check}</span><div><b>${esc(s.title)}</b><span>${esc(s.text)}</span></div></li>`).join("")}
        <li class="is-now"><span class="dot">${ICON.spark.replace('class="spark"', 'class="spark" style="width:15px;height:15px"').replace('fill="#ffc94d"', 'fill="#3a2a00"')}</span><div><b>${steps.length ? "다음 단계 생각 중" : "조건 읽는 중"}</b><div class="shimmer"></div></div></li>
      </ol>
    </section>`;
  }

  function questionCard(q) {
    return `<section class="card question" data-q="${esc(q.id)}">
      <h2 class="card__title">AI가 물어봐요</h2>
      <p style="margin:0;font-size:16px">${esc(q.text)}</p>
      <div class="choices">${q.choices.map((c) => `<button class="btn btn--sm btn--line" data-answer="${esc(c)}" type="button">${esc(c)}</button>`).join("")}</div>
    </section>`;
  }

  function planCard(doc, myP) {
    const p = doc.plan;
    const voters = doc.people.filter((x) => x.parsed);
    const yes = voters.filter((x) => doc.votes[x.id] === "yes").length;
    const myVote = myP ? doc.votes[myP.id] : null;
    const confirmed = doc.status === "confirmed";
    const waiting = p.status === "waiting_answers" && doc.questions.some((q) => !q.answer);
    const maxMin = Math.max(30, ...p.travel.map((t) => t.min || 0));
    const isHost = myP && myP.host;
    return `<section class="card plan">
      <div class="plan__top">
        <span class="badge ${confirmed ? "is-ok" : ""}">${confirmed ? "✓ 약속 확정" : waiting ? "답을 기다리는 임시 안" : "AI가 정한 안"}</span>
        <h2 class="plan__headline">${esc(p.date_label)} ${esc(timeLabel(p.time))}<br>${esc(p.station)}역${p.area && p.area !== p.station ? ` <span style="font-weight:500;opacity:.85">· ${esc(p.area)}</span>` : ""}</h2>
        <div class="plan__meta">${p.restaurants.length ? `🍽️ ${esc(p.restaurants[0].name)}` : "식당은 투표하면서 같이 골라요"}</div>
      </div>
      <div class="plan__body">
        <div class="sec">
          <h3>모두의 이동 시간 (지하철 어림)</h3>
          <div class="bars">
            ${p.travel.map((t) => `<div class="bar">
              <span class="bar__name">${esc(t.name)}</span>
              <span class="bar__track"><span class="bar__fill" style="width:${t.min == null ? 0 : Math.max(6, (t.min / maxMin) * 100)}%"></span></span>
              <span class="bar__min">${t.min == null ? "?" : t.min === 0 ? "0분" : "약 " + t.min + "분"}</span>
              <span class="bar__from">${t.from ? esc(t.from) + "역에서" + (t.transfers ? ` · 환승 ${t.transfers}번` : "") : "출발지 모름"}</span>
            </div>`).join("")}
          </div>
        </div>
        ${p.restaurants.length ? `<div class="sec"><h3>식당 후보</h3>
          ${p.restaurants.map((r, i) => `<div class="rest">
            <span class="rest__no">${i + 1}</span>
            <div style="flex:1;min-width:0"><div class="rest__name">${esc(r.name)}</div>
              <div class="rest__cat">${esc(r.category)}${r.m != null ? ` · 역에서 ${r.m}m` : ""}</div>
              <div class="rest__why">${esc(r.why)}</div></div>
            <a href="${esc(r.link)}" target="_blank" rel="noopener">영업시간·리뷰 ↗</a>
          </div>`).join("")}
          <p class="small muted" style="margin:8px 0 0">${confirmed ? "⚠️ 가게가 그날 여는지 '영업시간·리뷰'에서 꼭 확인해 주세요." : "가게 정보는 카카오맵 기준이에요. 영업시간·휴무일은 링크에서 확인할 수 있어요."}</p></div>` : ""}
        <div class="sec"><h3>왜 이렇게 정했냐면</h3>
          <ul class="reasons">${p.reasons.map((r) => `<li>${esc(r)}</li>`).join("")}${(p.compromises || []).map((r) => `<li>${esc(r)}</li>`).join("")}</ul>
        </div>
        ${(doc.planning.steps || []).length ? `<details class="sec steps-log"><summary>AI가 정한 과정 보기 (${doc.planning.steps.length}단계)</summary>
          <ol class="tl tl--light">${doc.planning.steps.map((st) => `<li><span class="dot">${ICON.step[st.kind] || ICON.check}</span><div><b>${esc(st.title)}</b><span>${esc(st.text)}</span></div></li>`).join("")}</ol></details>` : ""}
        ${doc.questions.length ? `<div class="sec"><h3>AI가 대신 물어본 것</h3><div class="qlist">${doc.questions.map((q) => `<div class="qitem"><span class="small muted">${esc(q.to_name)} 님에게</span><br>${esc(q.text)}<br>→ ${q.answer ? `<b>${esc(q.answer)}</b>` : "아직 답 없음"}</div>`).join("")}</div></div>` : ""}
        ${confirmed ? `
          <div class="row">
            <a class="btn btn--sm" href="/api/m/${doc.id}/ics">${ICON.cal}달력에 넣기</a>
            <button class="btn btn--sm btn--yellow" id="announce" type="button">${ICON.share}공지 보내기</button>
          </div>` : `
          <div class="vote">
            <button class="btn ${myVote === "yes" ? "is-mine" : ""}" data-vote="yes" type="button" ${myP && myP.parsed ? "" : "disabled"}>👍 좋아요</button>
            <button class="btn btn--line ${myVote === "no" ? "is-mine" : ""}" data-vote="no" type="button" ${myP && myP.parsed ? "" : "disabled"}>다른 안이 좋아요</button>
          </div>
          <div class="voters">${voters.map((x) => `<span class="v ${doc.votes[x.id] || ""}">${esc(x.name)} ${doc.votes[x.id] === "yes" ? "👍" : doc.votes[x.id] === "no" ? "🙅" : "…"}</span>`).join("")}
            <span style="margin-left:auto">${yes}/${voters.length}명 찬성${isHost && yes > 0 ? ` · <a href="#" id="confirm">방장 확정</a>` : ""}</span></div>
          ${myP && myP.parsed ? "" : '<p class="small muted" style="margin:10px 0 0">아래에 내 조건을 남기면 투표할 수 있어요.</p>'}`}
      </div>
    </section>`;
  }

  function factsHTML(a, dates) {
    const days = a.days.map((d) => `<span class="day ${d.status}">${esc(dlabel(d.date))}${d.from ? `<small>${esc(d.from)}~</small>` : ""}</span>`).join("");
    const food = [...(a.likes || []).map((x) => `<span class="t like">👍 ${esc(x)}</span>`), ...(a.avoid || []).map((x) => `<span class="t avoid">🚫 ${esc(x)}</span>`)].join("") || '<span class="t">아무거나</span>';
    const extra = [a.budget_max ? `<span class="t">💸 1인 ${esc(won(a.budget_max))} 이하</span>` : "", a.drink === "yes" ? '<span class="t">🍺 술 마셔요</span>' : a.drink === "no" ? '<span class="t">🥤 술 안 마셔요</span>' : "", a.other ? `<span class="t">${esc(a.other)}</span>` : ""].join("");
    return `<div class="facts">
      <div class="fact"><span>날짜</span><div class="days">${days}</div></div>
      <div class="fact"><span>출발</span><div>${a.origin ? `🚇 <b>${esc(a.origin)}역</b>` : '<span class="muted">아직 몰라요</span>'}</div></div>
      <div class="fact"><span>음식</span><div class="tagline">${food}</div></div>
      ${extra ? `<div class="fact"><span>기타</span><div class="tagline">${extra}</div></div>` : ""}
    </div>`;
  }

  function myCard(doc, myP) {
    const mine = me.get(doc.id);
    if (myP && myP.parsed && !state.editing) {
      const a = myP.parsed;
      return `<section class="card understood" id="mine">
        <p class="eyebrow">${avatar(myP.name).replace('class="avatar"', 'class="avatar" style="display:inline-grid;width:20px;height:20px;font-size:11px;vertical-align:-4px;margin-right:4px;background:' + color(myP.name) + '"')}${esc(myP.name)} 님 조건</p>
        <h2 class="card__title">이렇게 이해했어요</h2>
        <p class="summary">${esc(a.summary)}</p>
        ${factsHTML(a, doc.range.dates)}
        ${a.ask_back ? `<div class="askback">🙋 ${esc(a.ask_back)} <a href="#" id="edit-inline">답하기</a></div>` : ""}
        <div class="divider"></div>
        <button class="btn btn--sm btn--line btn--block" id="edit" type="button">다르게 이해했어요 · 고쳐 말하기</button>
      </section>`;
    }
    const name = (myP && myP.name) || (mine && mine.name) || lastName.get();
    const prev = (myP && myP.said) || "";
    return `<form class="card" id="say-form" autocomplete="off">
      <p class="eyebrow">${myP ? "고쳐 말하기" : "내 조건 남기기"}</p>
      <h2 class="card__title">편하게 한마디 해 주세요</h2>
      <p class="card__sub">되는 날, 어디서 출발하는지, 먹고 싶은 것·못 먹는 것. 대충 말해도 AI가 알아들어요.</p>
      ${myP ? "" : `<div class="field"><label for="s-name">이름(닉네임)</label><input class="input" id="s-name" data-keep="sname" maxlength="12" value="${esc(name)}" placeholder="예: 지은" required></div>`}
      <div class="say">
        <textarea class="textarea" id="s-said" data-keep="ssaid" maxlength="400" required placeholder="예: 수요일 빼고 다 돼요. 회사가 을지로예요. 매운 건 못 먹어요">${esc(prev)}</textarea>
        <button type="button" class="mic" aria-label="말로 입력">${ICON.mic}</button>
      </div>
      ${myP ? "" : `<div class="chips examples">${EXAMPLES.slice(0, 2).map((t) => `<button type="button" class="chip" data-ex="${esc(t)}">"${esc(t.length > 24 ? t.slice(0, 24) + "…" : t)}"</button>`).join("")}</div>`}
      <div style="height:14px"></div>
      <button class="btn btn--block" type="submit">AI에게 전하기</button>
      ${myP ? '<button class="btn btn--sm btn--line btn--block" id="cancel-edit" type="button" style="margin-top:8px">그대로 두기</button>' : ""}
      <p class="error" id="say-err" hidden></p>
    </form>`;
  }

  function othersCard(doc, myP) {
    const others = doc.people.filter((p) => p.parsed && (!myP || p.id !== myP.id));
    if (!others.length) return "";
    return `<section class="card card--flat">
      <h2 class="card__title" style="margin-bottom:12px">다른 사람들 조건</h2>
      <div class="others">
        ${others.map((p) => `<div class="other">
          <div class="other__head">${avatar(p.name)}${esc(p.name)}</div>
          <p class="other__said">“${esc(p.said)}”</p>
          ${factsHTML(p.parsed, doc.range.dates)}
        </div>`).join("")}
      </div>
    </section>`;
  }

  function settleCard(doc, myP) {
    const s = doc.settle;
    return `<section class="card" id="settle">
      <p class="eyebrow">모임 끝나고</p>
      <h2 class="card__title">정산도 말로 해요</h2>
      <p class="card__sub">총액이랑 사정을 그냥 말해 주세요. 예: "총 12만 8천 원, 서연이는 술 안 마셨으니까 술값 2만 원은 빼 줘"</p>
      ${myP && myP.parsed ? `<form id="settle-form">
        <div class="say"><textarea class="textarea" data-keep="settle" maxlength="300" required placeholder="총 얼마였고, 누가 덜 내거나 더 내야 하는지">${s ? esc(s.said) : ""}</textarea>
        <button type="button" class="mic" aria-label="말로 입력">${ICON.mic}</button></div>
        <button class="btn btn--block" type="submit" style="margin-top:10px">나눠 줘</button>
      </form>` : ""}
      ${s ? `<div class="shares">${s.shares.map((x) => `<div class="share">${avatar(x.name)}<b>${esc(x.name)}${x.why ? `<small>${esc(x.why)}</small>` : ""}</b><span class="amt">${x.amount.toLocaleString("ko-KR")}원</span></div>`).join("")}</div>
        <p class="small muted" style="margin:10px 0 0">${esc(s.explain)} · 총 ${s.total.toLocaleString("ko-KR")}원</p>` : ""}
    </section>`;
  }

  function dock(doc, answered, planStale) {
    if (doc.planning.running) return "";
    if (doc.status === "confirmed") return "";
    const n = answered.length;
    if (n < 2) {
      return `<div class="dock"><div class="dock__inner"><p class="hint">두 명 이상 답하면 AI가 정해 줄 수 있어요 (지금 ${n}명)</p>
        <button class="btn btn--block btn--yellow" id="dock-share" type="button">${ICON.share}친구 부르기</button></div></div>`;
    }
    if (doc.plan && !planStale) return "";
    const waitN = doc.people.length - n;
    return `<div class="dock"><div class="dock__inner">
      <p class="hint">${n}명 답함${waitN ? ` · ${waitN}명 기다리는 중` : ""}${planStale ? " · 조건이 바뀌었어요" : ""}</p>
      <button class="btn btn--block" id="plan-btn" type="button">${ICON.spark.replace('class="spark"', 'style="width:20px;height:20px"')} ${doc.plan ? "바뀐 조건으로 다시 정하기" : "AI에게 정해 달라고 하기"}</button>
    </div></div>`;
  }

  function bindMeeting(doc, mine, myP) {
    const on = (sel, ev, fn) => { const el = $app.querySelector(sel); if (el) el.addEventListener(ev, fn); };
    on("#invite", "click", () => shareLink(doc));
    on("#dock-share", "click", () => shareLink(doc));
    on("#share-btn", "click", () => shareLink(doc));
    on("#copy", "click", async () => {
      try { await navigator.clipboard.writeText(`${location.origin}/m/${doc.id}`); toast("링크를 복사했어요"); } catch (_) { toast("복사하지 못했어요"); }
    });
    on("#edit", "click", () => { state.editing = true; renderMeeting(); $app.querySelector("#s-said")?.focus(); });
    on("#edit-inline", "click", (e) => { e.preventDefault(); state.editing = true; renderMeeting(); const t = $app.querySelector("#s-said"); if (t) { t.value = t.value + " "; t.focus(); } });
    on("#cancel-edit", "click", () => { state.editing = false; renderMeeting(); });
    $app.querySelectorAll("[data-ex]").forEach((c) => c.addEventListener("click", () => { $app.querySelector("#s-said").value = c.dataset.ex; }));
    bindMic($app);

    on("#say-form", "submit", async (e) => {
      e.preventDefault();
      const f = e.currentTarget;
      const btn = f.querySelector('button[type="submit"]');
      const err = f.querySelector("#say-err");
      const name = myP ? myP.name : f.querySelector("#s-name").value.trim();
      const said = f.querySelector("#s-said").value.trim();
      if (!said) return;
      btn.disabled = true; btn.innerHTML = '<span class="spinner"></span> AI가 읽는 중'; err.hidden = true;
      try {
        const r = await api(`/api/m/${doc.id}/people`, { name, said, person_id: mine?.person_id, token: mine?.token });
        me.set(doc.id, { person_id: r.person_id, token: r.token, name });
        lastName.set(name);
        state.editing = false; state.sig = "";
        await refresh();
        $app.querySelector("#mine")?.scrollIntoView({ behavior: "smooth", block: "center" });
      } catch (ex) {
        err.textContent = ex.message; err.hidden = false; btn.disabled = false; btn.textContent = "AI에게 전하기";
      }
    });

    on("#plan-btn", "click", async (e) => {
      const btn = e.currentTarget;
      btn.disabled = true; btn.innerHTML = '<span class="spinner"></span> 시작하는 중';
      sessionStorage.removeItem("yaksok:new");
      try { await api(`/api/m/${doc.id}/plan`, {}); state.sig = ""; await refresh(); window.scrollTo({ top: 0, behavior: "smooth" }); }
      catch (ex) { toast(ex.message); btn.disabled = false; }
    });

    $app.querySelectorAll("[data-answer]").forEach((b) => b.addEventListener("click", async () => {
      const qid = b.closest("[data-q]").dataset.q;
      b.disabled = true;
      try { await api(`/api/m/${doc.id}/answer`, { qid, answer: b.dataset.answer, ...mine }); toast("답을 전했어요. AI가 다시 맞춰 볼게요"); state.sig = ""; await refresh(); }
      catch (ex) { toast(ex.message); b.disabled = false; }
    }));

    $app.querySelectorAll("[data-vote]").forEach((b) => b.addEventListener("click", async () => {
      try {
        const r = await api(`/api/m/${doc.id}/vote`, { vote: b.dataset.vote, ...mine });
        if (r.status === "confirmed") toast("모두 좋대요! 약속이 확정됐어요 🎉");
        state.sig = ""; await refresh();
      } catch (ex) { toast(ex.message); }
    }));
    on("#confirm", "click", async (e) => {
      e.preventDefault();
      if (!confirm("이 안으로 약속을 확정할까요?")) return;
      try { await api(`/api/m/${doc.id}/confirm`, mine); state.sig = ""; await refresh(); toast("약속을 확정했어요 🎉"); }
      catch (ex) { toast(ex.message); }
    });
    on("#announce", "click", async () => {
      const p = doc.plan;
      const text = `${p.announcement}\n📍 ${p.restaurants[0] ? p.restaurants[0].name + " (" + p.station + "역)" : p.station + "역"}\n${location.origin}/m/${doc.id}`;
      if (navigator.share) { try { await navigator.share({ title: doc.title, text }); return; } catch (_) { /* 취소 */ } }
      try { await navigator.clipboard.writeText(text); toast("공지 문구를 복사했어요. 단톡방에 붙여 주세요"); } catch (_) { prompt("복사해서 보내 주세요", text); }
    });
    on("#settle-form", "submit", async (e) => {
      e.preventDefault();
      const f = e.currentTarget; const btn = f.querySelector('button[type="submit"]');
      btn.disabled = true; btn.innerHTML = '<span class="spinner"></span> 계산 중';
      try { await api(`/api/m/${doc.id}/settle`, { said: f.querySelector("textarea").value.trim(), ...mine }); state.sig = ""; await refresh(); }
      catch (ex) { toast(ex.message); btn.disabled = false; btn.textContent = "나눠 줘"; }
    });
  }

  // ---------- 길 찾기 ----------
  function route() {
    clearTimeout(state.timer); state.id = null;
    const m = location.pathname.match(/^\/m\/([a-z0-9]+)/i);
    if (m) viewMeeting(m[1]); else viewHome();
    window.scrollTo(0, 0);
  }
  route();
})();
