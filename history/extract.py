from pathlib import Path
import subprocess,json,concurrent.futures
src=Path('/Users/user/Downloads/вилея.dwg'); out=Path('/Users/user/personal/house-vileya/extracted')
def run(p):
 dest=out/(p.stem+'.json')
 with (out/(p.stem+'.log')).open('w') as log:
  if not dest.exists(): subprocess.run(['dwgread','-v0','-O','JSON','-o',str(dest),str(p)],stderr=log,stdout=log)
 try:
  d=json.loads(dest.read_text()); texts=[]; refs=[]
  for obj in d.get('OBJECTS',[]):
   typ=obj.get('entity',obj.get('object',''))
   if typ in ('TEXT','MTEXT','ATTRIB','ATTDEF'):
    texts.append({'type':typ,'text':obj.get('text_value',obj.get('text',obj.get('default_value',''))),'point':obj.get('ins_pt',obj.get('insertion_pt'))})
   if typ=='BLOCK_HEADER' and obj.get('xref_pname'): refs.append(obj['xref_pname'])
  (out/(p.stem+'.texts.json')).write_text(json.dumps({'texts':texts,'refs':refs},ensure_ascii=False,indent=2))
  return p.name, texts, refs
 except Exception as e:return p.name,[],[str(e)]
files=sorted(src.glob('*.dwg'))
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool: results=list(pool.map(run,files))
(out/'all-texts.json').write_text(json.dumps(results,ensure_ascii=False,indent=2))
print('Files',len(results))
for name,texts,refs in results:
 vals=[t['text'] for t in texts if any(c.isalpha() for c in t['text'])]
 print(name, ':', ' | '.join(vals)[:1800])
