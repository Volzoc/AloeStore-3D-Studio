"""Blender 4.5+ / 5.x. AloeStore preview prototype, not a cutting template.
Run in Blender's Text Editor, or: blender -b -t 8 -P iphone17_pro_max.py -- --out ./output
All modelling coordinates are millimetres, converted to metres before export.
"""
import argparse, math, sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from catalog import catalog
import bpy
from mathutils import Vector, Matrix

GAP=1.5
SOURCE='https://developer.apple.com/accessories/dimensional-drawings/'
def configure(key):
    global W,H,T,RISE,GLASS_RISE,CAMERAS,SENSORS,LOGO,PLATE,BODY_RADIUS,MODEL
    MODEL=catalog()[key]; W,H,T=MODEL['w'],MODEL['h'],MODEL['t']; RISE,GLASS_RISE=MODEL['rise'],MODEL['glass']; CAMERAS=MODEL['cameras']; SENSORS=MODEL['sensors']; LOGO=MODEL['logo']; PLATE=MODEL['plate']; BODY_RADIUS=MODEL['r']
configure('iphone-17-pro-max')

def args():
    p=argparse.ArgumentParser();p.add_argument('--model',choices=list(catalog()),default='iphone-17-pro-max');p.add_argument('--out',default=None);p.add_argument('--image',default=None);p.add_argument('--render',action='store_true');p.add_argument('--samples',type=int,default=32);p.add_argument('--resolution-percent',type=int,default=70);p.add_argument('--logo-cutout',action='store_true');p.add_argument('--back-only',action='store_true');p.add_argument('--color',choices=['silver','blue','orange'],default='silver')
    return p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])

def xy(x,y): return x-W/2,H/2-y

def rr(box,inset=0,segments=24):
    x,y,w,h,r=box;w-=2*inset;h-=2*inset;r=max(.08,min(r-inset,w/2,h/2));cx,cy=xy(x+box[2]/2,y+box[3]/2)
    pts=[]
    for sx,sy,a in [(1,1,0),(-1,1,90),(-1,-1,180),(1,-1,270)]:
        for j in range(segments+1):
            ang=math.radians(a+90*j/segments);pts.append((cx+sx*(w/2-r)+r*math.cos(ang),cy+sy*(h/2-r)+r*math.sin(ang)))
    return pts

def material(name,rgba,metallic=0,roughness=.3,coat=0):
    m=bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=rgba
    bs=m.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=rgba;bs.inputs['Metallic'].default_value=metallic;bs.inputs['Roughness'].default_value=roughness;bs.inputs['Coat Weight'].default_value=coat
    return m

def mesh_obj(name,verts,faces,mat=None,smooth=False):
    mesh=bpy.data.meshes.new(name);mesh.from_pydata(verts,[],faces);mesh.update();o=bpy.data.objects.new(name,mesh);bpy.context.collection.objects.link(o)
    if mat:o.data.materials.append(mat)
    if smooth:
        for p in mesh.polygons:p.use_smooth=len(p.vertices)==4
    return o

def loft(name,loops,mat=None):
    n=len(loops[0]);verts=[v for loop in loops for v in loop];faces=[tuple(reversed(range(n)))];
    for k in range(len(loops)-1):
        for i in range(n):j=(i+1)%n;faces.append((k*n+i,k*n+j,(k+1)*n+j,(k+1)*n+i))
    faces.append(tuple(range((len(loops)-1)*n,len(loops)*n)))
    return mesh_obj(name,verts,faces,mat,True)

def slab(name,box,z0,z1,bevel,mat=None):
    # Profile uses continuous circular quarter rounds, not a sharp extrusion.
    bevel=min(bevel,(z1-z0)/2);profile=[]
    for i in range(9):
        a=math.pi/2*i/8;profile.append((z0+bevel*(1-math.cos(a)),bevel*(1-math.sin(a))))
    for i in range(9):
        a=math.pi/2*i/8;z=z1-bevel+bevel*math.sin(a);inset=bevel*(1-math.cos(a))
        if z>profile[-1][0]+1e-7:profile.append((z,inset))
    return loft(name,[[(x,y,z) for x,y in rr(box,d)] for z,d in profile],mat)

def cylinder(name,x,y,r,z0,z1,mat=None,bevel=.12):
    cx,cy=xy(x,y);b=min(bevel,(z1-z0)/2,r*.3);prof=[]
    for i in range(7):
        a=math.pi/2*i/6;prof.append((z0+b*(1-math.cos(a)),r-b*(1-math.sin(a))))
    for i in range(7):
        a=math.pi/2*i/6;z=z1-b+b*math.sin(a)
        if z>prof[-1][0]+1e-7:prof.append((z,r-b*(1-math.cos(a))))
    return loft(name,[[(cx+rad*math.cos(2*math.pi*i/96),cy+rad*math.sin(2*math.pi*i/96),z) for i in range(96)] for z,rad in prof],mat)

