"""Read built-in environments out of the local game files: light tubes (place, size, light number), which event drives which light, solid meshes, and spinning rings.
Read-only. Extraction needs UnityPy and NumPy. Results go to the local cache, never into the skill or a map ZIP, so stage_backdrop.py needs no game files later.
python -B stage_backdrop_env.py GAME_ROOT BigMirrorEnvironment [more names]
python -B stage_backdrop_env.py GAME_ROOT --all        every environment that is not in the cache yet, three at a time
python -B stage_backdrop_env.py GAME_ROOT --list       names in this game version, and which are cached. Without UnityPy or NumPy, only local cache entries"""
import argparse,glob,json,os,subprocess,sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
FORMAT=4
OUT=Path(os.environ.get('LOCALAPPDATA') or Path.home()/'.cache')/'beat-saber-mapping/env'
ap=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter);ap.add_argument('game_root');ap.add_argument('names',nargs='*');ap.add_argument('--all',action='store_true');ap.add_argument('--list',action='store_true');a=ap.parse_args()
for stream in (sys.stdout,sys.stderr):
    if hasattr(stream,'reconfigure'):stream.reconfigure(encoding='utf-8',errors=stream.errors)
D=a.game_root+'/Beat Saber_Data/StreamingAssets/aa/StandaloneWindows64/'
def cached(n):
    try:
        data=json.loads((OUT/(n+'.json')).read_text('utf-8'))
        return isinstance(data,dict) and data.get('format')==FORMAT
    except (OSError,ValueError):return False
try:
    import numpy as np
    import UnityPy
    from UnityPy.helpers.MeshHelper import MeshHandler
except ImportError as e:
    if not a.list:sys.exit(f'{e.name} is missing. Install it in a separate virtual environment')
    for n in sorted(p.stem for p in OUT.glob('*.json')):print('cached ' if cached(n) else 'old format or damaged ',n)
    print(f'Only what was extracted before. Install {e.name} in a separate virtual environment to see every environment of this game or to extract more',file=sys.stderr);sys.exit()
def scenes(f):return [Path(k).stem for k in UnityPy.load(f).container.keys() if k.endswith('.unity')]
where={n:f for f in glob.glob(D+'*environment_scenes_all*') for n in scenes(f)}                # the scene name is the environment name, the file name is not
where={n:f for n,f in where.items() if n not in('MultiplayerEnvironment','TutorialEnvironment')}
if not where:sys.exit('no environment bundles in this folder: '+D)
if a.list:
    for n in sorted(where):print('cached ' if cached(n) else 'missing',n)
    sys.exit()
names=[n for n in sorted(where) if not cached(n)] if a.all else a.names
bad=[n for n in names if n not in where]
if bad:sys.exit('not in this game version: '+', '.join(bad))
if a.all or len(names)!=1:
    def one(n):
        r=subprocess.run([sys.executable,'-B','-X','utf8',__file__,a.game_root,n],capture_output=True,text=True,encoding='utf-8',errors='replace');print((r.stdout.strip() or n+' failed: '+r.stderr.strip()[-300:]),flush=True);return r.returncode
    with ThreadPoolExecutor(3) as pool:codes=list(pool.map(one,names))
    sys.exit(1 if any(codes) else 0)
name=names[0]
env=UnityPy.load(where[name],*glob.glob(D+'sharedassets_assets_all*'),*glob.glob(D+'maincore_assets_all*'))
scene=[x for x in env.assets if 'sharedassets' not in x.name.lower() and any(o.type.name=='RenderSettings' for o in x.objects.values())]
if len(scene)>1:scene=[x for x in scene if x.name.lower().removeprefix('buildplayer-')==name.lower()] or [scene[scenes(where[name]).index(name)]]
S=scene[0];cab={x.name.lower():x for x in env.assets}
def find(p,home=S):
    """The object a pointer in file `home` names, and the file that object is in."""
    if not p['m_PathID']:return None,None
    a=home if p['m_FileID']==0 else cab.get(home.externals[p['m_FileID']-1].name.lower())
    return (a.objects.get(p['m_PathID']) if a else None),a
objs={i:o for i,o in S.objects.items()};tree={i:o.read_typetree() for i,o in objs.items() if o.type.name in('GameObject','Transform','RectTransform','MeshFilter','MeshRenderer','MonoBehaviour')}
def trs(t):
    x,y,z,w=(t['m_LocalRotation'][k] for k in'xyzw');n=(x*x+y*y+z*z+w*w)**.5 or 1;x,y,z,w=x/n,y/n,z/n,w/n
    R=np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
    M=np.eye(4);M[:3,:3]=R*[t['m_LocalScale'][k] for k in'xyz'];M[:3,3]=[t['m_LocalPosition'][k] for k in'xyz'];return M
