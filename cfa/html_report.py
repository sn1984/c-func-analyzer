"""自己完結型の HTML レポート（外部 CDN 不使用・オフラインで閲覧可）。"""
import json

from .export import strip_for_json

TEMPLATE = r"""<!DOCTYPE html>
<html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>C機能解析レポート - __TITLE__</title>
<style>
:root{--bg:#f6f7f9;--fg:#1d2330;--mut:#667085;--card:#fff;--line:#e3e6eb;--acc:#2f6fdb;--red:#c0392b;--org:#d9822b;--grn:#2e8b57;--hl:#fff6d6}
*{box-sizing:border-box}body{margin:0;font-family:"Segoe UI","Meiryo","Hiragino Sans",sans-serif;background:var(--bg);color:var(--fg);font-size:13px}
header{background:#1d2330;color:#fff;padding:10px 18px;display:flex;gap:16px;align-items:center;position:sticky;top:0;z-index:5}
header h1{font-size:16px;margin:0;font-weight:600}header .sub{color:#aab;font-size:12px}
nav{display:flex;gap:2px;flex-wrap:wrap;background:#fff;border-bottom:1px solid var(--line);padding:0 12px;position:sticky;top:41px;z-index:4}
nav button{border:0;background:none;padding:9px 12px;cursor:pointer;font-size:13px;color:var(--mut);border-bottom:2px solid transparent}
nav button.on{color:var(--acc);border-color:var(--acc);font-weight:600}
main{padding:16px 18px;max-width:1500px}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px;margin-bottom:16px}
.card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:10px 12px}
.card .v{font-size:22px;font-weight:600}.card .k{color:var(--mut);font-size:12px}
.card.warn .v{color:var(--red)}
h2{font-size:15px;margin:18px 0 8px}h3{font-size:14px;margin:14px 0 6px}
table{border-collapse:collapse;width:100%;background:#fff;border:1px solid var(--line)}
th,td{border-bottom:1px solid var(--line);padding:5px 7px;text-align:left;vertical-align:top}
th{background:#f0f2f5;position:sticky;top:78px;cursor:pointer;white-space:nowrap;font-weight:600;z-index:1}
tr:hover td{background:#f8fafc}
.tools{display:flex;gap:8px;align-items:center;margin:6px 0}
input[type=search],select{padding:5px 8px;border:1px solid var(--line);border-radius:6px;font-size:13px}
input[type=search]{width:280px}
a,.lnk{color:var(--acc);cursor:pointer;text-decoration:none}a:hover,.lnk:hover{text-decoration:underline}
.tag{display:inline-block;padding:0 6px;border-radius:9px;font-size:11px;margin:1px 2px 1px 0;background:#eef2f8;color:#334}
.tag.red{background:#fde2e2;color:#8b1e12}.tag.org{background:#fdebd3;color:#7a4a0c}.tag.grn{background:#dff3e6;color:#1d5c37}.tag.blu{background:#e1ebfd;color:#1f4aa3}
.sev-高{color:var(--red);font-weight:700}.sev-中{color:var(--org);font-weight:700}.sev-低{color:var(--mut)}
.mut{color:var(--mut)}.small{font-size:12px}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:14px}
.box{background:#fff;border:1px solid var(--line);border-radius:8px;padding:10px 12px;margin-bottom:12px}
.kv{display:grid;grid-template-columns:170px 1fr;gap:3px 10px}.kv>div:nth-child(odd){color:var(--mut)}
pre.src{background:#0f1420;color:#d8dee9;padding:8px 0;border-radius:6px;overflow:auto;font-size:12px;line-height:1.45;max-height:560px}
pre.src .ln{display:block;padding:0 10px;white-space:pre}pre.src .ln i{color:#5c667a;font-style:normal;display:inline-block;width:44px;user-select:none}
pre.src .cs{background:#3b2330}pre.src .gd{background:#1f3326}pre.src .wn{background:#5a1f1f}
#detail{position:fixed;top:0;right:0;width:min(900px,96vw);height:100vh;background:#fff;box-shadow:-4px 0 18px rgba(0,0,0,.15);overflow:auto;padding:14px 18px;display:none;z-index:10}
#detail .close{float:right;border:1px solid var(--line);background:#fff;border-radius:6px;padding:3px 10px;cursor:pointer}
svg text{font-size:11px;font-family:"Segoe UI","Meiryo",sans-serif}
.legend span{margin-right:12px}
.note{background:#fffbe8;border:1px solid #f1e2a8;border-radius:6px;padding:8px 10px;margin:8px 0;font-size:12px}
</style></head><body>
<header><h1>C機能解析レポート</h1><span class="sub" id="hdr"></span></header>
<nav id="nav"></nav>
<main id="main"></main>
<div id="detail"></div>
<script id="data" type="application/json">__DATA__</script>
<script>
const D=JSON.parse(document.getElementById('data').textContent);
const F=D.functions, FT={}; D.features.forEach(f=>FT[f.id]=f);
const $=s=>document.querySelector(s);
const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const fl=k=>F[k]?`<span class="lnk" onclick="showFunc('${esc(k).replace(/'/g,"\\'")}')">${esc(F[k].name)}</span>`:esc(k);
const ftl=id=>FT[id]?`<span class="lnk" onclick="go('features','${id}')">${id} ${esc(FT[id].name)}</span>`:esc(id||'');
const fls=(a,n)=>{a=a||[];n=n||30;let s=a.slice(0,n).map(fl).join(', ');if(a.length>n)s+=` <span class="mut">ほか${a.length-n}件</span>`;return s||'<span class="mut">-</span>'};
const tags=(a,c)=>(a||[]).map(x=>`<span class="tag ${c||''}">${esc(x)}</span>`).join('')||'<span class="mut">-</span>';
const S=D.summary;
$('#hdr').textContent=`${S.project}  |  ${S.files} files / ${S.lines.toLocaleString()} lines / ${S.functions} functions`;
const TABS=[['overview','概要'],['features','機能'],['functions','関数'],['locks','排他制御'],['queues','キュー'],['guards','ガード'],['config','#if切替'],['diag','診断ID'],['data','データ'],['files','ファイル']];
$('#nav').innerHTML=TABS.map(t=>`<button data-t="${t[0]}" onclick="go('${t[0]}')">${t[1]}</button>`).join('');
function go(t,arg){document.querySelectorAll('nav button').forEach(b=>b.classList.toggle('on',b.dataset.t===t));$('#main').innerHTML='';VIEWS[t](arg);window.scrollTo(0,0);location.hash=t+(arg?':'+arg:'')}

// ---- 汎用テーブル
function table(el,cols,rows,opt){opt=opt||{};
  const id='t'+Math.random().toString(36).slice(2);
  el.insertAdjacentHTML('beforeend',`<div class="tools"><input type="search" placeholder="絞り込み（部分一致）" id="${id}q"> <span class="mut small" id="${id}n"></span>${opt.extra||''}</div><table id="${id}"><thead><tr>${cols.map((c,i)=>`<th data-i="${i}">${c[0]}</th>`).join('')}</tr></thead><tbody></tbody></table>`);
  let sortI=-1,asc=true,q='';
  const render=()=>{let rs=rows;if(q){const ql=q.toLowerCase();rs=rs.filter(r=>JSON.stringify(r).toLowerCase().includes(ql))}
    if(sortI>=0){const key=cols[sortI][2]||cols[sortI][1];rs=rs.slice().sort((a,b)=>{let x=key(a),y=key(b);if(typeof x==='string'||typeof y==='string'){x=String(x);y=String(y);return asc?x.localeCompare(y):y.localeCompare(x)}return asc?x-y:y-x})}
    const lim=opt.limit||1500;document.querySelector(`#${id} tbody`).innerHTML=rs.slice(0,lim).map(r=>`<tr>${cols.map(c=>`<td>${c[3]?c[3](r):esc(c[1](r))}</td>`).join('')}</tr>`).join('');
    document.getElementById(id+'n').textContent=`${rs.length}件`+(rs.length>lim?`（先頭${lim}件を表示）`:'')};
  document.getElementById(id+'q').oninput=e=>{q=e.target.value;render()};
  document.querySelectorAll(`#${id} th`).forEach(th=>th.onclick=()=>{const i=+th.dataset.i;asc=sortI===i?!asc:true;sortI=i;render()});
  if(opt.q){document.getElementById(id+'q').value=opt.q;q=opt.q}
  render();}
const M=()=>$('#main');
function h(s){M().insertAdjacentHTML('beforeend',s)}

const VIEWS={};
VIEWS.overview=()=>{
  const C=D.concurrency;const hi=C.race_candidates.filter(r=>r.severity==='高').length;
  h(`<div class="cards">${[['ファイル',S.files],['総行数',S.lines.toLocaleString()],['関数',S.functions],['機能(自動)',S.features],['グローバル変数',S.globals],['構造体',S.structs],['マクロ',S.macros],['排他区間',S.critical_sections],['ガード処理',S.guards],['ISR',S.isr_functions.length]].map(x=>`<div class="card"><div class="v">${x[1]}</div><div class="k">${x[0]}</div></div>`).join('')}
  ${[['排他の警告',C.warnings.length],['排他漏れ候補(高)',hi],['NULLチェック無し候補',D.guards.missing_null_check_candidates.length],['構文解析不可の行',S.parse_error_lines]].map(x=>`<div class="card ${x[1]?'warn':''}"><div class="v">${x[1]}</div><div class="k">${x[0]}</div></div>`).join('')}</div>`);
  if(S.parse_error_lines) h(`<div class="note">構文解析できなかった行が ${S.parse_error_lines} 行あります（独自マクロ等）。該当箇所の関数・呼び出しが抜ける可能性があります。「ファイル」タブで確認し、必要なら設定ファイルの macro_substitutions に置換ルールを追加してください。</div>`);
  h('<h2>機能一覧（関数の呼び出し関係・共有変数・名前から自動でグルーピング）</h2>');
  table(M(),[['ID',r=>r.id],['仮称',r=>r.name,null,r=>ftl(r.id)],['関数数',r=>r.size],['行数',r=>r.loc],['入口関数',r=>r.entry_points.length,null,r=>fls(r.entry_points,5)],['ロック',r=>Object.keys(r.locks).join(' '),null,r=>tags(Object.keys(r.locks),'red')],['キュー',r=>r.queue_ops.length,null,r=>tags(r.queue_ops,'blu')],['ガード',r=>r.guards],['警告',r=>r.lock_warnings,null,r=>r.lock_warnings?`<b class="sev-高">${r.lock_warnings}</b>`:'0'],['ISR',r=>r.isr.length,null,r=>fls(r.isr)],['#if',r=>r.conditions.join(' '),null,r=>tags(r.conditions.slice(0,3),'org')]],D.features);
  h('<h2>機能間の依存（呼び出し回数）</h2><div id="fgraph" class="box"></div>');featureGraph($('#fgraph'));
};

function featureGraph(el){
  const fs=D.features.filter(f=>f.size>1||Object.keys(f.depends_on_features).length||Object.keys(f.used_by_features).length).sort((a,b)=>b.size-a.size).slice(0,30);
  if(!fs.length){el.innerHTML='<span class="mut">依存なし</span>';return}
  const n=fs.length,W=Math.max(700,el.clientWidth-30),R=Math.min(260,60+n*12),cx=W/2,cy=R+40,H=2*R+90;
  const pos={};fs.forEach((f,i)=>{const a=2*Math.PI*i/n-Math.PI/2;pos[f.id]=[cx+R*1.4*Math.cos(a),cy+R*Math.sin(a)]});
  let s=`<svg width="${W}" height="${H}"><defs><marker id="ar" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0L10,5L0,10z" fill="#8895aa"/></marker></defs>`;
  fs.forEach(f=>{for(const [t,c] of Object.entries(f.depends_on_features)){if(!pos[t])continue;const [x1,y1]=pos[f.id],[x2,y2]=pos[t];s+=`<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="#aab4c4" stroke-width="${Math.min(4,0.8+Math.log2(c+1))}" marker-end="url(#ar)"><title>${f.id}→${t}: ${c}回</title></line>`}});
  fs.forEach(f=>{const [x,y]=pos[f.id];const w=Math.min(220,30+f.name.length*6.5);s+=`<g style="cursor:pointer" onclick="go('features','${f.id}')"><rect x="${x-w/2}" y="${y-13}" width="${w}" height="26" rx="6" fill="${Object.keys(f.locks).length?'#fde2e2':'#e1ebfd'}" stroke="#7d8ba3"/><text x="${x}" y="${y+4}" text-anchor="middle">${esc(f.id+' '+f.name).slice(0,34)}</text></g>`});
  el.innerHTML=s+'</svg><div class="legend small mut"><span>■赤: ロックを使う機能</span><span>■青: その他</span><span>矢印: 呼び出し方向</span></div>';
}

VIEWS.features=(id)=>{
  if(!id){h('<h2>機能一覧</h2>');table(M(),[['ID',r=>r.id],['仮称',r=>r.name,null,r=>ftl(r.id)],['関数数',r=>r.size],['行数',r=>r.loc],['複雑度',r=>r.complexity],['ファイル',r=>r.files.join(' '),null,r=>tags(r.files.slice(0,3))],['入口関数',r=>r.entry_points.join(' '),null,r=>fls(r.entry_points,6)],['診断ID',r=>r.diag_ids.join(' '),null,r=>tags(r.diag_ids.slice(0,6),'grn')]],D.features);return}
  const f=FT[id];
  h(`<p><span class="lnk" onclick="go('features')">← 機能一覧</span></p><h2>${f.id}: ${esc(f.name)}</h2>
  <div class="grid2"><div class="box"><div class="kv">
  <div>関数数 / 行数</div><div>${f.size} / ${f.loc}（複雑度合計 ${f.complexity}）</div>
  <div>ファイル</div><div>${tags(f.files)}</div>
  <div>入口関数</div><div>${fls(f.entry_points)}</div>
  <div>起点(呼び出し元なし)</div><div>${fls(f.roots)}</div>
  <div>ISR</div><div>${fls(f.isr)}</div>
  <div>依存先機能</div><div>${Object.entries(f.depends_on_features).map(([k,v])=>ftl(k)+` <span class="mut">x${v}</span>`).join('<br>')||'-'}</div>
  <div>利用元機能</div><div>${Object.entries(f.used_by_features).map(([k,v])=>ftl(k)+` <span class="mut">x${v}</span>`).join('<br>')||'-'}</div>
  <div>#if 条件</div><div>${tags(f.conditions,'org')}</div>
  </div></div><div class="box"><div class="kv">
  <div>書き込むグローバル</div><div>${tags(f.globals_written)}</div>
  <div>参照のみのグローバル</div><div>${tags(f.globals_read_only)}</div>
  <div>使用ロック</div><div>${tags(Object.entries(f.locks).map(([k,v])=>k+' x'+v),'red')}</div>
  <div>キュー操作</div><div>${tags(f.queue_ops,'blu')}</div>
  <div>診断ID</div><div>${tags(f.diag_ids,'grn')}</div>
  <div>外部API</div><div>${tags(f.external_apis.slice(0,40))}</div>
  <div>ガード / 排他警告</div><div>${f.guards} / ${f.lock_warnings}</div>
  </div></div></div>
  <h3>呼び出し関係（機能内）</h3><div class="box" id="cg"></div><h3>関数</h3>`);
  callGraph($('#cg'),f.members);
  funcTable(f.members.map(k=>F[k]));
};

function callGraph(el,members){
  const set=new Set(members);const depth={};
  const roots=members.filter(k=>!F[k].callers.some(c=>set.has(c)));
  const q=(roots.length?roots:[members[0]]).map(k=>[k,0]);
  while(q.length){const [k,d]=q.shift();if(depth[k]!==undefined&&depth[k]>=d)continue;if(d>12)continue;depth[k]=d;F[k].callees.filter(c=>set.has(c)&&c!==k).forEach(c=>q.push([c,d+1]))}
  members.forEach(k=>{if(depth[k]===undefined)depth[k]=0});
  const cols={};members.forEach(k=>(cols[depth[k]]=cols[depth[k]]||[]).push(k));
  const nc=Object.keys(cols).length,maxr=Math.max(...Object.values(cols).map(c=>c.length));
  if(members.length>150){el.innerHTML='<span class="mut">関数が多いため図は省略しました（callgraph.dot を Graphviz で表示できます）</span>';return}
  const CW=210,RH=30,W=nc*CW+40,H=maxr*RH+30,pos={};
  Object.entries(cols).forEach(([d,ks])=>ks.forEach((k,i)=>pos[k]=[20+d*CW,15+i*RH]));
  let s=`<svg width="${W}" height="${H}"><defs><marker id="a2" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,0L10,5L0,10z" fill="#8895aa"/></marker></defs>`;
  members.forEach(k=>F[k].callees.forEach(c=>{if(!set.has(c)||c===k)return;const [x1,y1]=pos[k],[x2,y2]=pos[c];const back=x2<=x1;s+=`<path d="M${x1+180},${y1+10} C${x1+200+(back?60:0)},${y1+10} ${x2-20-(back?60:0)},${y2+10} ${x2},${y2+10}" fill="none" stroke="${back?'#d9822b':'#aab4c4'}" marker-end="url(#a2)"/>`}));
  members.forEach(k=>{const f=F[k],[x,y]=pos[k];const fill=f.context==='ISR'?'#fde2e2':(f.critical_sections&&f.critical_sections.length?'#fdebd3':(f.static?'#f3f4f6':'#e1ebfd'));
    s+=`<g style="cursor:pointer" onclick="showFunc('${esc(k).replace(/'/g,"\\'")}')"><rect x="${x}" y="${y}" width="180" height="20" rx="4" fill="${fill}" stroke="${f.lock_warnings&&f.lock_warnings.length?'#c0392b':'#9aa6b8'}" stroke-width="${f.lock_warnings&&f.lock_warnings.length?2:1}"/><text x="${x+6}" y="${y+14}">${esc(f.name).slice(0,28)}</text><title>${esc(f.signature)}</title></g>`});
  el.innerHTML=`<div style="overflow:auto">${s}</svg></div><div class="legend small mut"><span>■青: 公開関数</span><span>■灰: static</span><span>■橙: 排他区間あり</span><span>■赤: ISR</span><span>赤枠: 排他の警告あり</span></div>`;
}

function funcTable(rows,q){
  table(M(),[['関数',r=>r.name,null,r=>fl(r.id)],['ファイル',r=>r.file+':'+r.line],['機能',r=>r.feature||'',null,r=>ftl(r.feature)],['行数',r=>r.loc],['複雑度',r=>r.complexity||0],['呼出元',r=>r.fan_in],['呼出先',r=>r.fan_out],
   ['属性',r=>[r.static?'static':'',r.context,r.reached_from_isr.length?'ISR到達':''].join(' '),null,r=>tags([r.static?'static':null,r.context||null,r.reached_from_isr.length?'ISR到達':null,r.unused?'未使用':null].filter(x=>x),'')],
   ['ロック',r=>(r.critical_sections||[]).map(s=>s.resource).join(' '),null,r=>tags([...new Set((r.critical_sections||[]).map(s=>s.kind+':'+s.resource))],'red')],
   ['警告',r=>(r.lock_warnings||[]).length,null,r=>(r.lock_warnings||[]).length?`<b class="sev-高">${r.lock_warnings.length}</b>`:''],
   ['ガード',r=>(r.guards||[]).length],['キュー',r=>(r.queue_ops||[]).map(x=>x.name).join(' '),null,r=>tags([...new Set((r.queue_ops||[]).map(x=>x.name))],'blu')],
   ['#if',r=>(r.cond||[]).join(' '),null,r=>tags(r.cond,'org')]],rows,{q});
}
VIEWS.functions=(q)=>{h('<h2>関数一覧</h2>');funcTable(Object.values(F),q)};

function showFunc(k){
  const f=F[k];if(!f)return;const el=$('#detail');
  const cs=f.critical_sections||[],gd=f.guards||[],wn=f.lock_warnings||[];
  let src='';
  if(f.source){const lines=f.source.split('\n');
    src=lines.map((l,i)=>{const ln=f.line+i;let c='';if(cs.some(s=>ln>=s.start&&ln<=(s.end||f.end_line)))c='cs';if(gd.some(g=>g.line===ln))c='gd';if(wn.some(w=>w.line===ln))c='wn';return `<span class="ln ${c}"><i>${ln}</i>${esc(l)}</span>`}).join('')}
  el.innerHTML=`<button class="close" onclick="$('#detail').style.display='none'">閉じる ✕</button>
  <h2>${esc(f.name)}</h2><div class="mut">${esc(f.file)}:${f.line}-${f.end_line}（${f.loc}行） / 機能 ${ftl(f.feature)}</div>
  <pre style="white-space:pre-wrap;background:#f4f6f9;padding:6px 8px;border-radius:6px">${esc(f.signature)}</pre>
  ${f.comment?`<div class="box small" style="white-space:pre-wrap">${esc(f.comment)}</div>`:''}
  <div class="box"><div class="kv">
  <div>属性</div><div>${tags([f.static?'static':'公開',f.context||null,f.unused?'未使用':null,f.always_called_in_cs?'常に排他区間内で呼ばれる':null,f.recursive?'再帰':null].filter(x=>x))}</div>
  <div>ISRから到達</div><div>${fls(f.reached_from_isr)}</div>
  <div>有効条件(#if)</div><div>${tags(f.cond,'org')}</div>
  <div>複雑度 / ループ深さ</div><div>${f.complexity} / ${f.max_loop_depth}（return ${f.returns}）</div>
  <div>呼び出し元</div><div>${fls(f.callers)}</div>
  <div>呼び出し先</div><div>${fls(f.callees)}</div>
  <div>外部API</div><div>${tags(f.external_calls)}</div>
  <div>関数ポインタ呼出し</div><div>${tags((f.indirect_calls||[]).map(c=>c.expr+' (行'+c.line+')'))}</div>
  <div>グローバル 読取</div><div>${tags(f.globals_read)}</div>
  <div>グローバル 書込</div><div>${tags(f.globals_written,'org')}</div>
  <div>グローバル 読み書き</div><div>${tags(f.globals_rw,'org')}</div>
  <div>アドレス渡し</div><div>${tags(f.globals_addr)}</div>
  <div>使用マクロ</div><div>${tags((f.macros_used||[]).slice(0,40))}</div>
  <div>型</div><div>${tags(f.types_used)}</div>
  <div>診断API</div><div>${tags((f.diag_calls||[]).map(d=>d.api+'('+d.id+')'),'grn')}</div>
  <div>区間内から呼ばれる</div><div>${tags(f.called_in_cs_by)}</div>
  </div></div>
  ${cs.length?`<h3>排他区間</h3><table><tr><th>行</th><th>種別</th><th>ロック</th><th>区間内 書込</th><th>区間内 読取</th><th>区間内 呼出し</th><th>外側</th></tr>${cs.map(s=>`<tr><td>${s.start}-${s.end||'<b class=sev-高>未解放</b>'}${s.early_exits?'<br><span class=mut>早期解放 '+s.early_exits.join(',')+'</span>':''}</td><td>${esc(s.kind)}</td><td>${esc(s.resource)}<br><span class=mut>${esc(s.enter_api)}→${esc(s.exit_api||'')}</span></td><td>${tags(s.globals_written,'org')}</td><td>${tags(s.globals_read)}</td><td>${fls(s.calls)}</td><td>${tags(s.nested_in,'red')}</td></tr>`).join('')}</table>`:''}
  ${wn.length?`<h3>排他の警告</h3><ul>${wn.map(w=>`<li class="sev-高">行${w.line}: ${esc(w.type)} <span class="mut">${esc(w.detail)}</span></li>`).join('')}</ul>`:''}
  ${gd.length?`<h3>ガード処理</h3><table><tr><th>行</th><th>種別</th><th>条件</th><th>動作</th></tr>${gd.map(g=>`<tr><td>${g.line}</td><td>${tags(g.kinds,'grn')}</td><td><code>${esc(g.condition)}</code></td><td>${esc(g.action)} ${tags(g.error_calls)}</td></tr>`).join('')}</table>`:''}
  ${src?`<h3>ソース <span class="small mut">（背景: 赤紫=排他区間 / 緑=ガード / 赤=警告行）</span></h3><pre class="src">${src}</pre>`:''}`;
  el.style.display='block';el.scrollTop=0;
}

VIEWS.locks=()=>{const C=D.concurrency;
  h('<div class="note">検出ルールは関数名のパターンです（GetSpinlock / SchM_Enter_* / SuspendAllInterrupts / DisableInterrupts 等）。独自APIは設定ファイル（rules.json）の locks に追加できます。解析は関数内の字句順で行い、実行経路の完全な追跡ではありません。</div><h2>ロック一覧</h2>');
  table(M(),[['ロック/リソース',r=>r.resource],['種別',r=>r.kind],['区間数',r=>r.sections],['最大区間行数',r=>r.max_lines],['API',r=>r.apis.join(' '),null,r=>tags(r.apis)],['使う関数',r=>r.functions.length,null,r=>fls(r.functions,12)],['区間内で書く',r=>r.globals_written.join(' '),null,r=>tags(r.globals_written,'org')],['区間内で読む',r=>r.globals_read.join(' '),null,r=>tags(r.globals_read)],['区間内の呼出し',r=>r.calls.length,null,r=>fls(r.calls,10)]],C.locks);
  h('<h2>排他の警告</h2>');
  table(M(),[['種別',r=>r.type,null,r=>`<b class="sev-高">${esc(r.type)}</b>`],['関数',r=>r.function,null,r=>fl(r.function)],['場所',r=>r.file+':'+r.line],['詳細',r=>r.detail]],C.warnings);
  h('<h2>排他漏れ候補（グローバル変数）</h2><div class="note">「区間内と区間外の両方でアクセス」または「ISR と他関数で共有され排他なし」の変数。呼び出し元が常に排他区間内で呼んでいる関数は除外済み。1バイト変数の読み取りのみ等、問題にならない場合もあります。</div>');
  table(M(),[['重要度',r=>({高:0,中:1,低:2})[r.severity],null,r=>`<span class="sev-${r.severity}">${r.severity}</span>`],['変数',r=>r.global],['理由',r=>r.reason],['volatile',r=>r.volatile?'○':''],['保護ロック',r=>r.locks.join(' '),null,r=>tags(r.locks,'red')],['保護して触る関数',r=>r.protected_in.join(' '),null,r=>fls(r.protected_in,8)],['排他なし書込',r=>r.unprotected_write.join(' '),null,r=>fls(r.unprotected_write,8)],['排他なし読取',r=>r.unprotected_read.join(' '),null,r=>fls(r.unprotected_read,8)],['ISR関連',r=>r.isr.join(' '),null,r=>fls(r.isr)]],C.race_candidates);
  h('<h2>ロックの入れ子（外側 → 内側）</h2>');
  table(M(),[['外側',r=>r.outer],['内側',r=>r.inner],['回数',r=>r.count]],C.order_pairs);
};

VIEWS.queues=()=>{const Q=D.queues;
  h('<h2>キュー風の構造体</h2><div class="note">head/tail/count/rd/wr 等のインデックス系フィールドを2つ以上持ち、配列またはポインタを含む構造体を検出しています。</div>');
  table(M(),[['構造体',r=>r.name],['場所',r=>r.file+':'+r.line],['インデックス系',r=>r.index_fields.join(' '),null,r=>tags(r.index_fields,'blu')],['全フィールド',r=>r.fields.join(' '),null,r=>tags(r.fields)]],Q.queue_structs);
  h('<h2>キューの実体（グローバル変数）</h2>');
  table(M(),[['変数',r=>r.name],['型',r=>r.type],['場所',r=>r.file+':'+r.line]],Q.instances);
  h('<h2>キュー関連の関数</h2>');
  table(M(),[['関数',r=>r.function,null,r=>fl(r.function)],['役割(名前から推定)',r=>r.role.join(' '),null,r=>tags(r.role,'blu')],['キュー型',r=>r.queue_structs.join(' '),null,r=>tags(r.queue_structs)],['キュー変数',r=>r.queue_globals.join(' '),null,r=>tags(r.queue_globals)],['呼ぶキュー操作',r=>r.calls_queue_ops.join(' '),null,r=>fls(r.calls_queue_ops)],['自身で排他',r=>r.has_lock?'○':'',null,r=>r.has_lock?'<span class="tag grn">あり</span>':'<span class="tag">なし</span>'],['常に排他内で呼ばれる',r=>r.always_called_in_cs?'○':''],['コンテキスト',r=>r.context],['ISRから到達',r=>r.reached_from_isr.join(' '),null,r=>fls(r.reached_from_isr)],['ガード',r=>r.guards.join(' '),null,r=>r.guards.map(g=>`<code>${esc(g)}</code>`).join('<br>')]],Q.functions);
};

VIEWS.guards=()=>{const G=D.guards;
  h(`<h2>ガード処理の種類</h2><div class="cards">${Object.entries(G.kind_counts).map(([k,v])=>`<div class="card"><div class="v">${v}</div><div class="k">${esc(k)}</div></div>`).join('')}</div>`);
  h('<h2>NULLチェックのないポインタ引数（公開関数）</h2>');
  table(M(),[['関数',r=>r.function,null,r=>fl(r.function)],['場所',r=>r.file+':'+r.line],['未チェック引数',r=>r.unchecked_pointer_params.join(' '),null,r=>tags(r.unchecked_pointer_params,'org')]],G.missing_null_check_candidates);
  h('<h2>ガード処理一覧</h2>');
  const rows=[];Object.values(F).forEach(f=>(f.guards||[]).forEach(g=>rows.push(Object.assign({fid:f.id,file:f.file},g))));
  table(M(),[['関数',r=>r.fid,null,r=>fl(r.fid)],['場所',r=>r.file+':'+r.line],['種別',r=>r.kinds.join(' '),null,r=>tags(r.kinds,'grn')],['条件',r=>r.condition,null,r=>`<code>${esc(r.condition)}</code>`],['動作',r=>r.action],['対象引数',r=>r.params.join(' ')],['対象グローバル',r=>r.globals.join(' ')],['エラー報告',r=>r.error_calls.join(' ')]],rows);
};

VIEWS.config=()=>{
  h('<h2>#if / #ifdef の切替マクロ</h2><div class="note">条件コンパイルで使われるマクロと、それによって有効/無効が切り替わる関数。ガソリン/ディーゼル等の仕向け切替を探すのに使えます。</div>');
  table(M(),[['マクロ',r=>r.macro],['出現数',r=>r.occurrences],['影響行数',r=>r.lines_affected],['定義値',r=>r.defined_values.join(' '),null,r=>tags(r.defined_values)],['定義場所',r=>r.defined_in.join(' ')],['影響関数',r=>r.functions.length,null,r=>fls(r.functions,15)],['ファイル',r=>r.files.join(' '),null,r=>tags(r.files.slice(0,6))],['ガード',r=>r.include_guard?'include guard':'']],D.config.switches);
};

VIEWS.diag=()=>{
  h(`<h2>診断API の呼び出し回数</h2><div>${tags(Object.entries(D.diag.api_counts).map(([k,v])=>k+' x'+v),'grn')}</div><h2>診断ID（API の第1引数）</h2>`);
  table(M(),[['ID',r=>r.id],['種別',r=>r.kinds.join(' '),null,r=>tags(r.kinds,'grn')],['API',r=>r.apis.join(' '),null,r=>tags(r.apis)],['呼ぶ関数',r=>r.functions.length,null,r=>fls(r.functions,12)]],D.diag.ids);
};

VIEWS.data=()=>{
  h('<h2>グローバル変数</h2>');
  table(M(),[['変数',r=>r.name],['型',r=>r.type],['場所',r=>r.file+':'+r.line],['属性',r=>[r.static?'static':'',r.extern?'extern':'',r.const?'const':'',r.volatile?'volatile':'',r.array?'配列':''].join(' '),null,r=>tags([r.static?'static':null,r.extern?'extern':null,r.const?'const':null,r.volatile?'volatile':null,r.array?'配列':null].filter(x=>x))],['読む関数',r=>r.readers.length,null,r=>fls(r.readers,8)],['書く関数',r=>r.writers.length,null,r=>fls(r.writers,8)],['機能',r=>r.features.join(' '),null,r=>r.features.map(ftl).join('<br>')],['#if',r=>r.cond.join(' '),null,r=>tags(r.cond,'org')]],Object.values(D.globals));
  h('<h2>構造体 / 共用体</h2>');
  table(M(),[['名前',r=>r.name],['場所',r=>r.file+':'+r.line],['フィールド',r=>r.fields.length,null,r=>r.fields.map(x=>`<code>${esc(x.type)} ${esc(x.name)}</code>`).join('<br>')],['キュー風',r=>r.is_queue_like?'○':''],['使う関数',r=>r.used_by.length,null,r=>fls(r.used_by,10)]],D.structs);
  h('<h2>enum</h2>');
  table(M(),[['名前',r=>r.name],['場所',r=>r.file+':'+r.line],['要素',r=>r.items.length,null,r=>r.items.map(x=>esc(x.name)+(x.value?'='+esc(x.value):'')).join(', ')],['使う関数',r=>r.used_by.length,null,r=>fls(r.used_by,10)]],D.enums);
  h('<h2>マクロ</h2>');
  const ms=[];Object.values(D.macros).forEach(a=>a.forEach(m=>ms.push(m)));
  table(M(),[['名前',r=>r.name],['引数',r=>r.params||''],['値',r=>r.value,null,r=>`<code>${esc(r.value)}</code>`],['場所',r=>r.file+':'+r.line],['#if',r=>r.cond.join(' '),null,r=>tags(r.cond,'org')]],ms);
  h('<h2>解析範囲外の呼び出し先（外部API）</h2>');
  table(M(),[['関数名',r=>r[0]],['呼び出し回数',r=>r[1]]],Object.entries(D.external_calls));
};

VIEWS.files=()=>{
  h('<h2>ファイル</h2>');
  table(M(),[['ファイル',r=>r.path],['行数',r=>r.lines],['文字コード',r=>r.encoding],['関数',r=>r.functions.length,null,r=>fls(r.functions,10)],['include',r=>r.includes.join(' '),null,r=>tags(r.includes.slice(0,10))],['解析不可の行数',r=>r.parse_errors,null,r=>r.parse_errors?`<b class="sev-中">${r.parse_errors}</b> <span class="mut small">${r.error_lines.join(',')}</span>`:'0']],D.files);
};

const [t0,a0]=(location.hash.slice(1)||'overview').split(':');go(VIEWS[t0]?t0:'overview',a0);
</script></body></html>
"""


def write_html(a, path, include_source=True):
    data = strip_for_json(a, include_source)
    for f in data["functions"].values():
        f.pop("tokens", None)
    js = json.dumps(data, ensure_ascii=False, default=list).replace("</", "<\\/")
    html = TEMPLATE.replace("__TITLE__", a["summary"]["project"]).replace("__DATA__", js)
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
