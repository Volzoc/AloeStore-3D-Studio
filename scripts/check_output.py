"""Check GLB container, required mesh nodes, geometry metadata and optional render."""
import json,struct,sys
from pathlib import Path
from catalog import catalog

def check(root,key,render=False):
    m=catalog()[key]
    for name in ('phone.blend','phone.glb','model_info.json')+ (('preview.png',) if render else ()):
        p=root/name;assert p.is_file() and p.stat().st_size>0, f'Missing {p}'
    b=(root/'phone.glb').read_bytes();magic,version,size=struct.unpack_from('<4sII',b)
    assert magic==b'glTF' and version==2 and size==len(b)
    length,typ=struct.unpack_from('<I4s',b,12);assert typ==b'JSON' and length<=len(b)-20
    j=json.loads(b[20:20+length]);names={n.get('name') for n in j['nodes'] if 'mesh' in n}
    materials={m.get('name') for m in j.get('materials',[])};assert 'Vinyl_Cut_Edge' in materials, 'Missing physical cut edge material'
    expected={'Body_Aluminum','Vinyl_Back','Vinyl_Logo_Insert_0','Vinyl_Logo_Insert_1'}
    if m['plate']:expected|={'Camera_Plateau','Vinyl_Camera'}
    expected|={f'Camera_{i}_LensGlass' for i in range(1,len(m['cameras'])+1)}
    assert expected<=names,f'Missing mesh nodes {expected-names}'
    meta=json.loads((root/'model_info.json').read_text());assert meta['vinyl_thickness_mm']==.2 and meta['wrap_margin_mm']==10
    assert meta['slug']==key and meta['width_mm']==m['w'] and meta['height_mm']==m['h'] and meta['camera_gap_mm']==1.5
    if render:assert (root/'preview.png').read_bytes()[:8]==b'\x89PNG\r\n\x1a\n'
    print('PASS',key,'(structural, not visual)')
if __name__=='__main__':check(Path(sys.argv[1]),sys.argv[2],'--render' in sys.argv)
