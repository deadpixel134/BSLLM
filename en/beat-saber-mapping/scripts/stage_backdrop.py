"""List places where the game's own environment shows through or over a Vivify stage. Candidates only, never a verdict.

No game or headset is started. Unity 2021.3 draws the map's prefabs together with the built-in environment read from the game files.
  gap      background glow visible past the scenery
  overlay  a lit built-in tube floating over the scenery, or a beam crossing a closed place such as a tunnel
  body     a built-in building, column or spinning ring standing visibly inside the scenery
  lane     a lit built-in tube in the space the notes fly through
  note     a note of any difficulty with this stage that the scenery covers by more than half on its way to the player
The tool cannot know what the author meant. Decide each candidate with references/stage-focus.md. Do not edit a stage to reach zero.

python -B -X utf8 stage_backdrop.py MAP_FOLDER --out NEW_DIR [--intended "gap@80-95=light outside the window"]
Two vertical fields of view are checked, 60 and 100 degrees, in OUT/vfov60 and OUT/vfov100. A headset sees past the edges of a 60 degree picture.
candidates.png shows each candidate over the scenery it covers: pink gap, yellow light, violet building.
Pictures instead of the check, 1280x720 each and twelve to a sheet, at 60 degrees unless --vfov says otherwise:
  --look 12.5 30   those song seconds with the notes of --chart as boxes in the scene. Something in front of a note covers it.
  --lines FILE     one moment of every line in a lyrics/NAME.shown.json with its words underneath, to compare without typing them
Exit 0: the check ran, with or without candidates. Exit 3: all or part could not be judged. Exit 2: wrong arguments.
Rings are drawn at their starting angle, because events turn them later.
Not modelled: Noodle walls, Chroma geometry, lamps on rings, moving prefabs, animators, particles, screen effects.
Needs NumPy, SciPy, Pillow, Unity 2021.3 on Windows, and stage_backdrop_env.py run once per environment."""
import argparse,glob,itertools,json,os,re,subprocess,sys,time,collections
from pathlib import Path
from stage_environment import lookup as hit,removed,ring_sets,ring_state
HERE=Path(__file__).resolve().parent
CACHE=Path(os.environ.get('LOCALAPPDATA') or Path.home()/'.cache')/'beat-saber-mapping'
ap=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter);ap.add_argument('map');ap.add_argument('--out',required=True);ap.add_argument('--chart',help='default: the last difficulty in Info.dat');ap.add_argument('--hz',type=float,default=2);ap.add_argument('--eye',type=float,nargs=3,default=(0,1.6,0));ap.add_argument('--vfov',type=float,nargs='+',help='vertical fields of view in degrees, default 60 100, for pictures 60');ap.add_argument('--at',type=float,nargs='*',help='only check these seconds')
ap.add_argument('--look',type=float,nargs='+',metavar='SECOND',help='draw pictures of these song seconds instead');ap.add_argument('--lines',metavar='FILE',help='draw a picture of every caption line instead');ap.add_argument('--skip-notes',action='store_true',help=argparse.SUPPRESS)
ap.add_argument('--intended',action='append',default=[],metavar='NAME@FROM-TO=REASON',help='a place left as it is on purpose, one scene at a time, in song seconds');ap.add_argument('--unity',help='path of Unity.exe 2021.3')
a=ap.parse_args();F=Path(a.map);O=Path(a.out)
for stream in (sys.stdout,sys.stderr):
    if hasattr(stream,'reconfigure'):stream.reconfigure(encoding='utf-8',errors=stream.errors)
PICTURES='{name}  {n} pictures, sheets {sheets}\n  {out}\n  Only the scenery and notes of the map. No game environment, lights or bloom';MISSING='  unverified  not in the pictures:'
draw=bool(a.look or a.lines);REPORT='pictures.json' if draw else 'report.json';views=list(dict.fromkeys(a.vfov or ([60] if draw else [60,100])))
if draw and (a.at or a.intended or a.look and a.lines):ap.error('use --look or --lines alone')
if draw and any(O.glob('sheet-*.jpg')):ap.error('pictures are in this folder already, choose a new --out')
if any(not 10<=v<=150 for v in views):ap.error('--vfov takes 10 to 150 degrees')
if len(views)>1 and (F/'bundleWindows2021.vivify').is_file():                                  # one run per view, two editors at a time at most
    base=[sys.executable,'-B','-X','utf8',str(Path(__file__).resolve()),a.map,'--hz',str(a.hz),'--eye',*map(str,a.eye)]
    for k,v in(('--chart',a.chart),('--unity',a.unity)):base+=[k,v] if v else []
    for x in a.intended:base+=['--intended',x]
    for k,v in(('--at',a.at),('--look',a.look)):base+=[k,*map(str,v)] if v else []
    if a.lines:base+=['--lines',a.lines]
    O.mkdir(parents=True,exist_ok=True);runs=[(v,O/f'vfov{v:g}') for v in views];codes=[];parts=[]
    for i in range(0,len(runs),2):
        jobs=[(v,o,subprocess.Popen(base+['--out',str(o),'--vfov',str(v)]+(['--skip-notes'] if v!=views[0] else []),stdout=subprocess.PIPE,stderr=subprocess.STDOUT)) for v,o in runs[i:i+2]]
        for v,o,p in jobs:
            text=p.communicate()[0].decode('utf-8','replace');print(f'== vertical field of view {v:g}  {o}');print(text.rstrip());codes.append(p.returncode)
            try:parts.append(dict(vfov=v,folder=o.name,exit=p.returncode,state=json.loads((o/REPORT).read_text('utf-8'))['state']))
            except (OSError,ValueError,KeyError):parts.append(dict(vfov=v,folder=o.name,exit=p.returncode,state='not_judged'))
    (O/REPORT).write_text(json.dumps(dict(map=str(F),state='see_views',views=parts),ensure_ascii=False,indent=1),'utf-8')
    sys.exit(0 if not any(codes) else 2 if all(c==2 for c in codes) else 3)