def active(o):
    bpy.ops.object.select_all(action='DESELECT');o.select_set(True);bpy.context.view_layer.objects.active=o

def difference(o,cutter):
    active(o);m=o.modifiers.new('Precision opening','BOOLEAN');m.operation='DIFFERENCE';m.solver='EXACT';m.object=cutter
    bpy.ops.object.modifier_apply(modifier=m.name);bpy.data.objects.remove(cutter,do_unlink=True)

def uv(o):
    layer=o.data.uv_layers.new(name='Shared rear artwork UV')
    for p in o.data.polygons:
        for i in p.loop_indices:
            v=o.data.vertices[o.data.loops[i].vertex_index].co;layer.data[i].uv=(v.x/W+.5,v.y/H+.5)

def bezier(start, curves):
    pts=[start];a=start
    for b,c,d in curves:
        for i in range(1,17):
            t=i/16;s=1-t;pts.append(tuple(s**3*a[k]+3*s*s*t*b[k]+3*s*t*t*c[k]+t**3*d[k] for k in (0,1)))
        a=d
    if pts[-1]==pts[0]:pts.pop()
    return pts

def logo_shapes():
    # Original hand-authored visual silhouette, separate leaf; exact size and centre
    # from drawing, not an official Apple vector or a validated cutting path.
    leaf=bezier((353,856),[((352,837),(370,817),(389,816)),((390,835),(375,857),(353,856))])
    body=bezier((420,876),[((401,855),(382,856),(366,862)),((358,866),(352,867),(344,863)),((321,853),(304,858),(291,877)),((274,901),(280,934),(296,961)),((306,979),(319,998),(333,992)),((349,985),(358,983),(373,990)),((390,998),(400,985),(411,967)),((417,958),(421,950),(425,946)),((402,936),(398,915),(403,899)),((406,889),(412,881),(420,876))])
    xs=[p[0] for a in [leaf,body] for p in a];ys=[p[1] for a in [leaf,body] for p in a];lo,hi=min(xs),max(xs);bottom,top=min(ys),max(ys);x,y,w,h=LOGO
    return [[xy(x+w*((a-lo)/(hi-lo)-.5),y+h*((b-bottom)/(top-bottom)-.5)) for a,b in shape] for shape in [body,leaf]]

def polygon_prism(name,pts,z0,z1,mat=None):
    # Triangulate concave logo caps using Blender's native polygon tessellator.
    from mathutils.geometry import tessellate_polygon
    area=sum(pts[i][0]*pts[(i+1)%len(pts)][1]-pts[(i+1)%len(pts)][0]*pts[i][1] for i in range(len(pts)))
    if area<0:pts=list(reversed(pts))
    vec=[Vector((x,y,0)) for x,y in pts];lookup={tuple(v):i for i,v in enumerate(vec)};tri=[tuple(v if isinstance(v,int) else lookup[tuple(v)] for v in t) for t in tessellate_polygon([vec])];tri=[t if (vec[t[1]]-vec[t[0]]).cross(vec[t[2]]-vec[t[0]]).z>0 else tuple(reversed(t)) for t in tri];n=len(pts)
    faces=[tuple(reversed(t)) for t in tri]+[tuple(i+n for i in t) for t in tri]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
    return mesh_obj(name,[(x,y,z) for z in (z0,z1) for x,y in pts],faces,mat)

def expanded(box,margin):
    x,y,w,h,r=box;return x-margin,y-margin,w+2*margin,h+2*margin,r+margin

def scale_to_m(o):
    o.data.transform(Matrix.Scale(.001,4));o.location*=.001