T={i:t for i,t in tree.items() if objs[i].type.name in('Transform','RectTransform')};node={}
tops=[i for i,t in T.items() if not t['m_Father']['m_PathID']]
# Unity does not store the order of root objects here, so root indexes in the paths are placeholders
def walk(i,path,M,on,idx):
    t=T[i];g=tree[t['m_GameObject']['m_PathID']];p=f"{path}.[{idx}]{g['m_Name']}";W=M@trs(t);on=on and bool(g['m_IsActive']) if path!=name else True
    node[t['m_GameObject']['m_PathID']]=(p,W,on)
    for k,c in enumerate(t['m_Children']):walk(c['m_PathID'],p,W,on,k)
for k,i in enumerate(tops):walk(i,name,np.eye(4),True,k)
mb={i:t for i,t in tree.items() if objs[i].type.name=='MonoBehaviour'};group={}
for t in mb.values():
    if '_ID' in t and '_tubeBloomPrePassLight' in t:group[t['_tubeBloomPrePassLight']['m_PathID']]=t['_ID']
spin={};wires={t['_event']:t['_lightsID'] for t in mb.values() if '_event' in t and '_lightsID' in t}
if not wires:sys.exit(name+': light wiring not found')
for t in mb.values():
    if '_rotationVector' in t and '_transformL' in t:
        for k,e in(('_transformL','_eventL'),('_transformR','_eventR')):spin[t[k]['m_PathID']]=t[e]
for i,t in mb.items():
    if '_rotationVector' in t and '_rotationSpeedMultiplier' in t:spin[next(k for k,q in T.items() if q['m_GameObject']['m_PathID']==t['m_GameObject']['m_PathID'])]=t['_event']
spinpath={node[T[i]['m_GameObject']['m_PathID']][0]:e for i,e in spin.items()}
tubes=[]
for i,t in mb.items():
    if '_bakedGlowWidthScale' not in t:continue
    p,W,on=node[t['m_GameObject']['m_PathID']];rot=[e for q,e in spinpath.items() if p==q or p.startswith(q+'.')]
    tubes.append(dict(path=p,active=on,id=group.get(i),width=t['_width'],length=t['_length'],center=t['_center'],alpha=t['_colorAlphaMultiplier'],fog=t['_bloomFogIntensityMultiplier'],spin=rot[0] if rot else None,matrix=np.round(W,5).tolist()))
looks={}
def glow(ref,home=S):
    """Glow sprites, fog and the lamps' own meshes are light, not something that can stand in a scene."""
    k=home.name,ref['m_FileID'],ref['m_PathID']
    if k not in looks:
        looks[k]=False;o,home=find(ref,home)
        if o:
            sh,_=find(o.read_typetree()['m_Shader'],home)
            if sh:
                form=sh.read_typetree()['m_ParsedForm'];tag=dict(form['m_SubShaders'][0]['m_Tags']['tags']).get('QUEUE','');looks[k]=tag.startswith(('Transparent','Overlay')) or 'NeonLight' in form['m_Name'] or 'DepthOnly' in form['m_Name']
    return looks[k]
h=.5;SHAPES={10202:([[x,y,z] for x in(-h,h) for y in(-h,h) for z in(-h,h)],[0,1,3,0,3,2,4,5,7,4,7,6,0,1,5,0,5,4,2,3,7,2,7,6,0,2,6,0,6,4,1,3,7,1,7,5]),10209:([[-5,0,-5],[5,0,-5],[5,0,5],[-5,0,5]],[0,1,2,0,2,3]),10210:([[-h,-h,0],[h,-h,0],[h,h,0],[-h,h,0]],[0,1,2,0,2,3])}   # Unity's own cube, plane and quad are not stored in the game files
def shape(ref,home=S):
    """Name, vertices and triangles of a mesh. None when the files do not hold it."""
    o=find(ref,home)[0]
    if o:m=o.read();q=MeshHandler(m);q.process();return m.m_Name,np.array(q.m_Vertices,float)[:,:3],[int(x) for s in q.get_triangles() for t in s for x in t]
    if ref['m_FileID'] and 'default resources' in home.externals[ref['m_FileID']-1].name.lower() and ref['m_PathID'] in SHAPES:v,f=SHAPES[ref['m_PathID']];return 'built-in shape',np.array(v,float),f
