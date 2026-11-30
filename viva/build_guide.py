"""Build the standalone, offline viva preparation HTML from questions.json."""

from __future__ import annotations

import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
DATA = HERE / "questions.json"
OUTPUT = HERE / "MR_Viva_Prep.html"


HTML = r'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light">
<title>AID 851 · Machine Reasoning Viva Preparation</title>
<style>
  :root { --bg:#f7f6f3; --paper:#fff; --ink:#252525; --muted:#5c6064; --line:#d9ddd9;
    --blue:#195f8a; --blue-bg:#e8f3fa; --amber:#865210; --amber-bg:#fff2da;
    --purple:#643489; --purple-bg:#f1eafa; --red:#9b3433; --red-bg:#fdecec;
    --green:#326e4d; --green-bg:#eaf5ed; }
  * {box-sizing:border-box}
  body {margin:0;background:var(--bg);color:var(--ink);font:16px/1.65 Georgia,'Times New Roman',serif}
  .wrap {max-width:1000px;margin:auto;padding:26px 20px 70px}
  .badge,.small,.tab,.stats,.toolbar,.level,.label,.nav,.source-list,.meta,button,input {font-family:Arial,Helvetica,sans-serif}
  header {border-bottom:1px solid var(--line);padding-bottom:24px;margin-bottom:24px}
  .badge {display:inline-block;border-radius:20px;padding:4px 12px;background:var(--blue-bg);color:#194f72;font-size:11px;font-weight:700;letter-spacing:.08em;text-transform:uppercase}
  h1 {font-size:clamp(28px,4vw,40px);font-weight:normal;line-height:1.2;margin:14px 0 8px}
  .subtitle {color:var(--muted);font-size:15px;margin:0 0 18px}
  .stats {display:flex;gap:9px;flex-wrap:wrap;font-size:12px;color:var(--muted)}
  .stats span {border:1px solid var(--line);border-radius:20px;padding:4px 11px;background:var(--paper)}
  .stats strong {color:var(--ink)}
  .intro {display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin-bottom:20px}
  .intro article {background:var(--paper);border:1px solid var(--line);border-radius:10px;padding:16px;font-size:14px}
  .intro strong {display:block;font-family:Arial,Helvetica,sans-serif;font-size:12px;text-transform:uppercase;letter-spacing:.05em;color:var(--blue);margin-bottom:5px}
  .intro p {margin:0}
  .flow {background:#edf4f7;border:1px solid #d3e3eb;border-radius:10px;padding:12px 16px;margin-bottom:17px;font:13px/1.6 Arial,Helvetica,sans-serif;color:#244e67}
  .flow strong {color:#133b55}
  .toolbar {display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin:18px 0 12px}
  input[type=search] {flex:1;min-width:220px;padding:10px 13px;border:1px solid #bfc8cc;border-radius:8px;background:var(--paper);color:var(--ink);font-size:14px}
  button {border:1px solid #b8c5ca;border-radius:8px;background:var(--paper);padding:9px 12px;color:var(--ink);font-size:12px;cursor:pointer}
  button:hover,button:focus-visible,summary:focus-visible,a:focus-visible {outline:2px solid #7bb2d6;outline-offset:2px}
  button.active {border-color:var(--blue);background:var(--blue-bg);color:#124d72;font-weight:700}
  .progress {height:6px;background:#e4e7e6;border-radius:6px;overflow:hidden;margin-bottom:20px}
  .progress i {display:block;height:100%;background:var(--blue);width:0;transition:width .2s}
  .tabs {display:flex;flex-wrap:wrap;gap:7px;margin:20px 0 26px}
  .tabs button {border-radius:20px;padding:6px 11px;line-height:1.2}
  .section-head {border-bottom:1px solid var(--line);padding-bottom:12px;margin-bottom:18px}
  .section-head h2 {font-size:23px;font-weight:normal;margin:0 0 3px}
  .section-head p {margin:0;color:var(--muted);font-size:14px}
  .source-list {font-size:11px;display:flex;gap:7px;flex-wrap:wrap;margin-top:10px}
  .source-list a {color:#225f88;background:var(--blue-bg);border-radius:12px;padding:3px 9px;text-decoration:none}
  .source-list a:hover {text-decoration:underline}
  .q-card {background:var(--paper);border:1px solid var(--line);border-radius:10px;margin:0 0 13px;overflow:hidden}
  .q-card summary {list-style:none;cursor:pointer;padding:18px 20px;position:relative}
  .q-card summary::-webkit-details-marker {display:none}
  .meta {display:flex;gap:8px;align-items:center;margin-bottom:9px}
  .number {display:grid;place-items:center;width:27px;height:27px;border-radius:50%;background:#f1f1ee;color:var(--muted);font-size:11px;font-weight:700}
  .level {font-size:10px;letter-spacing:.05em;font-weight:700;text-transform:uppercase;border-radius:12px;padding:3px 9px}
  .level.basic {background:var(--green-bg);color:var(--green)}
  .level.intermediate {background:var(--amber-bg);color:var(--amber)}
  .level.advanced {background:var(--red-bg);color:var(--red)}
  .q-text {font-size:17px;line-height:1.45;padding-right:25px}
  .chev {position:absolute;right:19px;top:26px;font:15px Arial;color:var(--muted)}
  details[open] .chev {transform:rotate(180deg)}
  .answer {padding:0 20px 20px;border-top:1px dashed var(--line)}
  .block {margin-top:15px}
  .label {font-size:10px;text-transform:uppercase;letter-spacing:.08em;font-weight:700;color:var(--muted);margin-bottom:5px}
  .box {padding:10px 13px;border-radius:0 6px 6px 0;border-left:3px solid;white-space:pre-wrap;font-size:14px;line-height:1.65}
  .expected {background:var(--blue-bg);border-color:var(--blue);color:#173d56}
  .follow-q {background:var(--amber-bg);border-color:#d69534;color:#69450e;font-style:italic}
  .follow-a {background:var(--purple-bg);border-color:#9b6fd0;color:#4e2b69;margin-top:6px}
  .mistake {background:var(--red-bg);border-color:#d56969;color:#7d2e2d}
  .nav {display:flex;justify-content:space-between;align-items:center;gap:8px;margin-top:25px;color:var(--muted);font-size:12px}
  .empty {background:var(--paper);padding:18px;border-radius:8px;color:var(--muted)}
  footer {border-top:1px solid var(--line);margin-top:40px;padding-top:15px;color:var(--muted);font:12px/1.6 Arial,Helvetica,sans-serif}
  footer a {color:var(--blue)}
  @media(max-width:700px) {.intro{grid-template-columns:1fr}.wrap{padding:17px 12px 45px}.q-card summary{padding:15px}.answer{padding:0 15px 15px}.tabs{gap:5px}.tabs button{font-size:11px}}
  @media print {body{background:white}.wrap{max-width:none;padding:0}.toolbar,.tabs,.progress,.nav,.chev{display:none!important}.intro{display:block}.intro article{break-inside:avoid;margin-bottom:6px}.q-card{break-inside:avoid}.answer{display:block!important}a{color:inherit}}
</style>
</head>
<body>
<main class="wrap">
  <header>
    <span class="badge">IIIT Bangalore · AID 851 Machine Reasoning</span>
    <h1>LLM-to-Logic Translation and Formal Verification<br>Viva Preparation</h1>
    <p class="subtitle">Ground zero to deep technical questions · simple answers, examiner follow-ups, common mistakes · based on this project's code and saved evidence</p>
    <div class="stats"><span><strong id="total-count">120</strong> questions</span><span><strong id="section-count">15</strong> sections</span><span>Basic → Intermediate → Advanced</span><span>Studied <strong id="seen-count">0</strong> / <strong id="seen-total">120</strong></span></div>
  </header>
  <section class="intro" aria-label="How to use this guide">
    <article><strong>1 · Learn</strong><p>Read a section, answer each question aloud, then open the card. Start with the short answer before memorizing details.</p></article>
    <article><strong>2 · Defend</strong><p>Practice the examiner follow-up and explain the common mistake. Point to the linked code or evidence when asked “where?”</p></article>
    <article><strong>3 · Stay honest</strong><p>Formal proofs apply to the translated formulas. The archived 50-case run tied direct LLM at 47/50 and was slower. Translation fidelity needs its own evaluation.</p></article>
  </section>
  <div class="flow"><strong>Project in one line:</strong> English premises + question → Groq proposes PL/FOL formulas → validate and review → DPLL SAT or FOL resolution → verdict with proof trace or counterexample. <strong>Key boundary:</strong> a proof about formulas does not certify the English translation.</div>
  <div class="toolbar">
    <input id="search" type="search" placeholder="Search all questions, e.g. Skolem, data, latency…" aria-label="Search all viva questions">
    <button id="reveal" type="button">Reveal current section</button>
    <button id="print" type="button">Print / Save PDF</button>
    <button id="reset" type="button" title="Clear your local study progress">Reset progress</button>
  </div>
  <div class="progress" aria-label="Study progress"><i id="progress-fill"></i></div>
  <nav class="tabs" id="tabs" aria-label="Viva sections"></nav>
  <div id="content"></div>
  <div class="nav"><button id="prev" type="button">← Previous</button><span id="nav-text"></span><button id="next" type="button">Next →</button></div>
  <footer>This is a study aid, not new experimental evidence. Source links point to the project files. Progress is stored only in this browser. <a href="../MR_Report.pdf">Final report</a> · <a href="../SUBMISSION.md">Run instructions</a> · <a href="../benchmark_results/benchmark_summary.json">Archived 50-case summary</a>.</footer>
</main>
<script>
const DATA = __DATA__;
const all = DATA.flatMap((section, si) => section.questions.map((q, qi) => ({section, si, q, qi, id: `${si}-${qi}`})));
all.forEach((item,index)=>{item.number=index+1;});
const key = 'aid851-viva-seen-v1';
let seen;
try { seen = new Set(JSON.parse(localStorage.getItem(key) || '[]')); } catch { seen = new Set(); }
seen = new Set([...seen].filter(id => all.some(item => item.id === id)));
let active = 0;
let printMode = false;
let suppressSeen = false;
const search = document.getElementById('search');
const content = document.getElementById('content');
const tabs = document.getElementById('tabs');
const textNode = (tag, value, className) => { const el = document.createElement(tag); el.textContent = value; if(className) el.className = className; return el; };
function saveProgress() { try { localStorage.setItem(key, JSON.stringify([...seen])); } catch {} updateProgress(); }
function updateProgress() {
  document.getElementById('seen-count').textContent = seen.size;
  document.getElementById('progress-fill').style.width = `${100 * seen.size / all.length}%`;
}
function addBlock(parent, label, value, klass) {
  const b = textNode('div', '', 'block');
  b.append(textNode('div', label, 'label'), textNode('div', value, `box ${klass}`));
  parent.append(b);
}
function card(item) {
  const [level,q,a,followup,followupA,mistake] = item.q;
  const details = document.createElement('details'); details.className='q-card';
  const sum = document.createElement('summary');
  const meta = textNode('div','', 'meta');
  meta.append(textNode('span',String(item.number),'number'), textNode('span',level,`level ${level}`));
  sum.append(meta,textNode('div',q,'q-text'),textNode('span','▼','chev'));
  const ans = textNode('div','','answer');
  addBlock(ans,'Expected answer',a,'expected');
  addBlock(ans,'Examiner follow-up',followup,'follow-q');
  addBlock(ans,'Follow-up answer',followupA,'follow-a');
  addBlock(ans,'Common mistake',mistake,'mistake');
  details.append(sum,ans);
  details.addEventListener('toggle', () => { if(details.isConnected && details.open && !printMode && !suppressSeen && !seen.has(item.id)) { seen.add(item.id); saveProgress(); } });
  return details;
}
function sectionHeader(section, count) {
  const head = textNode('div','','section-head');
  head.append(textNode('h2',section.label),textNode('p',`${section.intro} · ${count} questions`));
  const sourceList = textNode('div','','source-list');
  sourceList.append(textNode('span','Inspect sources:'));
  section.sources.forEach(path => { const link = textNode('a',path.replace('../','')); link.href=path; sourceList.append(link); });
  head.append(sourceList); return head;
}
function renderTabs() {
  tabs.replaceChildren();
  DATA.forEach((section,i) => {
    const btn = textNode('button', section.label, i===active ? 'active' : '');
    btn.type='button'; btn.setAttribute('aria-current',i===active?'page':'false');
    btn.addEventListener('click',()=>{ active=i; search.value=''; render(); window.scrollTo({top:0,behavior:'smooth'}); });
    tabs.append(btn);
  });
}
function render() {
  const term=search.value.trim().toLocaleLowerCase();
  content.replaceChildren();
  if(printMode) {
    DATA.forEach((section,si) => {
      content.append(sectionHeader(section,section.questions.length));
      all.filter(item=>item.si===si).forEach(item=>content.append(card(item)));
    });
  } else if(term) {
    const matches=all.filter(item => item.q.join(' ').toLocaleLowerCase().includes(term) || item.section.label.toLocaleLowerCase().includes(term));
    content.append(textNode('div',`${matches.length} matching question${matches.length===1?'':'s'} across all sections`,'section-head'));
    matches.forEach(item => content.append(card(item)));
    if(!matches.length) content.append(textNode('p','No questions match this search. Try a shorter term.','empty'));
  } else {
    content.append(sectionHeader(DATA[active], DATA[active].questions.length));
    all.filter(item=>item.si===active).forEach(item=>content.append(card(item)));
  }
  renderTabs();
  document.getElementById('nav-text').textContent = term ? 'Search results' : `Section ${active+1} of ${DATA.length}`;
  document.getElementById('prev').disabled=!!term || active===0;
  document.getElementById('next').disabled=!!term || active===DATA.length-1;
}
document.getElementById('total-count').textContent=all.length;
document.getElementById('seen-total').textContent=all.length;
document.getElementById('section-count').textContent=DATA.length;
search.addEventListener('input',render);
document.getElementById('reveal').addEventListener('click',()=>document.querySelectorAll('#content details').forEach(el=>el.open=true));
document.getElementById('reset').addEventListener('click',()=>{ if(confirm('Clear study progress on this device?')) {seen.clear();saveProgress();} });
document.getElementById('prev').addEventListener('click',()=>{if(active>0){active--;render();window.scrollTo(0,0);}});
document.getElementById('next').addEventListener('click',()=>{if(active<DATA.length-1){active++;render();window.scrollTo(0,0);}});
window.addEventListener('beforeprint',()=>{
  suppressSeen=true;
  if(!printMode){printMode=true;render();}
  document.querySelectorAll('#content details').forEach(el=>el.open=true);
});
window.addEventListener('afterprint',()=>{ printMode=false; render(); setTimeout(()=>{suppressSeen=false;},0); });
document.getElementById('print').addEventListener('click',()=>{
  suppressSeen=true; printMode=true; render();
  document.querySelectorAll('#content details').forEach(el=>el.open=true);
  setTimeout(()=>window.print(),50);
});
updateProgress(); render();
</script>
</body>
</html>
'''


def main() -> None:
    sections = json.loads(DATA.read_text(encoding="utf-8"))
    if not sections or any(len(question) != 6 for section in sections for question in section["questions"]):
        raise ValueError("Every question must have six fields.")
    data_json = json.dumps(sections, ensure_ascii=False, separators=(",", ":"))
    data_json = data_json.replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    OUTPUT.write_text(HTML.replace("__DATA__", data_json), encoding="utf-8")
    print(f"Wrote {OUTPUT} with {sum(len(s['questions']) for s in sections)} questions")


if __name__ == "__main__":
    main()
