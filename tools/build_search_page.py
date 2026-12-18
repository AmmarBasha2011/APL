#!/usr/bin/env python3
"""Build the static word-search page (search.html) next to a word index.

    python tools/build_search_page.py --index /tmp/index --out /tmp/site/search

Copies meta.json and the shard files into --out/index/ and writes --out/index.html.
The page loads meta.json once and one shard per first letter on demand (about
1.8 MB gzip in total for the whole catalogue, a few KB per query), so it needs no
server code: any static host works (GitHub Pages included). The query rules are the
ones in core/wordsearch.py; the normalisation and the synonym/domain tables are
generated from the Python modules into the page, so the two cannot drift.
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core import arabic, wordsearch  # noqa: E402

TEMPLATE = r'''<!doctype html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>بحث في كلمات APL</title>
<style>
:root{--bg:#06110c;--card:#0a1a13;--ink:#e6f5ee;--dim:#8fb3a3;--acc:#3ddc97}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.8 system-ui,"Segoe UI",Tahoma,sans-serif}
main{max-width:820px;margin:0 auto;padding:24px 18px 80px}
input{width:100%;box-sizing:border-box;background:var(--card);border:1px solid #12301f;color:var(--ink);
border-radius:10px;padding:12px 14px;font:inherit}
.r{background:var(--card);border:1px solid #12301f;border-radius:10px;padding:10px 14px;margin:10px 0}
code{font-family:ui-monospace,Consolas,monospace;direction:ltr;unicode-bidi:plaintext}
a{color:var(--acc)}.dim{color:var(--dim)}
</style></head><body><main>
<h1>بحث في كلمات APL</h1>
<p class="dim">اكتب كلمة أو جملة: «اقرأ ملف اكسل». البحث بقواعد كلمات مفتاحية ومرادفات، مش نموذج لغوي،
وبيدوّر في أسماء جداول كل المكتبات (__LIBS__ مكتبة).</p>
<input id="q" placeholder="اقرأ ملف اكسل" autofocus>
<div id="out"></div>
<script>
const SYN=__SYN__, DOMAIN=__DOMAIN__;
let META=null; const SHARDS={}; const WORDS=__WORDS__;
const DIAC=/[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed]/g;
const FORMS={'أ':'ا','إ':'ا','آ':'ا','ٱ':'ا','ى':'ي','ئ':'ي','ؤ':'و','ة':'ه'};
function norm(t){if(!t)return '';t=String(t).normalize('NFKC').replace(DIAC,'').replace(/\u0640/g,'');
 t=[...t].map(c=>FORMS[c]||c).join('');return t.replace(/\s+/g,' ').trim().toLowerCase();}
const PUNCT=/[\u060c\u060d\u061b\u061e\u061f\u066a-\u066d\u06d4]/g;
function tokens(q){return q.replace(PUNCT,' ').split(/[^\p{L}\p{N}_\u0600-\u06FF]+/u).filter(Boolean);}
const SYNMAP={};for(const g of SYN){const n=g.map(norm);for(const w of n){(SYNMAP[w]=SYNMAP[w]||new Set());n.forEach(x=>SYNMAP[w].add(x));}}
function variants(tok){const b=norm(tok);const f=new Set([b]);if(b.startsWith('ال')&&b.length>4)f.add(b.slice(2));
 for(const x of [...f])if(SYNMAP[x])SYNMAP[x].forEach(y=>f.add(y));return [...f].filter(Boolean);}
const AR=/[\u0600-\u06FF]/;
async function shard(letter){if(!(letter in SHARDS)){const fn=META.shards[letter];
 SHARDS[letter]=fn?await (await fetch('index/'+fn)).json():{};}return SHARDS[letter];}
async function libsFor(seg){const t=await shard(seg[0]);const out=new Set(t[seg]||[]);
 if(seg.length>=3)for(const k in t)if(k.startsWith(seg))t[k].forEach(i=>out.add(i));return out;}
async function search(q,limit){const toks=tokens(q);const n=META.libs.length;const sc={},why={};
 const titles=META.libs.map(l=>norm(l.t));const byName={};META.libs.forEach((l,i)=>byName[l.n]=i);
 for(const tok of toks){const forms=variants(tok);const seg=new Set(),dom=new Set(),ttl=new Set();
  for(const f of forms){if(!AR.test(f)){if(f.length>=3)META.libs.forEach((l,i)=>{if(l.n.toLowerCase().includes(f))seg.add(i)});continue;}
   (await libsFor(f)).forEach(i=>seg.add(i));}
  for(const f of [...forms,tok.toLowerCase()])for(const nm of (DOMAIN[f]||[]))if(nm in byName)dom.add(byName[nm]);
  titles.forEach((t,i)=>{if(forms.some(f=>f.length>=3&&t.includes(f)))ttl.add(i)});
  const hit=new Set([...seg,...dom,...ttl]);if(!hit.size)continue;const rar=Math.log(1+n/hit.size);
  hit.forEach(i=>{sc[i]=(sc[i]||0)+rar*(dom.has(i)?3:ttl.has(i)?2:1);(why[i]=why[i]||[]).push(tok)});}
 for(const i in sc)sc[i]/=Math.sqrt(Math.log(3+META.libs[i].w));
 const cmp=(a,b)=>sc[b]-sc[a]||(META.libs[a].n<META.libs[b].n?-1:1);
 let ranked=Object.keys(sc).sort(cmp);
 if(WORDS){const groups=toks.map(variants);const pool=await Promise.all(ranked.slice(0,40).map(async i=>{
   let words=[];try{const r=await fetch('index/words/'+META.libs[i].n+'.txt');if(r.ok){const t=await r.text();words=t?t.split('\n'):[];}}catch(e){}
   let cover=0;for(const w of words){const segs=new Set(w.split(/[_\s]+/).map(norm));
    const c=groups.filter(g=>g.some(x=>segs.has(x))).length;if(c>cover)cover=c;}
   return [sc[i]+2*cover,i];}));
  pool.forEach(([s,i])=>{sc[i]=s});
  pool.sort((a,b)=>sc[b[1]]-sc[a[1]]||(META.libs[a[1]].n<META.libs[b[1]].n?-1:1));
  ranked=pool.map(x=>x[1]).concat(ranked.slice(40));}
 return ranked.slice(0,limit).map(i=>({lib:META.libs[i],why:why[i],score:sc[i]}));}
const out=document.getElementById('out');let timer=null;
function esc(s){return String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]))}
async function run(){const q=document.getElementById('q').value.trim();if(!q){out.innerHTML='';return;}
 if(!META)META=await (await fetch('index/meta.json')).json();
 const res=await search(q,15);
 out.innerHTML=res.length?res.map(r=>`<div class="r"><b>${esc(r.lib.n)}</b> <span class="dim">(${r.lib.w} كلمة، طابق: ${esc(r.why.join('، '))})</span><br>
 <code>عمار ثبت ${esc(r.lib.n)}</code> · <a href="https://github.com/AmmarBasha2011/apl-${esc(r.lib.n)}">الريبو</a></div>`).join(''):
 '<p class="dim">مفيش نتيجة. جرّب كلمة أبسط أو مرادف.</p>';}
document.getElementById('q').addEventListener('input',()=>{clearTimeout(timer);timer=setTimeout(run,150)});
const preset=new URLSearchParams(location.search).get('q');if(preset){document.getElementById('q').value=preset;run();}
</script></main></body></html>
'''


def build(index_dir, out_dir):
    index_dir, out_dir = Path(index_dir), Path(out_dir)
    meta = json.loads((index_dir / "meta.json").read_text(encoding="utf-8"))
    target = out_dir / "index"
    target.mkdir(parents=True, exist_ok=True)
    shutil.copy(index_dir / "meta.json", target / "meta.json")
    for fn in meta["shards"].values():
        shutil.copy(index_dir / fn, target / fn)
    words = index_dir / "words"
    has_words = words.is_dir()
    if has_words:  # the word re-rank reads one small file per candidate library
        shutil.copytree(words, target / "words", dirs_exist_ok=True)
    syn = [[arabic.normalize(w) for w in group] for group in wordsearch.SYNONYMS]
    page = (TEMPLATE.replace("__SYN__", json.dumps([list(g) for g in wordsearch.SYNONYMS], ensure_ascii=False))
            .replace("__DOMAIN__", json.dumps(wordsearch.DOMAIN, ensure_ascii=False))
            .replace("__WORDS__", "true" if has_words else "false")
            .replace("__LIBS__", str(len(meta["libs"]))))
    (out_dir / "index.html").write_text(page, encoding="utf-8")
    return len(syn), len(meta["libs"])


def main(argv):
    # كونسول ويندوز بترميز cp1252 بيرمي UnicodeEncodeError على أي طباعة عربي
    # ويوقف الأداة (بناء alpha.27 وقف كده). نفس الحل اللي باقي أدوات الريبو بتستخدمه.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    def opt(flag):
        return argv[argv.index(flag) + 1] if flag in argv and argv.index(flag) + 1 < len(argv) else None
    if not opt("--index") or not opt("--out"):
        print("الاستخدام: python tools/build_search_page.py --index <فهرس> --out <مجلد>", file=sys.stderr)
        return 2
    groups, libs = build(opt("--index"), opt("--out"))
    print(f"كتبت {opt('--out')}/index.html ({libs} مكتبة، {groups} مجموعة مرادفات)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