a.vfov=views[0]
def bail(why):
    """Not judged is neither a pass nor a defect."""
    O.mkdir(parents=True,exist_ok=True);(O/REPORT).write_text(json.dumps(dict(map=str(F),state='not_judged',reason=why),ensure_ascii=False,indent=1),'utf-8');print('NOT JUDGED:',why,'\nThis is not a pass. Report it as unverified.');sys.exit(3)
if not (F/'Info.dat').is_file():ap.error('no Info.dat in '+str(F))
intended=[]
for x in a.intended:
    m=re.fullmatch(r'(.+?)@([\d.]+)-([\d.]+)=(.*\S.*)',x)
    if not m or float(m[2])>=float(m[3]):ap.error('--intended needs NAME@FROM-TO=REASON: '+x)
    intended.append((m[1],float(m[2]),float(m[3]),m[4].strip()))
try:
    import numpy as np
    from scipy import ndimage
    from PIL import Image,ImageDraw,ImageFont
    import stage_sight as sight
except ImportError as e:bail(f'{e.name} is missing')
info=json.loads((F/'Info.dat').read_text('utf-8-sig'))
if '_difficultyBeatmapSets' not in info:bail('only v2 Info.dat is supported')
if not (F/'bundleWindows2021.vivify').is_file():print('no Vivify bundle in this map, nothing to check');sys.exit(0)
O.mkdir(parents=True,exist_ok=True);maps=[(e['_beatmapFilename'],e) for x in info['_difficultyBeatmapSets'] for e in x['_difficultyBeatmaps']]
name=a.chart or maps[-1][0];d=json.loads((F/name).read_text('utf-8-sig'));cd=d.get('customData') or {};unknown=[]
if not str(d.get('version','')).startswith('3.'):bail('only v3 difficulties are supported')
steps=[(0,0.,60/info['_beatsPerMinute'])]         # beat, second, seconds per beat from there on
for e in sorted(d.get('bpmEvents') or [],key=lambda e:e.get('b',0)):
    b0,s0,q=steps[-1];steps.append((e.get('b',0),s0+(e.get('b',0)-b0)*q,60/e['m']))
def at(b,since=None):                              # since: an event from that beat keeps its tempo until it ends
    b0,s0,q=next((x for x in reversed(steps) if x[0]<=(b if since is None else since)),steps[0]);return s0+(b-b0)*q
environment=info['_environmentName'];ef=CACHE/'env'/(environment+'.json')
if not draw and not ef.exists():bail(f'no data for {environment}. Run stage_backdrop_env.py GAME_ROOT {environment} once')
def stage_data(c):return json.dumps([c.get('basicBeatmapEvents'),(c.get('customData') or {}).get('customEvents'),(c.get('customData') or {}).get('environment')],sort_keys=True)
others=[n for n,_ in maps if n!=name and (F/n).is_file() and stage_data(json.loads((F/n).read_text('utf-8-sig')))!=stage_data(d)]
E=dict(format=4,paths=[],tubes=[],meshes=[],events={}) if draw else json.loads(ef.read_text('utf-8'))   # pictures hold the map's own scenery only
if E.get('format') not in(3,4):bail(f'data for {environment} has an old format. Run stage_backdrop_env.py GAME_ROOT {environment} again')
# ---- which built-in objects are still there. Same id rules as Chroma: a disabled object takes its children with it
off,shifted,copied,lost=set(),set(),[],[]
for r in cd.get('environment',[]):
    if draw or 'id' not in r:continue
    gone=removed(r);found=[p for p in E['paths'] if hit(r,p)]
    if hit(r,'') is None:unknown.append('an id pattern Python cannot read: '+r['id'][:60])
    if gone:off.update(found)
    elif r.get('duplicate'):copied.append(r['id'])
    elif any(k in r for k in('position','localPosition','rotation','localRotation','scale','track')):shifted.update(found)
    if not found and gone and 'Ring' not in r['id'] and '(Clone)' not in r['id'].replace('\\',''):lost.append(r['id'])
def under(p,roots):return any(p==q or p.startswith(q+'.') for q in roots)
def alive(p):return not under(p,off)
def few(rows):rows=list(dict.fromkeys(x[-60:] for x in rows));return ', '.join(rows[:3])+(f' and {len(rows)-3} more' if len(rows)>3 else '')
moving=[x for x in E['tubes']+E['meshes'] if x['active'] and alive(x['path']) and under(x['path'],shifted)]
if moving:unknown.append('built-in objects the map moves are left out: '+few(re.sub(r'\[\d+\]','',x['path'].split(']Environment.')[-1]).split('.')[0] for x in moving))
if copied:unknown.append('copies of built-in objects are not drawn: '+few(copied))
if lost:unknown.append('the map switches off names this environment does not have: '+few(lost))
tubes=[t for t in E['tubes'] if t['active'] and t['id'] and alive(t['path']) and not under(t['path'],shifted) and t['width']>0];solids=[m for m in E['meshes'] if m['active'] and alive(m['path']) and not under(m['path'],shifted)]
def standing_rings(r):
    """All rings of one kind as one mesh, at the angle they start with."""
    M=np.array(r['matrix']);M=M if r['nested'] else np.r_[np.c_[np.eye(3),M[:3,3]],[[0,0,0,1]]];V,T,n=[],[],0
    for i in range(r['count']):
        w=np.radians(r['angle']+i*r['turn']);R=np.array([[np.cos(w),-np.sin(w),0,0],[np.sin(w),np.cos(w),0,0],[0,0,1,i*r['step']],[0,0,0,1]])
        for q in r['parts']:v=np.array(q['vertices']).reshape(-1,3);V.append((np.c_[v,np.ones(len(v))]@(M@R).T)[:,:3]);T+=[x+n for x in q['triangles']];n+=len(v)
    return dict(path=r['manager'],vertices=np.concatenate(V).ravel().tolist(),triangles=T)