def placed(v,M):return np.round((np.c_[v,np.ones(len(v))]@M.T)[:,:3],4).ravel().tolist()
meshes,lost=[],[]
flt={t['m_GameObject']['m_PathID']:t['m_Mesh'] for i,t in tree.items() if objs[i].type.name=='MeshFilter'}
for i,t in tree.items():
    if objs[i].type.name!='MeshRenderer':continue
    g=t['m_GameObject']['m_PathID'];p,W,on=node[g];leaf=p.rsplit(']',1)[1]
    if any(w in leaf for w in('BoxLight','BakedBloom','FakeGlow')):continue
    if t['m_Materials'] and all(glow(m) for m in t['m_Materials']):continue
    if g not in flt or not flt[g]['m_PathID']:continue                    # nothing to draw
    found=shape(flt[g])
    if not found:lost.append(p);continue
    meshes.append(dict(path=p,active=on and bool(t['m_Enabled']),mesh=found[0],vertices=placed(found[1],W),triangles=found[2]))
# Rings are spawned when the song starts. Each stands `step` metres behind the last, turned by `angle` plus `turn` per ring until an event turns it.
def ring(g,home,M,live,out,top=False):
    """Collect the opaque meshes and count the lamps of one ring prefab. The game sets the place and turn of its root, so only the size of the root counts."""
    g=g.read_typetree();kept={};lamp=False
    for c in g['m_Component']:
        c,h=find(c['component'],home)
        if not c:continue
        kind=c.type.name
        if kind in('Transform','RectTransform','MeshFilter','MeshRenderer'):kept[kind.replace('Rect','')]=c.read_typetree(),h
        elif kind=='MonoBehaviour':lamp|='_bakedGlowWidthScale' in c.read_typetree()
    t,home=kept['Transform'];M=M@(np.diag([*(t['m_LocalScale'][k] for k in'xyz'),1]) if top else trs(t));live=live and (top or bool(g['m_IsActive']));out['lamps']+=bool(live and lamp)
    if live and 'MeshRenderer' in kept and 'MeshFilter' in kept:
        r,h=kept['MeshRenderer'];look=[m for m in r['m_Materials'] if m['m_PathID']];f,q=kept['MeshFilter'];found=shape(f['m_Mesh'],q) if r['m_Enabled'] and look and not all(glow(m,h) for m in look) else None
        if found:out['parts'].append(dict(name=g['m_Name'],vertices=placed(found[1],M),triangles=found[2]))
    for c in t['m_Children']:
        c,h=find(c,home);g,h=find(c.read_typetree()['m_GameObject'],h);ring(g,h,M,live,out)
spawned,rings,start={},[],{t['m_GameObject']['m_PathID']:(t['_startupRotationAngle'],t['_startupRotationStep']) for t in mb.values() if '_startupRotationAngle' in t}
for t in mb.values():
    if '_trackLaneRingPrefab' not in t:continue
    at=t['m_GameObject']['m_PathID'];p,W,on=node[at];o,home=find(t['_trackLaneRingPrefab']);g,home=find(o.read_typetree()['m_GameObject'],home) if o else (None,None);spawned[p]=g.read_typetree()['m_Name'] if g else None
    if g:
        out=dict(lamps=0,parts=[]);ring(g,home,np.eye(4),True,out,True);rings.append(dict(manager=p,active=on,prefab=spawned[p],count=t['_ringCount'],step=t['_ringPositionStep'],angle=start.get(at,(0,0))[0],turn=start.get(at,(0,0))[1],nested=bool(t['_spawnAsChildren']),matrix=np.round(W,5).tolist(),**out))
grouped=sum(1 for t in tubes if t['id'] and t['id'] not in wires.values())
OUT.mkdir(parents=True,exist_ok=True);part=OUT/(name+'.part')
part.write_text(json.dumps(dict(format=FORMAT,environment=name,unity=S.unity_version,events=wires,groupedTubes=grouped,tubes=tubes,meshes=meshes,missingMeshes=lost,spawnedRings=spawned,rings=rings,paths=[p for p,_,_ in node.values()])),'utf-8');part.replace(OUT/(name+'.json'))
print(f"{name}  tubes {len(tubes)} (group lights {grouped})  meshes {len(meshes)}  unread meshes {len(lost)}  rings {', '.join(str(r['count'])+'×'+r['prefab']+('' if r['parts'] else ' (light only)') for r in rings) or 'none'}  wiring {wires}")
