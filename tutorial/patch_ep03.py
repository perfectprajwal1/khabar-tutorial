import re, sys

src = open('ep02.html', encoding='utf-8').read()
out = src

def rep(old, new, count=1):
    global out
    n = out.count(old)
    if n != count:
        print('MISS(%d): %r' % (n, old[:70]))
        sys.exit(1)
    out = out.replace(old, new)

# 1 title
rep('<title>Excel CONCATENATE — Khabar Minute tutorial</title>',
    '<title>Excel IF — Khabar Minute tutorial</title>')

# 2 tag
rep('<div class="tag">TUTORIAL 02</div>', '<div class="tag">TUTORIAL 03</div>')

# 3 headline
rep('''    <div class="eyebrow">नाम थाहा छ, फोन चाहियो?</div>
    <h1>VLOOKUP: अर्को टेबलबाट<br><em>फोन नम्बर</em> झिक्ने</h1>''',
    '''    <div class="eyebrow">अंक हेरेर पास कि फेल?</div>
    <h1>IF: अंक हेरेर<br><em>पास/फेल</em> आफैं लेख्ने</h1>''')

# 4 column widths
rep('''        <div class="c" style="width:200px">A</div>
        <div class="c" style="width:190px">B</div>
        <div class="c" style="width:140px">C</div>
        <div class="c" style="width:60px">D</div>
        <div class="c" style="width:170px">E</div>
        <div class="c" style="width:184px">F</div>''',
    '''        <div class="c" style="width:240px">A</div>
        <div class="c" style="width:120px">B</div>
        <div class="c" style="width:190px">C</div>
        <div class="c" style="width:210px">D</div>
        <div class="c" style="width:120px">E</div>
        <div class="c" style="width:64px">F</div>''')

# 5 DATA
old_data = src[src.index('const DATA = {'):src.index('const COLS =')]
rep(old_data,
    '''const DATA = {
  A1:["विद्यार्थी"], B1:["अंक"], C1:["नतिजा"],
  A2:["सीता"],      B2:["82"],
  A3:["राम"],       B3:["55"],
  A4:["अनु"],       B4:["40"],
  A5:["बिशाल"],     B5:["67"],
  A6:["दीपेश"],     B6:["91"]
};
''')
rep("const COLS = {A:200, B:190, C:140, D:60, E:170, F:184};",
    "const COLS = {A:240, B:120, C:190, D:210, E:120, F:64};")

# 6 anatomy card
start = out.index('  <div id="anatomy">')
end = out.index('  <div id="endcard">')
out = out[:start] + '''  <div id="anatomy">
    <div class="cap">IF का तीन भाग</div>
    <div class="formula"><span class="fn">=IF(</span>B2&gt;=40, "पास", "फेल"<span class="fn">)</span></div>
    <div class="parts">
      <div class="part"><div class="tok">B2&gt;=40</div><div class="lbl">सर्त (जाँच)</div></div>
      <div class="part"><div class="tok">"पास"</div><div class="lbl">सर्त मिले</div></div>
      <div class="part"><div class="tok">"फेल"</div><div class="lbl">नमिले</div></div>
    </div>
    <div class="note">टेक्स्ट जहिल्यै <b>"उद्धरण"</b> भित्र राख्नुहोस् — नत्र Excel ले नाम ठान्छ।</div>
  </div>

''' + out[end:]

# 7 endcard
start = out.index('  <div id="endcard">')
end = out.index('  <div id="badge">')
out = out[:start] + '''  <div id="endcard">
    <div class="kicker">सिकियो</div>
    <h2>IF</h2>
    <div class="sub">अंक, मिति वा जुनसुकै मान जाँचेर दुईमध्ये एउटा जवाफ दिने फर्मुला</div>
    <div class="rule"></div>
    <div class="code ok"><span class="lbl">सही: बराबर पनि समेट्ने</span><span class="fn">=IF(</span>B2<span class="zero">&gt;=</span>40,"पास","फेल"<span class="fn">)</span></div>
    <div class="code warn"><span class="lbl">गलत: बराबर छुटाउने</span>=IF(B2<span class="x">&gt;</span>40,"पास","फेल") <span class="x">✗ ४० ल्याउने फेल</span></div>
    <div class="recap">
      <div><b>१</b> सर्त लेख</div>
      <div><b>२</b> दुई जवाफ</div>
      <div><b>३</b> कुनामा तान</div>
    </div>
    <div class="ask">
      <div class="pill">कमेन्ट</div>
      <div class="txt">अर्को कुन फर्मुला सिक्न चाहनुहुन्छ?</div>
    </div>
  </div>

''' + out[end:]

