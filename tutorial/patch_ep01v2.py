import sys

src = open('ep03.html', encoding='utf-8').read()
out = src

def rep(old, new):
    global out
    if out.count(old) != 1:
        print('MISS(%d): %r' % (out.count(old), old[:70])); sys.exit(1)
    out = out.replace(old, new)

rep('<title>Excel IF — Khabar Minute tutorial</title>', '<title>Excel CONCATENATE — Khabar Minute tutorial</title>')
rep('<div class="tag">TUTORIAL 03</div>', '<div class="tag">TUTORIAL 01</div>')
rep('''    <div class="eyebrow">अंक हेरेर पास कि फेल?</div>
    <h1>IF: अंक हेरेर<br><em>पास/फेल</em> आफैं लेख्ने</h1>''',
    '''    <div class="eyebrow">पहिलो नाम + थर = एउटै सेल</div>
    <h1>दुई सेल जोड्ने<br><em>CONCATENATE</em> फर्मुला</h1>''')

# data: first name, surname, full name, the & shortcut
start = out.index('const DATA = {')
end = out.index('const COLS =')
out = out[:start] + '''const DATA = {
  A1:["पहिलो नाम"], B1:["थर"], C1:["पूरा नाम"], D1:["छोटो तरिका"],
  A2:["राम"],      B2:["शर्मा"],
  A3:["सीता"],     B3:["कार्की"],
  A4:["बिशाल"],    B4:["थापा"],
  A5:["अनु"],      B5:["गुरुङ"],
  A6:["दिपेश"],    B6:["राई"]
};
''' + out[end:]
rep("const COLS = {A:240, B:120, C:190, D:210, E:120, F:64};",
    "const COLS = {A:200, B:150, C:260, D:190, E:100, F:44};")
rep('''        <div class="c" style="width:240px">A</div>
        <div class="c" style="width:120px">B</div>
        <div class="c" style="width:190px">C</div>
        <div class="c" style="width:210px">D</div>
        <div class="c" style="width:120px">E</div>
        <div class="c" style="width:64px">F</div>''',
    '''        <div class="c" style="width:200px">A</div>
        <div class="c" style="width:150px">B</div>
        <div class="c" style="width:260px">C</div>
        <div class="c" style="width:190px">D</div>
        <div class="c" style="width:100px">E</div>
        <div class="c" style="width:44px">F</div>''')

# anatomy card
start = out.index('  <div id="anatomy">'); end = out.index('  <div id="endcard">')
out = out[:start] + '''  <div id="anatomy">
    <div class="cap">फर्मुलाका तीन भाग</div>
    <div class="formula"><span class="fn">=CONCATENATE(</span>A2, " ", B2<span class="fn">)</span></div>
    <div class="parts">
      <div class="part"><div class="tok">A2</div><div class="lbl">पहिलो नाम</div></div>
      <div class="part"><div class="tok">" "</div><div class="lbl">खाली ठाउँ (उद्धरणभित्र)</div></div>
      <div class="part"><div class="tok">B2</div><div class="lbl">थर</div></div>
    </div>
    <div class="note">कम्मा (<b>,</b>) ले हरेक भाग छुट्याउँछ — बीचको खाली ठाउँ नभए नाम टाँसिन्छ।</div>
  </div>

''' + out[end:]

# end card
start = out.index('  <div id="endcard">'); end = out.index('  <div id="badge">')
out = out[:start] + '''  <div id="endcard">
    <div class="kicker">सिकियो</div>
    <h2>CONCATENATE</h2>
    <div class="sub">दुई वा धेरै सेलको कुरा एउटै सेलमा जोड्ने फर्मुला</div>
    <div class="rule"></div>
    <div class="code ok"><span class="lbl">पूरा फर्मुला</span><span class="fn">=CONCATENATE(</span>A2, " ", B2<span class="fn">)</span></div>
    <div class="code"><span class="lbl">छोटो तरिका (&amp; चिन्ह)</span>=A2<span class="zero">&amp;</span>" "<span class="zero">&amp;</span>B2</div>
    <div class="recap">
      <div><b>१</b> सेलमा क्लिक</div>
      <div><b>२</b> फर्मुला लेख</div>
      <div><b>३</b> कुनामा तान</div>
    </div>
    <div class="ask">
      <div class="pill">कमेन्ट</div>
      <div class="txt">अर्को कुन फर्मुला सिक्न चाहनुहुन्छ?</div>
    </div>
  </div>

''' + out[end:]
rep('<div id="badge">४० फेल भयो</div>', '<div id="badge">नाम टाँसियो</div>')

# captions
start = out.index('const CAPTIONS = ['); end = out.index('];', start) + 2
out = out[:start] + '''const CAPTIONS = [
  'पहिलो नाम र थर छुट्टै छ? <b>CONCATENATE</b> ले एउटै सेलमा जोड्छ।',
  '<code>C2</code> मा क्लिक गरेर फर्मुला लेख्नुहोस् — <b>=CONCATENATE(A2," ",B2)</b>',
  '<b>A2</b> = पहिलो नाम · <b>B2</b> = थर · बीचको <b>" "</b> ले दुई शब्द छुट्याउँछ।',
  'सेलको <b>कुनामा</b> तान्नुहोस् — सबै पङ्क्तिमा पूरा नाम तयार।',
  'छोटो तरिका: <b>=A2&amp;" "&amp;B2</b> — उही नतिजा, छोटो लेखाइ।',
  'यति नै! अब तपाईं आफैं <b>CONCATENATE</b> ले नाम जोड्न सक्नुहुन्छ।'
];''' + out[end:]

# hooks for this episode's two formulas
rep('''  const f = raw.trim().toUpperCase().replace(/\\s+/g, '').replace(/"/g, '"');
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
  }''',
    '''  const f = raw.trim().toUpperCase().replace(/\\s+/g, '');
  if(ref === 'C2' && f.startsWith('=CONCATENATE(')){
    setTimeout(showAnatomy, 650);
  }
  if(ref === 'D2' && f === '=A2&" "&B2'){
    setCaption(CAPTIONS[4], 4);
    setTimeout(()=>{ showBadge('#cell-D2'); setTimeout(showEndCard, 1200); }, 500);
  }''')

open('ep01v2.html', 'w', encoding='utf-8').write(out)
print('ep01v2.html written', len(out), 'bytes')