rings,kept={} if draw else ring_state(d,environment),[];solid_rings={r['name'] for r in ring_sets(environment) if r['solid'] and not draw}
for r in E.get('rings',[]):
    n=r['manager'].rpartition(']')[2]
    if r['active'] and r['parts'] and rings.get(n)=='on':solids.append(standing_rings(r));kept.append(n)
flat_rings=sorted(n for n in solid_rings if rings[n]=='on' and n not in kept and 'rings' not in E)   # data from before the rings were stored: the name is all there is
if kept:unknown.append('spinning rings are drawn at their starting angle and without their lamps: '+few(kept))
if flat_rings:unknown.append('spinning rings are on, but this data has no shape for them: '+few(flat_rings))
if any(v=='unknown' for v in rings.values()):unknown.append('spinning rings the map moves are left out: '+few(n for n,v in rings.items() if v=='unknown'))
if any(v=='on' and n not in solid_rings for n,v in rings.items()):unknown.append('lit spinning rings are on and are not modelled: '+few(n for n,v in rings.items() if v=='on' and n not in solid_rings))
wired=collections.defaultdict(list)                # light number -> the events that drive it. Not simply number-1 in every environment
for k,i in E['events'].items():wired[i].append(int(k))
if any(t['id'] not in wired for t in tubes) and (d.get('basicBeatmapEvents') or d.get('lightColorEventBoxGroups')):unknown.append(f"{sum(t['id'] not in wired for t in tubes)} built-in lights of this environment are driven by light groups and are not modelled")
tubes=[t for t in tubes if t['id'] in wired]
if max(len(tubes),len(solids))>900:bail(f'too many objects in {environment}')
def ends(t,turn=0):
    M=np.array(t['matrix'])
    if turn:
        parent=np.array([M[0,3],M[1,3],M[2,3]]);c,s=np.cos(turn),np.sin(turn);R=np.eye(4);R[:3,:3]=[[c,0,s],[0,1,0],[-s,0,c]];K=np.eye(4);K[:3,3]=parent;B=np.eye(4);B[:3,3]=-parent;M=K@R@B@M
    L=t['length'];return [(M@[0,y,0,1])[:3] for y in(-t['center']*L,(1-t['center'])*L)]
# ---- light state per group
ev=sorted(d.get('basicBeatmapEvents',[]),key=lambda e:e['b']);lights=collections.defaultdict(list);turns=collections.defaultdict(list)
for e in ev:
    c=e.get('customData') or {}
    if any(e['et'] in q for q in wired.values()):
        k=c.get('color');v=e.get('i',0);power=e.get('f',1)*((k[3] if len(k)>3 else 1) if k else 1)
        if 'lightID' in c:unknown.append('lights addressed one by one (lightID) are treated as the whole group')
        lights[e['et']].append((at(e['b']),v>0 and power>.02,k,v in(3,7,11)))
    if e['et'] in {t['spin'] for t in tubes}:turns[e['et']].append((at(e['b']),e.get('i',0)))
if d.get('lightColorEventBoxGroups'):unknown.append('event box group lights')
unknown=[] if draw else list(dict.fromkeys(unknown))
def state(g,t):
    q=[x for x in lights[g] if x[0]<=t+1e-6]
    if not q:return None
    x=q[-1];return None if not x[1] or (x[3] and t-x[0]>1.5) else (x[2] or [1,1,1,1])
# ---- the map's own prefabs and material values
EASE={'easeLinear':lambda x:x,'easeStep':lambda x:float(x>=1),'easeInQuad':lambda x:x*x,'easeOutQuad':lambda x:1-(1-x)**2,'easeInOutQuad':lambda x:2*x*x if x<.5 else 1-(2-2*x)**2/2,'easeInCubic':lambda x:x**3,'easeOutCubic':lambda x:1-(1-x)**3,'easeInOutCubic':lambda x:4*x**3 if x<.5 else 1-(2-2*x)**3/2,'easeInSine':lambda x:1-np.cos(x*np.pi/2),'easeOutSine':lambda x:np.sin(x*np.pi/2),'easeInOutSine':lambda x:(1-np.cos(np.pi*x))/2,'easeInExpo':lambda x:0 if x<=0 else 2**(10*x-10),'easeOutExpo':lambda x:1 if x>=1 else 1-2**(-10*x)}
odd=set()
def points(v,p):
    if isinstance(v,str):v=cd.get('pointDefinitions',{}).get(v)
    if not isinstance(v,list):return [float(v)]
    if any(isinstance(x,str) and x.startswith('base') for q in v for x in(q if isinstance(q,list) else [q])):odd.add('values that follow the headset or the score keep the bundle value');return None
    if not isinstance(v[0],list):return [float(x) for x in v]
    K=[]
    for q in v:
        n=[x for x in q if not isinstance(x,str)];s=[x for x in q if isinstance(x,str) and x.startswith('ease')]
        if any(isinstance(x,str) and x.startswith('spline') for x in q):odd.add('spline points are read as straight lines')
        if s and s[0] not in EASE:odd.add(s[0]+' is read as linear')
        K.append((n[-1],n[:-1],EASE.get(s[0],EASE['easeLinear']) if s else EASE['easeLinear']))
    if p<=K[0][0]:return K[0][1]
    for x,y in zip(K,K[1:]):
        if p<y[0]:
            u=y[2]((p-x[0])/(y[0]-x[0]));return [m+(n-m)*u for m,n in zip(x[1],y[1])]
    return K[-1][1]
