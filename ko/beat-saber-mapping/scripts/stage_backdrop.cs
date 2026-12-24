// Renders a map's Vivify prefabs together with the built-in environment read from the game files.
// For every sampled moment it stores, per pixel: how much of the game's own background still shows, and which built-in light tube is visible.
// It also puts the approaching notes into the scenery and counts how much of each one can still be seen.
// With "look" it only draws pictures: prefabs, walls, Chroma shapes, notes and what is left of the environment with its lit lights.
// A caption line is drawn three more times, without its letters and the letters alone over black and over white, to see whether they stand out.
using System;using System.IO;using System.Linq;using System.Collections.Generic;using UnityEditor;using UnityEngine;using UnityEngine.Rendering;using Object=UnityEngine.Object;
public static class BackdropPrepare { public static void Run(){PlayerSettings.colorSpace=ColorSpace.Linear;AssetDatabase.SaveAssets();EditorApplication.ExecuteMenuItem("File/Save Project");Debug.Log("BACKDROP OK prepare");} }
public static class Backdrop {
  [Serializable] public class M {public float[] v;public int[] t;}
  [Serializable] public class Tube {public float[] a,b;public float width;}
  [Serializable] public class Pose {public int i;public float[] a,b;}
  [Serializable] public class Prop {public string asset,id,type,name;public float[] v;}
  [Serializable] public class Inst {public string id,asset;public float[] p,r,s;}
  [Serializable] public class Note {public float[] p;public float turn;public int kind;}   // kind 0 left, 1 right, 2 bomb. turn: where the cut goes, 999 for a dot
  [Serializable] public class Cast {public Note[] notes;}                                  // the notes of one difficulty at one moment
  [Serializable] public class Move {public int i;public float[] p,q,s;}                    // a prefab that follows a track: place, turn, size
  [Serializable] public class Frame {public float t;public string file;public int[] prefabs,lit;public float[] glow;public Prop[] props;public Pose[] poses;public Move[] moves;public Cast[] casts;public int first,count;public bool words;public string ink;public int[] own;public int inked;}   // words: a caption line. Its letters are a material, whole prefabs or the first few shapes
  [Serializable] public class Job {public string bundle,output,shapes;public bool look;public int width,height;public float vfov;public float[] eye,left,right;public M[] solids;public Tube[] tubes;public Inst[] prefabs;public Frame[] frames;}
  class Piece {public GameObject g,arrow,dot;public Material body,ink;}
  const float HALF=.235f;                                                         // metres from the middle of a note to its side
  static Vector3 V(float[] a)=>new Vector3(a[0],a[1],a[2]);
  static Mesh Ribbon(Vector3 a,Vector3 b,float w,Vector3 eye,float px){            // always at least about two pixels wide, so a thin far tube is not lost
    const int N=160;var p=new Vector3[(N+1)*2];var t=new int[N*6];var d=b-a;float L=d.magnitude;var u=d/Mathf.Max(L,1e-5f);float near=Mathf.Clamp(Vector3.Dot(eye-a,u),0,L);
    for(int i=0;i<=N;i++){float k=(float)i/N*2-1;float s=k<0?near*(1-k*k):near+(L-near)*k*k;var q=a+u*s;var side=Vector3.Cross(q-eye,u);side=side.sqrMagnitude>1e-8f?side.normalized:Vector3.right;float h=Mathf.Max(w*.5f,(q-eye).magnitude*px);p[i*2]=q-side*h;p[i*2+1]=q+side*h;}
    for(int i=0;i<N;i++){int o=i*6,v=i*2;t[o]=v;t[o+1]=v+1;t[o+2]=v+2;t[o+3]=v+1;t[o+4]=v+3;t[o+5]=v+2;}
    var m=new Mesh();m.vertices=p;m.triangles=t;m.bounds=new Bounds(Vector3.zero,Vector3.one*4000);return m;}
  static Mesh Shape(int[] t,params Vector3[] v){var m=new Mesh();m.vertices=v.Select(p=>p*HALF).ToArray();m.triangles=t;m.RecalculateBounds();return m;}
  static Mesh Box()=>Shape(new[]{0,1,2,1,3,2,4,5,6,5,7,6,0,1,4,1,5,4,2,3,6,3,7,6,0,2,4,2,6,4,1,3,5,3,7,5},Enumerable.Range(0,8).Select(i=>new Vector3((i&1)*2-1,(i>>1&1)*2-1,(i>>2&1)*2-1)).ToArray());
  static Mesh Arrow()=>Shape(new[]{0,1,2,0,2,3},new Vector3(.75f,0,-1.04f),new Vector3(-.5f,.57f,-1.04f),new Vector3(-.22f,0,-1.04f),new Vector3(-.5f,-.57f,-1.04f));
  static Mesh Dot()=>Shape(Enumerable.Range(0,10).SelectMany(i=>new[]{0,i+1,i+2}).ToArray(),Enumerable.Range(0,12).Select(i=>new Vector3(Mathf.Cos(i*Mathf.PI/6)*.3f,Mathf.Sin(i*Mathf.PI/6)*.3f,-1.04f)).ToArray());
  public static void Run(){
    string jp=Environment.GetEnvironmentVariable("BACKDROP_JOB");var job=JsonUtility.FromJson<Job>(File.ReadAllText(jp));int W=job.width,H=job.height;
    if(QualitySettings.activeColorSpace!=ColorSpace.Linear)throw new InvalidDataException("Linear");
    AssetBundle bundle=null;if(!string.IsNullOrEmpty(job.bundle)&&!(bundle=AssetBundle.LoadFromFile(job.bundle)))throw new InvalidDataException("bundle");
    var names=new HashSet<string>(bundle?bundle.GetAllAssetNames():new string[0]);var mats=new Dictionary<string,Material>();var notes=new HashSet<string>();
    const int S=26,T=27,E=25,N=28;
    var made=new GameObject[job.prefabs.Length];
    for(int i=0;i<made.Length;i++){var q=job.prefabs[i];string k=q.asset.ToLowerInvariant();if(!names.Contains(k)){notes.Add("missing prefab "+q.asset);continue;}
      var g=Object.Instantiate(bundle.LoadAsset<GameObject>(k));g.transform.localPosition=V(q.p);g.transform.localRotation=Quaternion.Euler(V(q.r));g.transform.localScale=V(q.s);
      foreach(var x in g.GetComponentsInChildren<Transform>(true))x.gameObject.layer=S;if(g.GetComponentInChildren<Animator>(true)||g.GetComponentInChildren<Animation>(true))notes.Add("animator not played "+q.asset);if(g.GetComponentInChildren<ParticleSystem>(true))notes.Add("particles not played "+q.asset);
      g.SetActive(false);made[i]=g;}
    var flat=Shader.Find("Hidden/BackdropFlat");if(!flat)throw new InvalidDataException("flat shader");
    var standing=new List<MeshRenderer>();int body=0;foreach(var s in job.solids){var solid=new Material(flat){color=new Color32((byte)(body%30*8+8),(byte)(body++/30*8+8),230,255),renderQueue=2000};   // each built-in body has its own colour
      var m=new Mesh{indexFormat=IndexFormat.UInt32};var p=new Vector3[s.v.Length/3];for(int i=0;i<p.Length;i++)p[i]=new Vector3(s.v[i*3],s.v[i*3+1],s.v[i*3+2]);m.vertices=p;m.triangles=s.t;m.RecalculateBounds();var g=new GameObject("env"){layer=E};g.AddComponent<MeshFilter>().sharedMesh=m;var r=g.AddComponent<MeshRenderer>();r.sharedMaterial=solid;standing.Add(r);}
    var eye=V(job.eye);float px=Mathf.Tan(job.vfov*.5f*Mathf.Deg2Rad)*2/H*.95f;var tubes=new GameObject[job.tubes.Length];
    for(int i=0;i<tubes.Length;i++){var q=job.tubes[i];var g=new GameObject("tube"){layer=T};g.AddComponent<MeshFilter>().sharedMesh=Ribbon(V(q.a),V(q.b),q.width,eye,px);var m=new Material(flat){renderQueue=3500};m.color=new Color32((byte)(i%30*8+8),(byte)(i/30*8+8),250,255);g.AddComponent<MeshRenderer>().sharedMaterial=m;g.SetActive(false);tubes[i]=g;}
    var cam=new GameObject("cam").AddComponent<Camera>();cam.enabled=false;cam.transform.position=eye;cam.clearFlags=CameraClearFlags.SolidColor;cam.fieldOfView=job.vfov;cam.aspect=(float)W/H;cam.nearClipPlane=.1f;cam.farClipPlane=3000;cam.allowHDR=false;cam.allowMSAA=false;
    var rt=new RenderTexture(W,H,24,RenderTextureFormat.ARGB32,RenderTextureReadWrite.sRGB);rt.Create();var zt=new RenderTexture(W,H,32,RenderTextureFormat.Depth);zt.Create();var zf=new RenderTexture(W,H,0,RenderTextureFormat.RFloat);zf.Create();var zx=new Texture2D(W,H,TextureFormat.RFloat,false);cam.SetTargetBuffers(rt.colorBuffer,zt.depthBuffer);var tx=new Texture2D(W,H,TextureFormat.RGBA32,false);
    Color32[] Shot(int mask,Color c){cam.cullingMask=mask;cam.backgroundColor=c;cam.Render();RenderTexture.active=rt;tx.ReadPixels(new Rect(0,0,W,H),0,0);tx.Apply();return tx.GetPixels32();}
    int Id(Color32 c)=>c.b<246||c.b>254?-1:(int)Math.Round((c.r-8)/8.0)+30*(int)Math.Round((c.g-8)/8.0);
    int Body(Color32 c)=>c.b<226||c.b>234?-1:(int)Math.Round((c.r-8)/8.0)+30*(int)Math.Round((c.g-8)/8.0);
    byte[] Wide(ushort[] q){var o=new byte[q.Length*2];Buffer.BlockCopy(q,0,o,0,o.Length);return o;}
    void Depth(byte[] o){Graphics.Blit(zt,zf);RenderTexture.active=zf;zx.ReadPixels(new Rect(0,0,W,H),0,0);zx.Apply();var z=zx.GetPixelData<float>(0);float n=cam.nearClipPlane,r=cam.farClipPlane;for(int i=0;i<o.Length;i++){float e=n*r/(z[i]*(r-n)+n);o[i]=(byte)Mathf.Clamp(e*.5f,0,255);}}   // metres / 2
    var pieces=new List<Piece>();Mesh box=Box(),arrow=Arrow(),dot=Dot();
    GameObject Part(Mesh m,Material q,Transform up){var g=new GameObject("note"){layer=N};g.AddComponent<MeshFilter>().sharedMesh=m;g.AddComponent<MeshRenderer>().sharedMaterial=q;if(up)g.transform.SetParent(up,false);return g;}
    int Place(Cast c){int n=c==null||c.notes==null?0:c.notes.Length;                 // opaque, so the scenery decides by itself what stands in front of a note
      while(pieces.Count<n){var q=new Piece{body=new Material(flat){renderQueue=2000},ink=new Material(flat){renderQueue=2000}};q.g=Part(box,q.body,null);q.arrow=Part(arrow,q.ink,q.g.transform);q.dot=Part(dot,q.ink,q.g.transform);pieces.Add(q);}
      for(int i=0;i<pieces.Count;i++){var q=pieces[i];q.g.SetActive(i<n);if(i>=n)continue;var w=c.notes[i];bool cut=w.turn<900;q.g.transform.position=V(w.p);q.g.transform.rotation=Quaternion.Euler(0,0,cut?w.turn:0);q.arrow.SetActive(w.kind<2&&cut);q.dot.SetActive(w.kind<2&&!cut);}
      return n;}
    void Paint(int n,Func<int,Color> by){for(int i=0;i<n;i++)pieces[i].body.color=pieces[i].ink.color=by(i);}
    void Stage(Frame f){                                                          // the map's own prefabs and material values at this moment
      var on=new HashSet<int>(f.prefabs);for(int i=0;i<made.Length;i++)if(made[i])made[i].SetActive(on.Contains(i));
      if(f.moves!=null)foreach(var m in f.moves)if(made[m.i]){var x=made[m.i].transform;x.localPosition=V(m.p);x.localRotation=new Quaternion(m.q[0],m.q[1],m.q[2],m.q[3]);x.localScale=V(m.s);}
      foreach(var p in f.props){var c=new Vector4(p.v.Length>0?p.v[0]:0,p.v.Length>1?p.v[1]:0,p.v.Length>2?p.v[2]:0,p.v.Length>3?p.v[3]:0);
        Texture image=null;if(p.type=="Texture"){string n=p.name.ToLowerInvariant();if(names.Contains(n))image=bundle.LoadAsset<Texture>(n);if(!image){notes.Add("missing texture "+p.name);continue;}}
        if(string.IsNullOrEmpty(p.asset)){if(p.type=="Float")Shader.SetGlobalFloat(p.id,c.x);else if(p.type=="Color")Shader.SetGlobalColor(p.id,c);else if(p.type=="Vector")Shader.SetGlobalVector(p.id,c);else if(image)Shader.SetGlobalTexture(p.id,image);continue;}
        string k=p.asset.ToLowerInvariant();if(!mats.TryGetValue(k,out var m)){m=names.Contains(k)?bundle.LoadAsset<Material>(k):null;mats[k]=m;if(!m)notes.Add("missing material "+p.asset);}if(!m)continue;
        if(p.type=="Float")m.SetFloat(p.id,c.x);else if(p.type=="Color")m.SetColor(p.id,c);else if(p.type=="Vector")m.SetVector(p.id,c);else if(image)m.SetTexture(p.id,image);else if(p.type=="Keyword"){if(c.x>=1)m.EnableKeyword(p.id);else m.DisableKeyword(p.id);}}}
    HashSet<int> Beams(Frame f){                                                 // the built-in lights that are on, turned the way they are now
      foreach(var q in f.poses){var mf=tubes[q.i].GetComponent<MeshFilter>();Object.DestroyImmediate(mf.sharedMesh);mf.sharedMesh=Ribbon(V(q.a),V(q.b),job.tubes[q.i].width,eye,px);}
      var lit=new HashSet<int>(f.lit);for(int i=0;i<tubes.Length;i++)tubes[i].SetActive(lit.Contains(i));return lit;}
    var seenNotes=new List<string>();int number=-1;
    if(job.look){
      ShaderUtil.allowAsyncCompilation=false;const int B=24,R=17;                 // numbers of one shape: middle, three half axes, colour, type
      Material Painted(int queue,BlendMode from,BlendMode to,bool depth){var m=new Material(flat){renderQueue=queue};m.EnableKeyword("PAINT");m.SetFloat("_From",(float)from);m.SetFloat("_To",(float)to);m.SetFloat("_Depth",depth?1:0);return m;}
      var types=new[]{PrimitiveType.Cube,PrimitiveType.Sphere,PrimitiveType.Capsule,PrimitiveType.Cylinder,PrimitiveType.Plane,PrimitiveType.Quad}.Select(k=>{var g=GameObject.CreatePrimitive(k);var m=g.GetComponent<MeshFilter>().sharedMesh;var h=m.bounds.extents;
        var r=(m.vertices.Select(p=>new Vector3(h.x>1e-3f?p.x/h.x:0,h.y>1e-3f?p.y/h.y:0,h.z>1e-3f?p.z/h.z:0)).ToArray(),m.triangles);Object.DestroyImmediate(g);return r;}).ToList();types.Add((new[]{new Vector3(-1,-1,0),new Vector3(1,-1,0),new Vector3(0,1,0)},new[]{0,1,2}));
      var raw=File.ReadAllBytes(job.shapes);var all=new float[raw.Length/4];Buffer.BlockCopy(raw,0,all,0,raw.Length);Vector3 At(int o)=>new Vector3(all[o],all[o+1],all[o+2]);
      var grey=Painted(2000,BlendMode.One,BlendMode.Zero,true);grey.color=new Color(.15f,.15f,.18f);grey.SetFloat("_Shade",1);grey.SetFloat("_Haze",.03f);   // nearly black in the game, and lost in the distance
      foreach(var r in standing)r.sharedMaterial=grey;
      foreach(var g in tubes)g.GetComponent<MeshRenderer>().sharedMaterial=Painted(3500,BlendMode.One,BlendMode.One,false);
      var full=new Mesh{indexFormat=IndexFormat.UInt32};var clear=new Mesh{indexFormat=IndexFormat.UInt32};
      foreach(var (m,q) in new[]{(full,Painted(2000,BlendMode.One,BlendMode.Zero,true)),(clear,Painted(2990,BlendMode.SrcAlpha,BlendMode.OneMinusSrcAlpha,false))}){q.SetFloat("_Own",1);var g=new GameObject("shapes"){layer=B};g.AddComponent<MeshFilter>().sharedMesh=m;g.AddComponent<MeshRenderer>().sharedMaterial=q;}
      void Fill(Mesh m,IEnumerable<int> rows){var p=new List<Vector3>();var c=new List<Color>();var u=new List<Vector2>();var t=new List<int>();
        foreach(int i in rows){int o=i*R,k=Mathf.RoundToInt(all[o+16]),n=p.Count;var (v,s)=types[k%10];var ink=new Color(all[o+12],all[o+13],all[o+14]).linear;ink.a=all[o+15];Vector3 q=At(o),x=At(o+3),y=At(o+6),z=At(o+9);
          foreach(var w in v){p.Add(q+x*w.x+y*w.y+z*w.z);c.Add(ink);u.Add(new Vector2(k/10,0));}foreach(int j in s)t.Add(n+j);}
        m.Clear();m.SetVertices(p);m.SetColors(c);m.SetUVs(0,u);m.SetTriangles(t,0);m.bounds=new Bounds(Vector3.zero,Vector3.one*8000);}
      void Rows(int from,int count){var rows=Enumerable.Range(from,count).ToLookup(i=>all[i*R+15]>=.995f);Fill(full,rows[true]);Fill(clear,rows[false].OrderByDescending(i=>(At(i*R)-eye).sqrMagnitude));}
      const int L=23;var nothing=Painted(3000,BlendMode.Zero,BlendMode.One,false);var parts=made.Select(g=>g?g.GetComponentsInChildren<Renderer>(true):new Renderer[0]).ToArray();
      var picture=new Texture2D(W,H,TextureFormat.RGB24,false);void Save(int mask,Color back,string file){cam.cullingMask=mask;cam.backgroundColor=back;cam.Render();RenderTexture.active=rt;picture.ReadPixels(new Rect(0,0,W,H),0,0);picture.Apply();File.WriteAllBytes(file,ImageConversion.EncodeToJPG(picture,92));}
      void Letters(Frame f){
        string k=(f.ink??"").ToLowerInvariant();var ink=k!=""&&names.Contains(k)?bundle.LoadAsset<Material>(k):null;var whole=new HashSet<int>(f.own??new int[0]);var held=new List<(Renderer r,Material[] all,bool mine)>();
        for(int i=0;i<made.Length;i++)if(made[i]&&made[i].activeSelf)foreach(var r in parts[i])if(whole.Contains(i)||ink&&r.sharedMaterials.Contains(ink))held.Add((r,r.sharedMaterials,whole.Contains(i)));
        void Wear(bool letters,int layer){foreach(var (r,all,mine) in held){r.sharedMaterials=all.Select(m=>(mine||m==ink)==letters?m:nothing).ToArray();r.gameObject.layer=layer;}}
        Wear(false,S);Rows(f.first+f.inked,f.count-f.inked);Save(1<<S|1<<E|1<<T|1<<B,Color.black,f.file+".bare");
        Wear(true,L);Rows(f.first,f.inked);Save(1<<L|1<<B,Color.black,f.file+".dark");Save(1<<L|1<<B,Color.white,f.file+".light");
        foreach(var (r,all,_) in held){r.sharedMaterials=all;r.gameObject.layer=S;}}
      Color left=new Color(job.left[0],job.left[1],job.left[2]),right=new Color(job.right[0],job.right[1],job.right[2]);
      foreach(var f in job.frames){Stage(f);Beams(f);for(int i=0;i<f.lit.Length;i++)tubes[f.lit[i]].GetComponent<MeshRenderer>().sharedMaterial.color=new Color(f.glow[i*3],f.glow[i*3+1],f.glow[i*3+2])*.8f;
        Rows(f.first,f.count);
        var c=f.casts!=null&&f.casts.Length>0?f.casts[0]:null;int n=Place(c);Paint(n,i=>c.notes[i].kind==0?left:c.notes[i].kind==1?right:new Color(.12f,.12f,.12f));for(int i=0;i<n;i++)pieces[i].ink.color=Color.white;
        Save(1<<S|1<<N|1<<E|1<<T|1<<B,Color.black,f.file);if(f.words)Letters(f);}
    } else {
    byte[] look=new byte[W*H*3],far=new byte[W*H],show=new byte[W*H],open=new byte[W*H];ushort[] id=new ushort[W*H],bare=new ushort[W*H],bodies=new ushort[W*H];   // numbers need two bytes, some environments hold hundreds of parts
    using(var o=new BinaryWriter(File.Create(job.output)))foreach(var f in job.frames){
      number++;Stage(f);
      var lit=Beams(f);
      var a=Shot(1<<S|1<<E,new Color(1,0,1,0));Depth(far);var b=Shot(1<<S|1<<E,new Color(0,1,0,0));
      for(int i=0;i<a.Length;i++){int s=(a[i].r-b[i].r)+(b[i].g-a[i].g)+(a[i].b-b[i].b);show[i]=(byte)Mathf.Clamp(s/3,0,255);id[i]=bare[i]=0;int k=Body(a[i]);bodies[i]=(ushort)(k>=0&&k<job.solids.Length&&Body(b[i])==k?k+1:0);}
      var own=Shot(1<<S,new Color(1,0,1,0));var two=Shot(1<<S,new Color(0,1,0,0));for(int i=0;i<own.Length;i++)if(own[i].r==a[i].r&&own[i].g==a[i].g&&own[i].b==a[i].b)bodies[i]=0;   // the map's own colour happened to look like a number
      for(int i=0;i<own.Length;i++)open[i]=(byte)Mathf.Clamp(((own[i].r-two[i].r)+(two[i].g-own[i].g)+(own[i].b-two[i].b))/3,0,255);   // the map's scenery alone
      if(lit.Count>0){var c=Shot(1<<S|1<<E|1<<T,new Color(1,0,1,0));var d=Shot(1<<E|1<<T,Color.black);
        for(int i=0;i<c.Length;i++){int k=Id(c[i]);if(k>=0&&lit.Contains(k)&&(c[i].r!=a[i].r||c[i].g!=a[i].g||c[i].b!=a[i].b))id[i]=(ushort)(k+1);k=Id(d[i]);if(k>=0&&lit.Contains(k))bare[i]=(ushort)(k+1);}}
      o.Write(show);o.Write(Wide(id));o.Write(Wide(bare));o.Write(far);o.Write(Wide(bodies));o.Write(open);
      var seen=Shot(1<<S,Color.black);for(int i=0;i<seen.Length;i++){look[i*3]=seen[i].r;look[i*3+1]=seen[i].g;look[i*3+2]=seen[i].b;}o.Write(look);   // the scenery as it looks, for the picture only
      for(int q=0;f.casts!=null&&q<f.casts.Length;q++){int n=Place(f.casts[q]);if(n==0)continue;
        Paint(n,i=>new Color32((byte)(i%30*8+8),(byte)(i/30*8+8),250,255));var who=Shot(1<<N,Color.black);          // the notes alone: which one is at this pixel
        Paint(n,i=>Color.white);var light=Shot(1<<S|1<<N,Color.black);Paint(n,i=>Color.black);var dark=Shot(1<<S|1<<N,Color.black);   // a covered note looks the same in white and in black
        int[] size=new int[n],clear=new int[n];for(int i=0;i<who.Length;i++){int k=Id(who[i]);if(k<0||k>=n)continue;size[k]++;if(light[i].r-dark[i].r+light[i].g-dark[i].g+light[i].b-dark[i].b>=270)clear[k]++;}
        for(int k=0;k<n;k++)seenNotes.Add(number+" "+q+" "+k+" "+size[k]+" "+clear[k]);}
      Place(null);}
    }
    File.WriteAllLines(job.output+".seen",seenNotes.ToArray());
    File.WriteAllLines(job.output+".notes",notes.ToArray());cam.targetTexture=null;RenderTexture.active=null;if(bundle)bundle.Unload(true);Debug.Log("BACKDROP OK frames "+job.frames.Length);
  }
}
