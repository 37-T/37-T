'use strict';
const $ = id => document.getElementById(id);
const el = (tag, text, cls) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};
function button(text, action, cls) {
  const b = el('button', text, cls);
  b.type = 'button';
  b.onclick = action;
  return b;
}
const names = {missing:'未命中',weak:'依据偏弱',ambiguous:'多条竞争',hit:'已匹配',
  lost:'失去依据',changed:'答案变更',gained:'新增覆盖',unresolved:'仍待确认',stable:'未变化',rerouted:'来源切换'};
let mode = 'gaps', version = 0, data, presets, model = false, filter = 'all';
const fields = [
  ['questions','历史提问','一行一条。重复出现的问法会计入频次。'],
  ['kb','当前知识库','每行格式为 编号 | 关键词或标题 | 答案'],
  ['next','新版草稿','复制旧版再修改，或导入新版文本。']
];
function invalidate(message='输入已变更，请重新运行。') {
  version++;
  data = null;
  $('status').textContent = message;
  ['results','summary','filters'].forEach(id => $(id).replaceChildren());
  $('md').disabled = $('fixture').disabled = true;
}
for (const [key,label,tip] of fields) {
  const box = el('div',undefined,'field'), row = el('div',undefined,'row');
  box.id = key + 'Box';
  const name = el('label',label);
  name.htmlFor = key;
  const input = el('input'), text = el('textarea');
  input.type = 'file'; input.accept = '.txt,.md,text/plain'; input.hidden = true;
  text.id = key; text.rows = 7; text.spellcheck = false;
  text.oninput = () => invalidate();
  input.onchange = async () => {
    const file = input.files[0]; input.value = '';
    if (!file) return;
    if (file.size > 1500000) return invalidate('文件过大，请拆分至每份 1.5 MB 以内。');
    try {
      text.value = new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer());
      invalidate();
    } catch {invalidate('无法读取，请确认文件已保存为 UTF-8 纯文本。');}
  };
  row.append(name,button('导入文本',()=>input.click(),'link'));
  box.append(row,el('small',tip),text,input);
  if (key==='next') box.append(button('用当前版本填充',()=>{
    if (text.value && !confirm('覆盖新版草稿？')) return;
    text.value=$('kb').value; invalidate();
  },'link'));
  $('fields').append(box);
}
function payload() {
  return Object.fromEntries(fields.filter(([k])=>mode==='replay'||k!=='next').map(([k])=>[k,$(k).value]));
}
async function api(path, body) {
  const r = await fetch('/api/'+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  const j = await r.json();
  if (!r.ok) throw new Error(j.error);
  return j;
}
function metric(label, value) {
  const m = el('div',label,'metric');
  m.append(el('b',value));
  $('summary').append(m);
}
function citation(d) {return d ? d.id+' · 第 '+d.line+' 行' : '无可靠匹配';}
function template(card,r) {
  const form = el('form');
  const title = el('input'), ans = el('textarea');
  title.value = r.question.replaceAll('|',' ');
  title.setAttribute('aria-label','补录检索词');
  ans.placeholder='输入已确认的答案，系统不会自动编造政策';
  ans.setAttribute('aria-label','已确认的答案'); ans.required=true;
  const id = 'FAQ-'+Date.now().toString(36);
  const save = el('button','加入新版并回放','primary');
  form.append(el('small','请先核实适用对象、具体承诺和例外。只会修改本页草稿。'),title,ans,save);
  form.onsubmit = e=>{
    e.preventDefault();
    if(!ans.value.trim() || !title.value.trim() || title.value.includes('|')) {
      return $('status').textContent='请填写关键词和答案，关键词不能含竖线。';
    }
    const base = $('next').value.trim() || $('kb').value.trim();
    $('next').value = base+'\n'+id+' | '+title.value+' | '+ans.value.trim().replace(/[\r\n]+/g,' ');
    change('replay');
  };
  card.append(form);
  ans.focus();
}
function renderCard(r) {
  const card = el('article',undefined,'card'), header = el('div',undefined,'row');
  const tags=el('div',undefined,'tags');
  tags.append(el('span',names[r.status],'tag '+r.status),el('b',r.count+' 次'));
  header.append(el('h3',r.question),tags); card.append(header);
  if (mode==='replay') {
    const pair = el('div',undefined,'pair');
    for (const [label,d,state] of [['旧版',r.before,r.old_state],['新版',r.after,r.new_state]]) {
      const col = el('div');
      col.append(el('small',label+' · '+citation(d)), el('p',d ? d.answer : names[state]));
      pair.append(col);
    }
    card.append(pair);
    if(r.review) card.append(el('p',r.status==='lost'?'优先检查：旧版有依据，新版需要人工复核。':'优先检查：数字或限制条件可能有变化。','note'));
  } else {
    if (r.examples?.length>1) {
      const detail=el('details');
      detail.append(el('summary','查看 '+r.examples.length+' 种问法'));
      for(const x of r.examples) detail.append(el('p',x.count+' × '+x.question,'note'));
      card.append(detail);
    }
    const tips={missing:'暂未找到相关条目，建议先确认规则再补录。',weak:'关键词重合较少，请检查业务范围和问法。',ambiguous:'多条答案排名接近，请检查版本或适用对象。'};
    if(tips[r.status]) card.append(el('p',tips[r.status],'note'));
    for(const d of r.candidates.slice(0,r.status==='hit'?1:3))
      card.append(el('p',citation(d)+'　'+d.answer,'line'));
    if(r.status!=='hit'){
      const actions=el('div',undefined,'actions');
      if(r.status==='ambiguous') actions.append(button('检查新版条款',()=>change('replay')));
      else actions.append(button('补录到草稿',e=>{e.target.disabled=true;template(card,r);}));
      if(model) actions.append(button('本地 AI 生成追问',async e=>{
        const b=e.target;b.disabled=true;
        const out=el('div','正在生成…','line');card.append(out);
        try{out.textContent=(await api('draft',{question:r.question})).checks.join('　');}
        catch(err){out.textContent=err.message;}finally{b.disabled=false;}
      }));
      card.append(actions);
    }
  }
  $('results').append(card);
}
function render(){
  ['results','summary','filters'].forEach(id=>$(id).replaceChildren());
  const gap=mode==='gaps';
  metric('提问总次数',data.total);
  metric(gap?'需复核次数':'优先检查次数',gap?data.flagged:data.priority);
  metric(gap?'缺口组数':'新增覆盖次数',gap?data.groups.length:data.stats.gained||0);
  const rows=gap?[...data.groups,...data.covered]:data.rows;
  const tabs=gap?{all:'需复核',hit:'已匹配'}:{all:'全部',review:'优先检查',...Object.fromEntries(Object.keys(data.stats).map(k=>[k,names[k]]))};
  for(const [k,v] of Object.entries(tabs)) $('filters').append(button(v,()=>{filter=k;render();},filter===k?'on':''));
  const shown=rows.filter(r=>filter==='all'?(!gap||r.status!=='hit'):filter==='review'?r.review:r.status===filter);
  shown.forEach(renderCard);
  if(!shown.length) $('results').append(el('p','当前筛选下没有记录。','note'));
}
async function run(){
  invalidate('正在检查…'); const ticket=version;
  try{
    const res=await api(mode,payload());
    if(ticket!==version)return;
    data=res;filter='all';$('status').textContent='';
    $('md').disabled=false;$('fixture').disabled=mode!=='replay';
    render();
  }catch(err){if(ticket===version)invalidate(err.message);}
}
function change(m){
  mode=m;const gap=m==='gaps';
  $('gap').setAttribute('aria-pressed',gap);$('play').setAttribute('aria-pressed',!gap);
  $('nextBox').hidden=gap;$('fixture').hidden=gap;
  $('run').textContent=gap?'分析问题 →':'回放两个版本 →';
  $('heading').textContent=gap?'按频次排查':'对比答案依据';
  for(const [k] of fields) $(k).rows=gap?5:3;
  run();
}
function reset(){
  for(const [k] of fields) $(k).value=presets[$('preset').value][k];
  change(mode);
}
function download(name,text){
  const a=el('a');a.download=name;a.href=URL.createObjectURL(new Blob([text],{type:'text/plain;charset=utf-8'}));
  a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000);
}
$('md').onclick=()=>{
  const rows=mode==='gaps'?data.groups:data.rows;
  const plain=s=>s.replace(/[\\\x60*_{}[\]()<>#+!|~]/g,'\\$&');
  const out=['# EchoAudit · '+$('heading').textContent,'共 '+data.total+' 次提问。关键词匹配结果需人工复核。'];
  for(const r of rows){
    out.push('## '+names[r.status]+' · '+r.count+' 次 · '+plain(r.question));
    if(r.review)out.push('优先复核');
    if(r.examples)out.push(...r.examples.map(x=>'- '+x.count+' × '+plain(x.question)));
    const refs=r.candidates||[r.before,r.after];
    refs.forEach((d,i)=>out.push((r.candidates?'候选':i?'新版':'旧版')+' · '+plain(citation(d)+' '+(d?.answer||''))));
  }
  download('echo-'+mode+'.md',out.join('\n\n'));
};
$('fixture').onclick=()=>{
  if(confirm('测试集包含输入的原始问题及两版知识库，可能含敏感信息。确认保存到本机？'))
    download('fixture.json',JSON.stringify(payload(),null,2));
};
$('gap').onclick=()=>change('gaps');$('play').onclick=()=>change('replay');
$('run').onclick=run;
$('load').onclick=()=>{if(confirm('将替换当前输入与草稿，是否载入示例？'))reset();};
$('clear').onclick=()=>{if(confirm('清空本页的输入及草稿？')){fields.forEach(([k])=>$(k).value='');invalidate('请粘贴数据或载入示例。');}};
async function init(){
  const [p,settings]=await Promise.all(['examples.json','api/status'].map(path=>fetch('/'+path).then(r=>r.json())));
  presets=p;model=settings.model;
  $('privacy').textContent=model?'本地模型已配置':'本地运行 · 无需密钥';
  presets.forEach((e,i)=>$('preset').append(new Option(e.name,i)));
  reset();
}
init().catch(()=>invalidate('请运行 start.cmd 或 python server.py 后打开本地页面。'));