inst,life,props=[],[],[]
moved={e['d'].get('track') if isinstance(e['d'].get('track'),str) else None for e in cd.get('customEvents',[]) if e['t'] in('AnimateTrack','AssignTrackParent','AssignPathAnimation')}
for e in sorted(cd.get('customEvents',[]),key=lambda e:e['b']):
    t,q=at(e['b']),e['d']
    if e['t']=='InstantiatePrefab':
        inst.append(dict(id=q.get('id') or '',asset=q['asset'],p=q.get('localPosition',q.get('position',[0,0,0])),r=q.get('localRotation',q.get('rotation',[0,0,0])),s=q.get('scale',[1,1,1])));life.append([t,1e9])
        if q.get('track') in moved and q.get('track'):odd.add('a prefab moves with a track, drawn at its start place')
    elif e['t']=='DestroyObject':
        w=q['id'] if isinstance(q['id'],list) else [q['id']]
        for i,x in enumerate(inst):
            if x['id'] in w and life[i][1]>t:life[i][1]=t
    elif e['t'] in('SetMaterialProperty','SetGlobalProperty'):
        for p in q['properties']:
            if p.get('type') in('Float','Color','Vector','Keyword'):props.append((t,at(e['b']+q.get('duration',0),e['b'])-t,q.get('easing'),q.get('asset','') if e['t']=='SetMaterialProperty' else '',p))
    elif e['t'] in('AnimateTrack','AssignPathAnimation','AssignTrackParent'):pass
    else:odd.add(e['t']+' is not modelled')
def values(t):
    r={}
    for t0,n,ease,asset,p in props:
        if t0>t:break
        u=1 if n<=0 else min(1,(t-t0)/n);u=EASE.get(ease,EASE['easeLinear'])(u);v=points(p['value'],u)
        if v is not None:r[asset,p['id']]=dict(asset=asset,id=p['id'],type=p['type'],v=[float(x) for x in v])
    return list(r.values())
end=at(max([x['b'] for x in d['colorNotes']]+[0]))+3
for n,p,q,_ in intended:
    if p<=1 and q>=end-4:ap.error(f'{n}: give the scenes left open on purpose one by one, not the whole song')
if a.look:times=sorted(set(a.look))
elif a.lines:                                     # a line needs time to appear, longer words more of it, and leaves before the next one
    try:captions=[(at(float(q[0])),q[1]) for q in json.loads(Path(a.lines).read_text('utf-8-sig'))['lines']]
    except (OSError,ValueError,KeyError,IndexError,TypeError) as e:ap.error(f'--lines needs a lyrics/NAME.shown.json: {type(e).__name__}')
    times=[round(s+min(.62*(min([x for x,_ in captions if x>s]+[max(s+3,end)])-s),.8+.12*len(q or 'unknown')),2) for s,q in captions]
elif a.at:times=sorted(a.at)
else:
    grid=[k/a.hz for k in range(1,int(end*a.hz))];extra=[];shown={};times=[]
    for t in sorted({round(x[0]+.06,3) for g in lights for x in lights[g] if x[1] and x[0]<end}):   # each switch-on, but a strobe repeating the same lights once a second is enough
        on=frozenset(g for g in lights if state(g,t))
        if t-shown.get(on,-9)>=1:extra.append(t);shown[on]=t
    for t in sorted(grid+extra):
        if not times or t-times[-1]>.045:times.append(round(t,3))
frames,colours=[],[]
for t in times:
    st={g:state(g,t) for q in wired.values() for g in q};lit=[i for i,x in enumerate(tubes) if any(st[g] for g in wired[x['id']]) or (x['length']<40 and any(st.values()))];poses=[]   # short tubes stay faintly visible while any other light is on (seen in game)
    for i in lit:
        if tubes[i]['spin'] is not None:
            q=[x for x in turns[tubes[i]['spin']] if x[0]<=t]
            if q and q[-1][1]:s=ends(tubes[i],np.radians(20*q[-1][1]*(t-q[-1][0]))*(-1 if tubes[i]['spin']==13 else 1));poses.append(dict(i=i,a=s[0].tolist(),b=s[1].tolist()))
    frames.append(dict(t=t,prefabs=[i for i,l in enumerate(life) if l[0]<=t<l[1]],lit=lit,props=values(t),poses=poses));colours.append({g:c for g,c in st.items() if c})
# ---- the notes on their way. Only their jump counts, before it they rush in from afar
def traffic(n,e):
    """Number, seconds to the hit, place, hand and cut of one difficulty's notes at every moment, and why some are missing."""
    c=json.loads((F/n).read_text('utf-8-sig'));c,own=sight.note_chart(c);rows=[[] for _ in times];T=np.array(times);clock=sight.Clock(info['_beatsPerMinute'],c.get('bpmEvents') or ())
    try:jump=sight.map_jump(info,e,c)
    except ValueError as x:return rows,f'{n}: {x}'
    first=sight._starts(c);step=0
    for key in('colorNotes','bombNotes'):
        for q in c.get(key) or ():
            step+=1
            if q['x'] not in range(4) or q['y'] not in range(3):own+=1;continue
            left=clock.second(q['b'])-T;k=np.flatnonzero((left>=0)&(left<=jump['halfSeconds']))
            if len(k):
                p=np.column_stack(np.broadcast_arrays(*sight._trajectory(left[k],jump,first[q['b'],q['x'],q['y']],(q['x'],q['y']))));hand=q.get('c',2);turn=decode(q).heading() if key=='colorNotes' else None
                for j,s,xyz in zip(k,left[k],p):rows[j].append((step,float(s),[round(float(v),3) for v in xyz],hand,999 if turn is None else turn))
    return rows,f'{n}: {own} notes move on their own or stand outside the grid' if own else None