# 8 badge text
rep('<div id="badge">गलत फोन</div>', '<div id="badge">४० फेल भयो</div>')

# 9 captions
start = out.index('const CAPTIONS = [')
end = out.index('];', start) + 2
out = out[:start] + '''const CAPTIONS = [
  'अंक हेरेर <b>पास</b> कि <b>फेल</b> लेख्ने काम Excel ले गरोस्।',
  '<code>C2</code> मा फर्मुला लेख्नुहोस् — <b>=IF(B2&gt;=40,"पास","फेल")</b>',
  '<b>B2&gt;=40</b> सर्त · <b>"पास"</b> सर्त मिले · <b>"फेल"</b> नमिले',
  'सेलको <b>कुनामा</b> तान्नुहोस् — पाँचै जनाको नतिजा तयार।',
  '<b>&gt;</b> लेख्दा बराबर ४० ल्याउने पनि <b>फेल</b> हुन्छ — ध्यान दिनुहोस्।',
  '<b>&gt;=</b> लेख्नुहोस् — बराबर अंक पनि पास। सर्त ठ्याक्कै लेख्नु नै काम।',
  'यति नै! अब तपाईं आफैं <b>IF</b> ले निर्णय गर्न सक्नुहुन्छ।'
];''' + out[end:]

# 10 evaluator: IF branch
rep("    if(fname==='VLOOKUP') return vlookup(args);",
    "    if(fname==='VLOOKUP') return vlookup(args);\n    if(fname==='IF') return ifFn(args);")

# 11 ifFn + cond, inserted before recalcAll
rep("function recalcAll(){",
    '''function numOf(v){
  const s = String(v).trim().replace(/,/g,'');
  return s !== '' && !isNaN(Number(s)) ? Number(s) : null;
}
function evalCond(t){
  const m = String(t).match(/^(.*?)(>=|<=|<>|>|<|=)(.*)$/);
  if(!m) return !!parseTerm(t);
  const a = parseTerm(m[1]), b = parseTerm(m[3]);
  const na = numOf(a), nb = numOf(b);
  const L = na === null ? String(a).trim() : na;
  const R = nb === null ? String(b).trim() : nb;
  switch(m[2]){
    case '>=': return L >= R;
    case '<=': return L <= R;
    case '>':  return L >  R;
    case '<':  return L <  R;
    case '<>': return L !== R;
    default:   return L == R;   // eslint-disable-line eqeqeq
  }
}
function ifFn(args){
  const cond = evalCond(args[0] || '');
  return parseTerm(cond ? (args[1] || '') : (args[2] || ''));
}
function recalcAll(){''')

# 12 hooks: select() beat, commit() rules
rep("  if(ref === 'F2' && beat < 1) setBeat(1);", "  if(ref === 'C2' && beat < 1) setBeat(1);")
rep('''  if(ref === 'F2' && raw.trim().toUpperCase().startsWith('=VLOOKUP') && raw.indexOf(',0') > -1){
    setTimeout(showAnatomy, 650);
  }
  if(ref === 'E2' && raw.trim() === 'मिना'){
    setCaption(CAPTIONS[4], 4);
  }
  if(ref === 'F2' && raw.trim().toUpperCase() === '=VLOOKUP(E2,$A$2:$C$6,2)'){
    setCaption(CAPTIONS[5], 4);
    setTimeout(()=>{ showBadge('#cell-F2'); setTimeout(showEndCard, 1600); }, 500);
  }''',
    '''  const f = raw.trim().toUpperCase().replace(/\\s+/g, '').replace(/"/g, '"');
  if(ref === 'C2' && f.startsWith('=IF(') && f.indexOf('>=40') > -1){
    setTimeout(showAnatomy, 650);
  }
  if(ref === 'C4' && f === '=IF(B4>40,"पास","फेल")'){
    setCaption(CAPTIONS[4], 4);
    setTimeout(()=>showBadge('#cell-C4'), 450);
  }
  if(ref === 'C4' && f === '=IF(B4>=40,"पास","फेल")'){
    setCaption(CAPTIONS[5], 5);
    setTimeout(()=>{ showEndCard(); }, 1400);
  }''')

open('ep03.html', 'w', encoding='utf-8').write(out)
print('ep03.html written', len(out), 'bytes')
