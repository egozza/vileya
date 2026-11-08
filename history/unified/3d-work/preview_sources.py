import json
from pathlib import Path
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
from shapely.geometry import shape
P=Path('/Users/user/personal/house-vileya/unified/3d-work')
j=json.loads((P/'hatches.json').read_text());fig,axs=plt.subplots(1,3,figsize=(15,7))
for ax,n,handles in zip(axs,['17','20','28'],[['1A6'],['212','37F','666','755'],['148B']]):
 for r in j[n]:
  if r['handle'] not in handles:continue
  g=shape(r['geometry'])
  for q in ([g] if g.geom_type=='Polygon' else g.geoms):
   ax.fill(*q.exterior.xy,alpha=.4,label=r['handle'])
   for ring in q.interiors:ax.fill(*ring.xy,color='white')
 ax.set_aspect('equal');ax.invert_yaxis();ax.set_title(n);ax.legend()
fig.savefig(P/'source-hatch-preview.png',dpi=130)