from flow_review import decode
casts,last=[],-9
if not a.lines and not a.skip_notes:
    for n,e in maps:
        if (n==name if draw else n not in others and (F/n).is_file()):
            rows,lost=traffic(n,e);casts.append((n,rows))
            if lost:unknown.append('notes not looked at in '+lost)
for k,f in enumerate(frames):
    f['casts']=[]
    if draw or a.at or f['t']-last>=1/a.hz-.05:   # the extra moments are about lights
        last=f['t'];f['casts']=[dict(notes=[dict(p=p,turn=t,kind=c) for _,_,p,c,t in rows[k]]) for _,rows in casts]
def hands():
    """The two note colours the map sets, otherwise the ones of the game."""
    e=next(e for n,e in maps if n==name);s=info.get('_colorSchemes') or [];i=e.get('_beatmapColorSchemeIdx',-1);s=s[i] if type(i) is int and 0<=i<len(s) else {};s=(s.get('colorScheme') or {}) if s.get('useOverride') else {};u=e.get('_customData') or {}
    return [[float(q.get(v,0)) for v in 'rgb'] if isinstance(q,dict) else z for q,z in((s.get('saberAColor') or u.get('_colorLeft'),[.784,.078,.078]),(s.get('saberBColor') or u.get('_colorRight'),[.157,.557,.824]))]
stem='line' if a.lines else 'look';files=[O/(f'{stem}-{i:03}.jpg' if a.lines else f'{stem}-{t:07.2f}.jpg') for i,t in enumerate(times,1)] if draw else []
for f,p in zip(frames,files):f['file']=str(p.resolve()).replace('\\','/')
if len(files)>400:ap.error('at most 400 pictures at a time')
W,H=(1280,720) if draw else (480,270);job=dict(look=draw,left=hands()[0],right=hands()[1],bundle=str((F/'bundleWindows2021.vivify').resolve()).replace('\\','/'),output=str((O/'pixels.bin').resolve()).replace('\\','/'),width=W,height=H,vfov=a.vfov,eye=list(a.eye),
    solids=[dict(v=m['vertices'],t=m['triangles']) for m in solids],tubes=[dict(a=ends(t)[0].tolist(),b=ends(t)[1].tolist(),width=t['width']) for t in tubes],prefabs=inst,frames=frames)
(O/'job.json').write_text(json.dumps(job),'utf-8')
def editor():
    found=[a.unity] if a.unity else [os.environ['UNITY']] if os.environ.get('UNITY') else sorted(x for r in('C:/Program Files/Unity/Hub/Editor/','C:/Unity/','D:/Unity/','D:/Program Files/Unity/Hub/Editor/') for x in glob.glob(r+'2021.3.*/Editor/Unity.exe'))
    if not found or not Path(found[-1]).is_file():bail('Unity 2021.3 not found. Give --unity or the UNITY variable')
    return found[-1]
exe=editor()
if os.name!='nt':bail('Windows only')
import msvcrt
def slot():                                       # one project opens once, and at most two editors run at a time
    until=time.time()+900
    while time.time()<until:
        for n in(0,1):
            p=CACHE/f'unity{n}';p.mkdir(parents=True,exist_ok=True);h=open(p/'in-use','a+')
            try:h.seek(0);msvcrt.locking(h.fileno(),msvcrt.LK_NBLCK,1);return p,h
            except OSError:h.close()
        time.sleep(.5)
    bail('other checks kept Unity busy for over 15 minutes')
PROJECT,lock=slot()
def unity(method):
    log=O/f'{method}.log';log.unlink(missing_ok=True)
    try:r=subprocess.run([exe,'-batchmode','-quit','-force-d3d11','-projectPath',str(PROJECT),'-logFile',str(log.resolve()),'-executeMethod',method+'.Run'],env={**os.environ,'BACKDROP_JOB':str((O/'job.json').resolve())},timeout=900,creationflags=subprocess.CREATE_NO_WINDOW).returncode
    except subprocess.TimeoutExpired:r='timeout'
    if r or 'BACKDROP OK' not in log.read_text('utf-8',errors='replace'):(O/'pixels.bin').unlink(missing_ok=True);bail(f'Unity failed ({r}). See {log}')
(PROJECT/'Packages').mkdir(exist_ok=True)
if not (PROJECT/'Packages/manifest.json').exists():(PROJECT/'Packages/manifest.json').write_text(json.dumps(dict(dependencies={f'com.unity.modules.{m}':'1.0.0' for m in('animation','assetbundle','audio','imageconversion','jsonserialize','particlesystem','physics','ui')})),'utf-8')
(PROJECT/'Assets/Editor').mkdir(parents=True,exist_ok=True)
for n,to in(('stage_backdrop.cs','Assets/Editor/Backdrop.cs'),('stage_backdrop.shader','Assets/BackdropFlat.shader')):
    if not (PROJECT/to).exists() or (PROJECT/to).read_bytes()!=(HERE/n).read_bytes():(PROJECT/to).write_bytes((HERE/n).read_bytes())
