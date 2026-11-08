from pathlib import Path
import subprocess,concurrent.futures,json,hashlib
SRC=Path('/Users/user/Downloads/вилея.dwg')
W=Path(__file__).parent
D=W/'converted'; D.mkdir(exist_ok=True)
def conv(p):
 out=D/(p.stem+'.dxf')
 with (D/(p.stem+'.log')).open('w') as f:
  r=subprocess.run(['dwg2dxf','-v0','-o',str(out),str(p)],stdout=f,stderr=f)
 return {'name':p.name,'code':r.returncode,'exists':out.exists()}
files=sorted(x for x in SRC.iterdir() if x.is_file())
inv=[{'name':p.name,'source':str(p),'kind':p.suffix.lower(),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in files]
(W/'source-files.json').write_text(json.dumps(inv,ensure_ascii=False,indent=2))
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
 results=list(ex.map(conv,[p for p in files if p.suffix.lower()=='.dwg']))
(W/'conversion.json').write_text(json.dumps(results,ensure_ascii=False,indent=2))
print('source files',len(files),'DWG',len(results),'converted',sum(r['exists'] for r in results),'return codes',sorted(set(r['code'] for r in results)))