def studio(scene):
    def aim(obj,target=(0,0,.005)):obj.rotation_euler=(Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()
    for name,loc,power,size,color in [('Key',(-.18,.24,.36),8,.20,(1,.93,.85)),('Fill',(.24,.08,.22),5,.18,(.84,.92,1)),('Rim',(.03,-.21,.16),5,.13,(1,1,1))]:
        d=bpy.data.lights.new(name,'AREA');d.energy=power;d.shape='DISK';d.size=size;d.color=color;o=bpy.data.objects.new(name,d);scene.collection.objects.link(o);o.location=loc;aim(o)
    d=bpy.data.cameras.new('Rear studio');cam=bpy.data.objects.new('Rear studio',d);scene.collection.objects.link(cam);cam.location=(.10,-.075,.47);aim(cam);d.type='ORTHO';d.ortho_scale=.215;scene.camera=cam
    scene.world=bpy.data.worlds.new('Studio World') if scene.world is None else scene.world;scene.world.color=(.12,.12,.12);scene.render.engine='CYCLES';scene.cycles.samples=64;scene.cycles.device='CPU';scene.cycles.use_denoising=True;scene.render.resolution_x=1200;scene.render.resolution_y=1500;scene.render.resolution_percentage=100;scene.render.image_settings.file_format='PNG';scene.render.film_transparent=True
    try:scene.view_settings.view_transform='AgX'
    except:pass

def build(a,out):
    bpy.ops.wm.read_factory_settings(use_empty=True);scene=bpy.context.scene;scene.unit_settings.system='METRIC';scene.unit_settings.length_unit='MILLIMETERS'
    colors={'silver':((.63,.65,.66,1),(.77,.79,.80,1)),'blue':((.075,.12,.19,1),(.13,.19,.28,1)),'orange':((.78,.20,.045,1),(.87,.32,.085,1))};metal_col,back_col=colors[a.color]
    frame=material('Anodized aluminum',metal_col,.78,.32,.15);back=material('Rear satin panel',back_col,.17,.37,.19);glass=material('Front black glass',(.009,.013,.018,1),.25,.18,.45);ring=material('Camera ring',metal_col,.85,.24,.18);dark=material('Optical black',(.007,.009,.014,1),.5,.26);optic=material('Lens coated glass',(.012,.027,.055,1),.44,.14,.5);flash=material('Flash diffuser',(.95,.87,.66,1),0,.4);sensor=material('LiDAR dark glass',(.014,.018,.023,1),.3,.20);mark=material('Original logo',tuple(max(.01,v*.52) for v in back_col[:3])+(1,),.55,.28);vinyl=material('Vinyl_Artwork',(.13,.27,.46,1),0,.42,.12)
    if a.image:
        tex=vinyl.node_tree.nodes.new('ShaderNodeTexImage');tex.image=bpy.data.images.load(str(Path(a.image).resolve()));tex.image.pack();vinyl.node_tree.links.new(tex.outputs['Color'],vinyl.node_tree.nodes.get('Principled BSDF').inputs['Base Color'])
    slab('Body_Aluminum',(0,0,W,H,BODY_RADIUS),.12,T,1.20,frame)
    slab('Front_Glass',(1.15,1.15,W-2.3,H-2.3,BODY_RADIUS-1.15),0,.24,.12,glass)
    # Wide raised housings have a separate lower rear inset; other models use a continuous panel.
    rear_y=PLATE[1]+PLATE[3]+GAP+2 if PLATE and MODEL['style'].startswith('wide') else 1.25
    slab('Rear_Inset',(1.25,rear_y,W-2.5,H-rear_y-1.25,min(BODY_RADIUS-1.25,10)),T-.17,T+.015,.08,back)
    if MODEL['style'] in ('single5','single5s'):
        # Legacy metal and glass bands: approximate separation, not exact tooling.
        for yy in (1.6,H-15.6):slab('Legacy_Glass_Band',(1.6,yy,W-3.2,14,4),T+.016,T+.035,.005,back)
    if PLATE:
        loops=[]
        for i in range(17):
            t=i/16;ease=t*t*(3-2*t);z=T+RISE*t;box=expanded(PLATE,GAP*(1-ease));loops.append([(x,y,z) for x,y in rr(box)])
        loft('Camera_Plateau',loops,frame)
    z=T+RISE
    for idx,(x,y,r) in enumerate(CAMERAS,1):
        top=z+max(.15,GLASS_RISE)
        cylinder(f'Camera_{idx}_MetalRing',x,y,r,z-.03,top-.025,ring,min(.28,GLASS_RISE*.3))
        cylinder(f'Camera_{idx}_BlackBezel',x,y,r*.92,top-.07,top-.012,dark,.015)
        cylinder(f'Camera_{idx}_LensGlass',x,y,r*.83,top-.04,top,optic,.015)
        cylinder(f'Camera_{idx}_InnerOptics',x,y,r*.42,top-.013,top+.006,dark,.005)
    def on_plate(x,y):
        if not PLATE:return False
        px,py,pw,ph,pr=PLATE
        dx=abs(x-px-pw/2)-pw/2+pr;dy=abs(y-py-ph/2)-ph/2+pr
        return math.hypot(max(dx,0),max(dy,0))+min(max(dx,dy),0)<=pr
    for kind,x,y,r in SENSORS:
        sz=z if on_plate(x,y) else T
        cylinder(kind+'_'+str(x),x,y,r,sz-.03,sz+.04,flash if kind in ('flash','dualflash') else sensor,.02)
    # Side controls are representative, not certified coordinates.
    legacy=MODEL['style'] in ('single5','single5c','single5s')
    for name,side,y,length in [('Mute_Action',-1,H*.21,5),('VolumeUp',-1,H*.30,8),('VolumeDown',-1,H*.39,8),('Power',1,H*.34,12)]:
        if name=='Power' and legacy:
            slab(name,(W*.65,-.35,9,.65,.30),T*.25,T*.75,.20,frame);continue
        x=-.30 if side<0 else W-.30;slab(name,(x,y-length/2,.6,length,.3),T*.25,T*.75,.2,frame)
    for idx,shape in enumerate(logo_shapes()):polygon_prism(f'Original_Logo_{idx}',shape,T+.016,T+.03,mark)
    # Separate adhesive meshes. The 1.5 mm transition is bare at all times.
    v=slab('Vinyl_Back',(1.3,1.3,W-2.6,H-2.6,BODY_RADIUS-1.3),T+.035,T+.210,.018,vinyl)
    if PLATE:difference(v,slab('Camera_gap_cutter',expanded(PLATE,GAP),T-.5,T+.6,.001))
    if not PLATE:
        for x,y,r in CAMERAS:
            clearance=GAP if GLASS_RISE>.3 else .15
            difference(v,cylinder('Lens_cutter',x,y,r+clearance,T-.5,T+.6,None,.001))
    for _,x,y,r in SENSORS:
        if not on_plate(x,y):difference(v,cylinder('Rear_sensor_cutter',x,y,r+.15,T-.5,T+.6,None,.001))
    for i,shape in enumerate(logo_shapes()):
        difference(v,polygon_prism('Logo_cutter',shape,T-.5,T+.6));insert=polygon_prism(f'Vinyl_Logo_Insert_{i}',shape,T+.035,T+.210,vinyl);uv(insert);insert['purpose']='Toggle visibility to cover/uncover original logo';insert.hide_render=a.logo_cutout;insert.hide_set(a.logo_cutout)
    uv(v)
    if PLATE:
        p=slab('Vinyl_Camera',PLATE,z+.045,z+.220,.018,vinyl)
        for x,y,r in CAMERAS+[(x,y,r) for _,x,y,r in SENSORS if on_plate(x,y)]:difference(p,cylinder('Hardware_cutter',x,y,r+.15,z-.7,z+.8,None,.001))
        uv(p);p.hide_render=a.back_only;p.hide_set(a.back_only);p['purpose']='Toggle for rear-only wrapping'
    meshes=[o for o in scene.objects if o.type=='MESH'];
    for o in meshes:scale_to_m(o)
    scene['drawing']=SOURCE;scene['camera_gap_mm']=GAP;scene['warning']='Preview only; undimensioned plateau outline and radii estimated, not for cutting.'
    studio(scene);scene.cycles.samples=max(1,min(a.samples,128));scene.render.resolution_percentage=max(10,min(a.resolution_percent,100));out.mkdir(parents=True,exist_ok=True)
    # Save a complete editable scene. Export all visible phone meshes only.
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'phone.blend'))
    bpy.ops.object.select_all(action='DESELECT')
    for o in meshes:
        if not o.hide_get():o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(out/'phone.glb'),export_format='GLB',use_selection=True,export_apply=True,export_extras=True)
    if a.render:scene.render.filepath=str(out/'preview.png');bpy.ops.render.render(write_still=True)
    info={'model':MODEL['name'],'slug':MODEL['slug'],'source_status':MODEL['source_status'],'has_plate':bool(PLATE),'camera_count':len(CAMERAS),'width_mm':W,'height_mm':H,'body_mm':T,'plateau_rise_mm':RISE,'lens_rise_mm':GLASS_RISE,'camera_gap_mm':GAP,'logo_mm':LOGO,'plateau_estimate_mm':PLATE,'source':SOURCE,'logo_cutout':a.logo_cutout,'back_only':a.back_only,'color':a.color,'meshes':len(meshes),'status':'Preview geometry; not certified for production cutting.'};(out/'model_info.json').write_text(json.dumps(info,indent=2),encoding='utf-8')
    print('AloeStore: exported',out)

if __name__=='__main__':
    a=args();configure(a.model);out=Path(a.out).expanduser().resolve() if a.out else Path.home()/'AloeStore_3D'/a.model;build(a,out)