if not (PROJECT/'linear').exists():unity('BackdropPrepare');(PROJECT/'linear').touch()
unity('Backdrop');lock.close()
if draw:
    def face(text,size):
        """A font with every letter of this text. A box in the label must not look like a letter the map lacks."""
        for n in('malgun.ttf','YuGothM.ttc','meiryo.ttc','msgothic.ttc','msyh.ttc','msjh.ttc','segoeui.ttf','LeelawUI.ttf','Nirmala.ttf'):
            try:f=ImageFont.truetype(n,size)
            except OSError:continue
            none=bytes(f.getmask('\U000f1234'))
            if all(bytes(f.getmask(c))!=none for c in text if not c.isspace()):return f,True
        return ImageFont.load_default(size),False
    foot=92 if a.lines else 26;sheets=[]
    for s in range(0,len(files),12):
        part=files[s:s+12];o=Image.new('RGB',(1920,(360+foot)*(-(-len(part)//3))),(20,20,20));pen=ImageDraw.Draw(o)
        for i,p in enumerate(part):
            x,y=i%3*640,i//3*(360+foot);o.paste(Image.open(p).resize((640,360),Image.LANCZOS),(x,y));n=s+i;head=f"{f'#{n+1}  ' if a.lines else ''}{int(times[n]//60)}:{times[n]%60:05.2f}";pen.text((x+6,y+362),head,fill='#ffd75e',font=face(head,17)[0])
            if a.lines:
                words=captions[n][1];words=words if isinstance(words,str) else '(null)';f,whole=face(words,21);rows=['']
                for c in words:
                    if f.getlength(rows[-1]+c)>628:rows.append('')
                    rows[-1]+=c
                pen.text((x+6,y+385),'\n'.join(rows[:2])+('' if whole else ' [?]'),fill='white' if whole else '#ff8080',font=f,spacing=4)
        sheets.append(f'sheet-{s//12+1}.jpg');o.save(O/sheets[-1],quality=90)
    unknown+=sorted(odd)+[x for x in (O/'pixels.bin.notes').read_text('utf-8').splitlines() if x]
    for n in('pixels.bin.notes','pixels.bin.seen','job.json'):(O/n).unlink(missing_ok=True)
    (O/REPORT).write_text(json.dumps(dict(map=str(F),state='pictures',chart=name,vfov=a.vfov,moments=[dict(file=p.name,second=t) for p,t in zip(files,times)],sheets=sheets,unknown=unknown),ensure_ascii=False,indent=1),'utf-8')
    print(PICTURES.format(name=name,n=len(files),sheets=', '.join(sheets),out=O))
    for u in unknown:print(MISSING,u)
    sys.exit(3 if unknown else 0)
LAYERS=np.dtype([('show','u1',(H,W)),('ids','<u2',(H,W)),('bare','<u2',(H,W)),('far','u1',(H,W)),('body','<u2',(H,W)),('alone','u1',(H,W)),('look','u1',(H,W,3))]);raw=np.memmap(O/'pixels.bin',LAYERS,'r')
def layer(k,n):return raw[k][n][::-1]
unknown+=sorted(odd)+[x for x in (O/'pixels.bin.notes').read_text('utf-8').splitlines() if x]
# ---- read the pictures
half=np.tan(np.radians(a.vfov/2));PX=2*half/H
def angle(x,y):return round(float(np.degrees(np.arctan((x-W/2)*PX))),1),round(float(np.degrees(np.arctan((H/2-y)*PX))),1)
def short(p):return re.sub(r'\[\d+\]','',p.split(']Environment.')[-1]).split('.')[0].split(' (')[0]
standing=[short(m['path']) if max(m['vertices'][1::3])>.36 else '' for m in solids]   # what never rises above ankle height is floor, not a building
standing=['' if n in('Floor','PlayersPlace') else n for n in standing];turning={short(r['manager']) for r in E.get('rings',[])};kinds=sorted(set(standing)-{''});number=np.array([0]+[kinds.index(n)+1 if n else 0 for n in standing])
def label(i):p=tubes[i]['path'].split(']Environment.')[-1];return re.sub(r'\[\d+\]','',p).split('.')[0].split(' (')[0]
def extent(n):
    q=np.concatenate([np.array(m['vertices']).reshape(-1,3) for m,s in zip(solids,standing) if s==n]);return dict(xM=[round(float(q[:,0].min()),1),round(float(q[:,0].max()),1)],topM=round(float(q[:,1].max()),1),zM=[round(float(q[:,2].min())),round(float(q[:,2].max()))])
def why(n,t):return next((r for x,p,q,r in intended if n==x and p<=t<=q),None)
gaps,over,opened,outdoor=[],[],[],collections.Counter()
SKY=65                                            # 130 m: what lies farther counts as sky or distant scenery
yy,xx=np.mgrid[0:H,0:W];up=(H/2-.5-yy)*PX;below=up<0;near=below&(a.eye[1]/np.maximum(-up,1e-6)<12)   # ground nearer than 12 m: the player's own platform and its usual gap
above=up>.02;beams=[max(map(abs,np.subtract(*ends(t))))>=40 for t in tubes];ground=[max(abs(q[1]) for q in ends(t))<.6 or (abs(ends(t)[0][1])<.6 and abs(np.subtract(*ends(t))[1])<.02*t['length']) for t in tubes]
deg=np.degrees(np.arctan(PX*(xx-W/2))),np.degrees(np.arctan(up));FRONT=(abs(deg[0])<4)&(deg[1]>-5)&(deg[1]<3.5)   # where notes come out, seen from the player. A place, not a verdict
MIN=26                                            # pixels: a hole about one degree across
for k,f in enumerate(frames):
    show,ids,bare,far,body,alone=(layer(k,n) for n in LAYERS.names[:6])
    t=f['t'];hole=(show>127)&~near;share=float(((alone>127)&~near).mean())   # what the map itself leaves open; the game's own buildings do not count as scenery
    if not f['prefabs'] or share>.35:opened.append(t)
    else:
        lab,n=ndimage.label(hole,np.ones((3,3)));best=[]
        for j in range(1,n+1):
            m=lab==j;s=int(m.sum())
            if s>=MIN:y,x=np.nonzero(m);best.append((s,angle(x.mean(),y.mean()),(int(x.min()),int(y.min()),int(x.max()),int(y.max()))))
        if best:gaps.append(dict(k=k,t=t,pixels=sum(b[0] for b in best),parts=sorted(best,reverse=True)[:4],lit=bool(colours[k])))
        who=np.where(near,0,number[body]);sizes=np.bincount(who.ravel(),minlength=len(kinds)+1);seen=np.bincount(ids.ravel(),minlength=len(tubes)+1)
        for j,n in enumerate(kinds,1):
            m=who==j;s=int(sizes[j])
            if s>=60:y,x=np.nonzero(m);over.append(dict(k=k,t=t,name=n+' (body)',pixels=s,front=bool((m&FRONT).sum()*2>=s),cut=False,where=angle(x.mean(),y.mean()),approx=n in turning,box=(int(x.min()),int(y.min()),int(x.max()),int(y.max()))))
        closed=float(((far>=SKY)&above&~hole).sum()/above.sum())<.1
        for i in f['lit']:
            if ground[i]:continue
            if beams[i] and not closed:outdoor[label(i)]+=1;continue
            if seen[i+1]<8:continue
            see=ids==i+1;on=int((see&~hole&~near).sum())
            if on>=8:
                y,x=np.nonzero(see&~hole&~near);over.append(dict(k=k,t=t,name=label(i),pixels=on,front=bool((see&~hole&~near&FRONT).sum()*2>=on),cut=int(((bare==i+1)&~near).sum())-int((see&~near).sum())>on*.15,where=angle(x.mean(),y.mean()),approx=tubes[i]['spin'] is not None,box=(int(x.min()),int(y.min()),int(x.max()),int(y.max()))))
cover,watched,hidden=[],[set() for _ in casts],[set() for _ in casts]
for k,rows in itertools.groupby([tuple(map(int,x.split())) for x in (O/'pixels.bin.seen').read_text('utf-8').splitlines()],lambda x:x[0]):
    gone=[]
    for _,q,i,size,clear in rows:
        n,left,p,_,_=casts[q][1][k][i]
        if size<8:continue                         # behind a nearer note, or too far to tell
        watched[q].add(n)
        if clear*2<size:hidden[q].add(n);gone.append((q,n,left,p))
    if gone:
        at_=[((q[3][0]-a.eye[0])/(q[3][2]-a.eye[2])/PX+W/2,H/2-(q[3][1]-a.eye[1])/(q[3][2]-a.eye[2])/PX,.235/(q[3][2]-a.eye[2])/PX) for q in gone]
        cover.append(dict(k=k,t=frames[k]['t'],name='note',notes=[(casts[q][0],n) for q,n,_,_ in gone],left=[x for _,_,x,_ in gone],where=angle(*np.mean(at_,axis=0)[:2]),boxes=[(int(x-r),int(y-r),int(x+r),int(y+r)) for x,y,r in at_]))
lane=[]
for i,t in enumerate(tubes):
    p,q=ends(t);s=np.linspace(0,1,4001)[:,None];c=p+(q-p)*s
    if ((abs(c[:,0])<1.4)&(c[:,1]>.3)&(c[:,1]<2.6)&(c[:,2]>1)&(c[:,2]<22)).any():lane.append(label(i))
def spans(rows,gap=1.3):
    r=[]
    for x in sorted(rows,key=lambda x:x['t']):
        if r and x['t']-r[-1][-1]['t']<=gap:r[-1].append(x)
        else:r.append([x])
    return r
clock=lambda t:f'{int(t//60)}:{t%60:04.1f}'
rep=dict(map=str(F),state='candidates_only',chart=name,environment=environment,moments=len(frames),candidates=[],intended=[],unlit=[],lane=sorted(set(lane)),rings=flat_rings,notCovered=round(len(opened)/max(1,len(frames)),3),unknown=unknown,otherStageData=others)
pics=[]
def put(rows,make,gap):
    for reason in dict.fromkeys(why(x.get('name','gap'),x['t']) for x in rows):
        for r in spans([x for x in rows if why(x.get('name','gap'),x['t'])==reason],gap):
            g,k,bx=make(r);g=dict(name=r[0].get('name','gap'),start=round(r[0]['t'],2),end=round(r[-1]['t'],2),**g)
            if reason:rep['intended'].append({**g,'reason':reason})
            elif g.get('lit') is False:rep['unlit'].append(g)
            else:rep['candidates'].append(g);pics.append((g['name'],clock(frames[k]['t']),k,bx))
def hole_row(r):b=max(r,key=lambda x:x['pixels']);return dict(screenPercent=round(100*b['pixels']/W/H,2),where=[p[1] for p in b['parts']],lit=any(x['lit'] for x in r)),b['k'],[p[2] for p in b['parts']]
def tube_row(r):
    by=collections.Counter()
    for x in r:by[x['k']]+=x['pixels']
    k=by.most_common(1)[0][0];bx=[x for x in r if x['k']==k];return dict(screenPercent=round(100*by[k]/W/H,2),where=[bx[0]['where']],inFrontWhereNotesComeOut=any(x['front'] for x in r),**(dict(size=extent(r[0]['name'][:-7])) if r[0]['name'].endswith(' (body)') else {}),throughScenery=any(x['cut'] for x in r),angleIsEstimate=bx[0]['approx']),k,[x['box'] for x in bx]
def note_row(r):
    b=max(r,key=lambda x:len(x['notes']));by=collections.Counter(c for c,_ in {q for x in r for q in x['notes']});left=[s for x in r for s in x['left']]
    return dict(notes=dict(by),secondsBeforeHit=[round(max(left),2),round(min(left),2)],where=[b['where']],inFrontWhereNotesComeOut=True,angleIsEstimate=False),b['k'],b['boxes']
put(cover,note_row,max(1.3,1.3/a.hz));rep['notes']={n:dict(looked=len(w),covered=len(h)) for (n,_),w,h in zip(casts,watched,hidden)}
put(gaps,hole_row,max(1.3,1.3/a.hz))
for n in sorted({x['name'] for x in over}):put([x for x in over if x['name']==n],tube_row,max(2.6,1.3/a.hz))
(O/'report.json').write_text(json.dumps(rep,ensure_ascii=False,indent=1),'utf-8')
if pics:
    pics=pics[:24];o=Image.new('RGB',(W*4,(H+16)*(-(-len(pics)//4))),(20,20,20));dr=ImageDraw.Draw(o)
    for i,(c,when,k,bx) in enumerate(pics):
        x,y=i%4*W,i//4*(H+16);im=np.array(layer(k,'look'));bo=number[layer(k,'body')];im[bo>0]=im[bo>0]//2+np.uint8([45,45,45])
        if c.endswith(' (body)'):w=bo==kinds.index(c[:-7])+1;im[w]=layer(k,'look')[w]//3+np.uint8([120,50,170])
        im[layer(k,'show')>127]=(255,0,200);im[layer(k,'ids')>0]=(255,220,60);o.paste(Image.fromarray(im),(x,y+16));dr.text((x+4,y+2),c+' '+when,fill='white')
        for b in bx:dr.rectangle([x+b[0]-3,y+13+b[1],x+b[2]+3,y+19+b[3]],outline=(0,255,120))
    o.save(O/'candidates.png')
del raw,show,ids,bare,far,body,alone
for n in('pixels.bin','pixels.bin.notes','pixels.bin.seen','job.json'):(O/n).unlink()
print(f"{name}  {environment}  {len(frames)} moments checked")
def line(g):
    if g['name']=='note':return f"covered notes  {clock(g['start'])}~{clock(g['end'])}  {', '.join(f'{n} {c}' for n,c in g['notes'].items())}  more than half hidden {g['secondsBeforeHit'][0]}~{g['secondsBeforeHit'][1]}s before the hit  angle right/up {g['where'][0]}"
    return f"{'empty background' if g['name']=='gap' else g['name']}  {clock(g['start'])}~{clock(g['end'])}  {g['screenPercent']}% of the screen  angle right/up {g['where'][0]}"+('  in front, where notes come out' if g.get('inFrontWhereNotesComeOut') else '')+(f"  size x {g['size']['xM'][0]}~{g['size']['xM'][1]}m, height {g['size']['topM']}m, z {g['size']['zM'][0]}~{g['size']['zM'][1]}m" if g.get('size') else '')
for n in dict.fromkeys(g['name'] for g in rep['candidates']):
    q=[g for g in rep['candidates'] if g['name']==n]
    for g in q[:4]:print('  candidate ',line(g),'' if n in('gap','note') else 'shows through the scenery' if g['throughScenery'] else 'shows over the scenery','(rotation is an estimate)' if g.get('angleIsEstimate') else '')
    if len(q)>4:print(f"  candidate  {dict(gap='empty background',note='covered notes').get(n,n)} {len(q)-4} more, last at {clock(q[-1]['start'])}. All are in report.json")
for n,q in rep['notes'].items():print(f"  notes  {n}: {q['looked']} looked at {'only at the given seconds' if a.at else f'every {1/a.hz:g}s'}, {q['covered']} more than half covered by the scenery")
if rep['lane']:print('  candidate  built-in light crosses the note lane',rep['lane'])
if flat_rings:print('  candidate  spinning rings that are on',flat_rings,'This data is from before their shapes were stored. Run stage_backdrop_env.py again to see them drawn')
for g in rep['intended']:print('  intended ',line(g),'reason:',g['reason'])
if rep['unlit']:print(f"  note  empty-background places while the lights are off: {len(rep['unlit'])}. No colour shows there, so they are not candidates")
if rep['notCovered']>.02:print(f"  unverified  {rep['notCovered']:.0%} of the moments not judged, the stage does not cover the screen there")
for u in unknown:print('  unverified ',u)
if others:print('  unverified  difficulties with another stage or lighting. Run them with --chart:',', '.join(others))
print('  Candidates are not defects. Fix only what meets the conditions in references/stage-focus.md. Zero is not the goal.' if rep['candidates'] or rep['lane'] or flat_rings else '  no candidates')
front=collections.Counter(g['name'] for g in rep['candidates'] if g.get('inFrontWhereNotesComeOut') and not g['angleIsEstimate'])   # seen and drawn, so not something to leave unverified
print(f"  undecided candidates in front: {sum(front.values())}"+(' ('+', '.join(f'{n} {c}' for n,c in front.items())+'). Fix them or give the reason with --intended' if front else ''))
sys.exit(3 if unknown or others or rep['notCovered']>.02 else 0)
