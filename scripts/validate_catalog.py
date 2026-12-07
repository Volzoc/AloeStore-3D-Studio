from catalog import catalog
import math
models=catalog();assert len(models)==49
for key,m in models.items():
    assert min(m['w'],m['h'],m['t'],m['r'])>0 and 1<=len(m['cameras'])<=3
    for x,y,r in m['cameras']+[(x,y,r) for _,x,y,r in m['sensors']]:
        assert 0<=x-r<x+r<=m['w'] and 0<=y-r<y+r<=m['h'],key
    if m['plate']:
        x,y,w,h,r=m['plate'];assert 0<=x<x+w<=m['w'] and 0<=y<y+h<=m['h'] and 0<r<=min(w,h)/2,key
    x,y,w,h=m['logo'];assert 0<x-w/2<x+w/2<m['w'] and 0<y-h/2<y+h/2<m['h'],key
print('PASS: 49 unique geometry profiles, basic bounds and camera counts. Dimensions not independently certified.')
