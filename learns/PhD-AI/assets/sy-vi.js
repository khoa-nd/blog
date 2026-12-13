/* certification study path — shared behaviour: TOC scroll-spy, recall checks, quiz engine, progress storage. */
(function () {
  'use strict';
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  var store = {
    get: function (k) { try { return JSON.parse(localStorage.getItem(k)); } catch (e) { return null; } },
    set: function (k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} }
  };
  var DAY = document.body.getAttribute('data-day') || '0';
  var LETTERS = 'ABCDEFGH';
  function el(tag, cls, html) { var e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; }
  function arr(a) { return Array.isArray(a) ? a : [a]; }
  function same(a, b) { a = a.slice().sort(); b = b.slice().sort(); return a.length === b.length && a.every(function (x, i) { return x === b[i]; }); }

  /* ---------- table of contents + scroll-spy ---------- */
  function buildToc() {
    var box = $('.toc'); if (!box) return;
    var hs = $$('.article h2[id]');
    var q = $('#quiz'); var html = '<b>Trên trang này</b>';
    hs.forEach(function (h) { html += '<a href="#' + h.id + '">' + (h.getAttribute('data-toc') || h.textContent.replace(/^\s*\d+\s*/, '')) + '</a>'; });
    if (q) html += '<a href="#quiz">Quiz luyện tập</a>';
    box.innerHTML = html;
    var links = $$('a', box);
    var targets = links.map(function (a) { return $(a.getAttribute('href')); });
    function spy() {
      var y = window.scrollY + 130, cur = 0;
      targets.forEach(function (t, i) { if (t && t.offsetTop <= y) cur = i; });
      links.forEach(function (a, i) { a.classList.toggle('on', i === cur); });
    }
    window.addEventListener('scroll', spy, { passive: true }); spy();
  }

  /* ---------- generic reveal buttons: <button data-reveal="#id"> ---------- */
  function wireReveal() {
    $$('[data-reveal]').forEach(function (b) {
      b.addEventListener('click', function () {
        var t = $(b.getAttribute('data-reveal')); if (!t) return;
        var hid = t.hasAttribute('hidden'); if (hid) t.removeAttribute('hidden'); else t.setAttribute('hidden', '');
        b.classList.toggle('on', hid);
      });
    });
  }

  /* ---------- recall checks: <div class="mini" data-mini='[{"q":..,"opts":[..],"a":1,"why":".."}]'> ---------- */
  function buildMinis() {
    $$('.mini[data-mini]').forEach(function (box) {
      var items; try { items = JSON.parse(box.getAttribute('data-mini')); } catch (e) { return; }
      box.insertBefore(el('div', 'mt', box.getAttribute('data-title') || 'Kiểm tra ghi nhớ — hãy trả lời trước khi cuộn tiếp'), box.firstChild);
      items.forEach(function (it) {
        var wrap = el('div', 'mq'); wrap.appendChild(el('p', '', it.q));
        var correct = arr(it.a), why = el('div', 'why', it.why || '');
        var btns = it.opts.map(function (o, i) {
          var b = el('button', 'opt', '<span class="k">' + LETTERS[i] + '</span><span>' + o + '</span>'); b.type = 'button';
          b.addEventListener('click', function () {
            btns.forEach(function (x, j) { x.disabled = true; if (correct.indexOf(j) > -1) x.classList.add('right'); });
            if (correct.indexOf(i) === -1) b.classList.add('wrong');
            why.classList.add('show');
          });
          wrap.appendChild(b); return b;
        });
        wrap.appendChild(why); box.appendChild(wrap);
      });
    });
  }

  /* ---------- quiz engine ---------- */
  function buildQuiz() {
    var host = $('#quiz'), data = $('#quiz-data'); if (!host || !data) return;
    var Q = JSON.parse(data.textContent), qs = Q.questions, KEY = 'phd-d' + DAY;
    var S = store.get(KEY) || { mode: 'practice', ans: {}, checked: {}, finished: false };
    function save() { store.set(KEY, S); }
    function isRight(q) { return same(S.ans[q.id] || [], q.ans); }
    function answeredCount() { return qs.filter(function (q) { return (S.ans[q.id] || []).length; }).length; }
    function revealed(q) { return S.mode === 'practice' ? !!S.checked[q.id] : S.finished; }

    host.innerHTML = '';
    var head = el('div', 'quiz-head',
      '<h2>Quiz luyện tập — ' + (Q.title || 'Module ' + DAY) + '</h2>' +
      '<p class="sub" style="margin:0">' + qs.length + ' câu hỏi · khoảng ' + Math.round(qs.length * 1.1) + ' phút. ' + (Q.note || '') + '</p>');
    var modes = el('div', 'row'); modes.style.marginTop = '12px';
    var bP = el('button', 'btn', 'Chế độ luyện tập · phản hồi sau mỗi câu'), bE = el('button', 'btn', 'Chế độ thi · xem kết quả ở cuối');
    var bR = el('button', 'btn', 'Đặt lại'); [bP, bE, bR].forEach(function (b) { b.type = 'button'; modes.appendChild(b); });
    head.appendChild(modes); host.appendChild(head);
    var bar = el('div', 'quizbar', '<div class="prog"><i></i></div><div class="qmeta"><span class="qa"></span><span class="qs"></span></div>');
    host.appendChild(bar);
    var list = el('div', 'qlist'); host.appendChild(list);
    var foot = el('div', 'row'); foot.style.margin = '18px 0'; host.appendChild(foot);
    var res = el('div', 'results'); host.appendChild(res);

    function setMode(m) { if (S.mode === m) return; S.mode = m; S.ans = {}; S.checked = {}; S.finished = false; save(); render(); }
    bP.onclick = function () { setMode('practice'); }; bE.onclick = function () { setMode('exam'); };
    bR.onclick = function () { S = { mode: S.mode, ans: {}, checked: {}, finished: false }; save(); store.set('phd-score-' + DAY, null); render(); window.scrollTo({ top: host.offsetTop - 70 }); };

    function render() {
      bP.classList.toggle('on', S.mode === 'practice'); bE.classList.toggle('on', S.mode === 'exam');
      list.innerHTML = '';
      qs.forEach(function (q, qi) {
        var multi = q.ans.length > 1, rev = revealed(q);
        var card = el('div', 'qcard' + (rev ? ' done ' + (isRight(q) ? 'ok' : 'no') : '')); card.id = 'q-' + q.id;
        card.appendChild(el('div', 'qn', 'Q' + (qi + 1) + (q.tag ? ' <span class="pill">' + q.tag + '</span>' : '') + (multi ? ' <span class="multi">Chọn ' + q.ans.length + '</span>' : '')));
        card.appendChild(el('p', 'qt', q.q));
        var sel = S.ans[q.id] || [];
        q.opts.forEach(function (o, i) {
          var b = el('button', 'opt', '<span class="k">' + LETTERS[i] + '</span><span>' + o + '</span>'); b.type = 'button';
          if (rev) { b.disabled = true; if (q.ans.indexOf(i) > -1) b.classList.add('right'); else if (sel.indexOf(i) > -1) b.classList.add('wrong'); }
          else if (sel.indexOf(i) > -1) b.classList.add('sel');
          b.onclick = function () {
            if (rev || S.finished) return;
            var cur = S.ans[q.id] || [];
            if (multi) { cur = cur.indexOf(i) > -1 ? cur.filter(function (x) { return x !== i; }) : cur.concat(i); }
            else cur = [i];
            S.ans[q.id] = cur;
            if (S.mode === 'practice' && !multi) S.checked[q.id] = true;
            save(); render();
          };
          card.appendChild(b);
        });
        if (S.mode === 'practice' && multi && !rev) {
          var chk = el('button', 'btn pri', 'Kiểm tra đáp án'); chk.type = 'button'; chk.disabled = sel.length !== q.ans.length;
          chk.onclick = function () { S.checked[q.id] = true; save(); render(); }; card.appendChild(chk);
        }
        var why = el('div', 'why' + (rev ? ' show' : ''),
          '<b>' + (isRight(q) ? 'Đúng.' : 'Đáp án đúng: ' + q.ans.map(function (i) { return LETTERS[i]; }).join(', ') + '.') + '</b> ' + q.why +
          (q.src ? '<span class="src">' + q.src + '</span>' : ''));
        card.appendChild(why); list.appendChild(card);
      });
      updateBar(); renderFoot();
    }

    function updateBar() {
      var a = answeredCount(), right = qs.filter(function (q) { return revealed(q) && isRight(q); }).length, shown = qs.filter(revealed).length;
      $('.prog > i', bar).style.width = (a / qs.length * 100) + '%';
      $('.qa', bar).textContent = a + ' / ' + qs.length + ' answered';
      $('.qs', bar).textContent = shown ? 'Điểm hiện tại: ' + right + ' / ' + shown : (S.mode === 'exam' ? 'Chế độ thi: đáp án được ẩn cho đến khi bạn nộp bài' : '');
    }

    function renderFoot() {
      foot.innerHTML = ''; res.innerHTML = '';
      var done = S.mode === 'practice' ? qs.every(function (q) { return S.checked[q.id]; }) : S.finished;
      if (S.mode === 'exam' && !S.finished) {
        var f = el('button', 'btn pri', 'Nộp bài và xem kết quả'); f.type = 'button';
        f.disabled = answeredCount() === 0;
        f.onclick = function () {
          var un = qs.length - answeredCount();
          if (un && !confirm(un + ' câu chưa trả lời. Vẫn nộp bài?')) return;
          S.finished = true; save(); render(); res.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }; foot.appendChild(f);
      }
      if (!done) return;
      var right = qs.filter(isRight).length, pct = Math.round(right / qs.length * 100);
      store.set('phd-score-' + DAY, { right: right, total: qs.length, pct: pct, ts: Date.now() });
      var chip = $('#scorechip'); if (chip) { chip.textContent = 'Quiz ' + pct + '%'; chip.classList.add('ok'); }
      var tags = {}; qs.forEach(function (q) { var t = q.tag || 'other'; tags[t] = tags[t] || [0, 0]; tags[t][1]++; if (isRight(q)) tags[t][0]++; });
      var bars = Object.keys(tags).sort(function (a, b) { var x = a.split('.').map(Number), y = b.split('.').map(Number); return (x[0] - y[0]) || (x[1] - y[1]) || (a < b ? -1 : a > b ? 1 : 0); }).map(function (t) {
        var v = tags[t], p = Math.round(v[0] / v[1] * 100);
        return '<div class="br"><span>' + t + '</span><span class="track"><i style="width:' + p + '%"></i></span><span>' + v[0] + '/' + v[1] + '</span></div>';
      }).join('');
      var missed = qs.filter(function (q) { return !isRight(q); });
      var verdict = pct >= 90 ? 'Sẵn sàng thi ở lĩnh vực này.' : pct >= 80 ? 'Vững. Xem lại các câu sai bên dưới rồi đi tiếp.' : pct >= 70 ? 'Đang đi đúng hướng, nhưng hãy nhắm cao hơn nhiều trước khi đăng ký thi thật. Đọc lại các mục tiêu còn yếu.' : 'Chưa đạt. Đọc lại các phần hướng dẫn cho những mục tiêu còn yếu, rồi làm lại các câu sai.';
      var box = el('div', 'score', '<div class="big">' + pct + '% <span style="font-size:1rem;font-weight:500;color:var(--muted)">(' + right + ' / ' + qs.length + ')</span></div><p>' + verdict + '</p><div class="bars">' + bars + '</div>');
      if (missed.length) {
        var ml = el('p', '', '<b>Câu sai (' + missed.length + '):</b> ');
        missed.forEach(function (q) { var i = qs.indexOf(q) + 1; var a = el('a', 'pill', 'Q' + i); a.href = '#q-' + q.id; ml.appendChild(a); ml.appendChild(document.createTextNode(' ')); });
        box.appendChild(ml);
        var rb = el('button', 'btn pri', 'Làm lại các câu sai'); rb.type = 'button';
        rb.onclick = function () { missed.forEach(function (q) { delete S.ans[q.id]; delete S.checked[q.id]; }); S.finished = false; save(); render(); };
        box.appendChild(rb);
      }
      res.appendChild(box);
    }
    render();
  }


  /* ---------- labs: rubric checklists + saved notes (<div class="lab" data-lab="L2">) ---------- */
  function wireLabs() {
    $$('.lab[data-lab]').forEach(function (lab) {
      var id = lab.getAttribute('data-lab'), key = 'phd-lab-' + id;
      var boxes = $$('input[type=checkbox]', lab), notes = $$('textarea[data-note]', lab);
      var st = store.get(key) || { c: [], n: {} };
      boxes.forEach(function (b, i) { b.checked = !!(st.c && st.c[i]); });
      notes.forEach(function (t) { var k = t.getAttribute('data-note'); if (st.n && st.n[k]) t.value = st.n[k]; });
      var out = $('.lab-status', lab);
      function update(save) {
        var tot = boxes.length, got = boxes.filter(function (b) { return b.checked; }).length;
        var core = boxes.filter(function (b) { return b.hasAttribute('data-core'); });
        var coreOk = core.every(function (b) { return b.checked; });
        var pass = tot > 0 && coreOk && got / tot >= 0.85;
        if (out) {
          out.textContent = pass ? 'Lab đạt (' + got + '/' + tot + ')' : got + '/' + tot + ' đã tích · ' + (coreOk ? 'đã đủ mục cốt lõi, cần đạt 85% tổng thể' : 'còn mục cốt lõi (★) chưa tích');
          out.classList.toggle('ok', pass);
        }
        if (save) {
          var n = {}; notes.forEach(function (t) { n[t.getAttribute('data-note')] = t.value; });
          store.set(key, { c: boxes.map(function (b) { return b.checked; }), n: n });
          store.set('phd-labsum-' + id, { got: got, tot: tot, pass: pass });
        }
      }
      boxes.forEach(function (b) { b.addEventListener('change', function () { update(true); }); });
      notes.forEach(function (t) { t.addEventListener('input', function () { update(true); }); });
      update(false);
    });
    $$('[data-lab-sum]').forEach(function (n) {
      var s = store.get('phd-labsum-' + n.getAttribute('data-lab-sum'));
      if (s) { n.textContent = s.pass ? 'Đã đạt' : s.got + '/' + s.tot; n.classList.toggle('ok', !!s.pass); }
    });
  }

  buildToc(); wireReveal(); buildMinis(); buildQuiz(); wireLabs();
  var sc = store.get('phd-score-' + DAY), chip = $('#scorechip');
  if (sc && chip) { chip.textContent = 'Quiz ' + sc.pct + '%'; chip.classList.add('ok'); }
  /* index page: show saved scores */
  $$('[data-score-day]').forEach(function (n) {
    var s = store.get('phd-score-' + n.getAttribute('data-score-day'));
    if (s) { n.textContent = 'Quiz ' + s.pct + '% (' + s.right + '/' + s.total + ')'; n.classList.add('ok'); }
  });
})();
