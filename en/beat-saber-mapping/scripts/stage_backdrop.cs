// Renders a map's Vivify prefabs together with the built-in environment read from the game files.
// For every sampled moment it stores, per pixel: how much of the game's own background still shows, and which built-in light tube is visible.
using System;using System.IO;using System.Linq;using System.Collections.Generic;using UnityEditor;using UnityEngine;using UnityEngine.Rendering;using Object=UnityEngine.Object;
public static class BackdropPrepare { public static void Run(){PlayerSettings.colorSpace=ColorSpace.Linear;AssetDatabase.SaveAssets();EditorApplication.ExecuteMenuItem("File/Save Project");Debug.Log("BACKDROP OK prepare");} }
public static class Backdrop {
  [Serializable] public class M {public float[] v;public int[] t;}
  [Serializable] public class Tube {public float[] a,b;public float width;}
  [Serializable] public class Pose {public int i;public float[] a,b;}
  [Serializable] public class Prop {public string asset,id,type;public float[] v;}
  [Serializable] public class Inst {public string id,asset;public float[] p,r,s;}
  [Serializable] public class Frame {public float t;public int[] prefabs,lit;public Prop[] props;public Pose[] poses;}
  [Serializable] public class Job {public string bundle,output;public int width,height;public float vfov;public float[] eye;public M[] solids;public Tube[] tubes;public Inst[] prefabs;public Frame[] frames;}
  static Vector3 V(float[] a)=>new Vector3(a[0],a[1],a[2]);
  static Mesh Ribbon(Vector3 a,Vector3 b,float w,Vector3 eye,float px){            // always at least about two pixels wide, so a thin far tube is not lost
    const int N=160;var p=new Vector3[(N+1)*2];var t=new int[N*6];var d=b-a;float L=d.magnitude;var u=d/Mathf.Max(L,1e-5f);float near=Mathf.Clamp(Vector3.Dot(eye-a,u),0,L);
    for(int i=0;i<=N;i++){float k=(float)i/N*2-1;float s=k<0?near*(1-k*k):near+(L-near)*k*k;var q=a+u*s;var side=Vector3.Cross(q-eye,u);side=side.sqrMagnitude>1e-8f?side.normalized:Vector3.right;float h=Mathf.Max(w*.5f,(q-eye).magnitude*px);p[i*2]=q-side*h;p[i*2+1]=q+side*h;}
    for(int i=0;i<N;i++){int o=i*6,v=i*2;t[o]=v;t[o+1]=v+1;t[o+2]=v+2;t[o+3]=v+1;t[o+4]=v+3;t[o+5]=v+2;}
    var m=new Mesh();m.vertices=p;m.triangles=t;m.bounds=new Bounds(Vector3.zero,Vector3.one*4000);return m;}
  public static void Run(){
    string jp=Environment.GetEnvironmentVariable("BACKDROP_JOB");var job=JsonUtility.FromJson<Job>(File.ReadAllText(jp));int W=job.width,H=job.height;
    if(QualitySettings.activeColorSpace!=ColorSpace.Linear)throw new InvalidDataException("Linear");
    var bundle=AssetBundle.LoadFromFile(job.bundle);if(!bundle)throw new InvalidDataException("bundle");
    var names=new HashSet<string>(bundle.GetAllAssetNames());var mats=new Dictionary<string,Material>();var notes=new HashSet<string>();
    const int S=26,T=27,E=25;
    var made=new GameObject[job.prefabs.Length];
    for(int i=0;i<made.Length;i++){var q=job.prefabs[i];string k=q.asset.ToLowerInvariant();if(!names.Contains(k)){notes.Add("missing prefab "+q.asset);continue;}
      var g=Object.Instantiate(bundle.LoadAsset<GameObject>(k));g.transform.localPosition=V(q.p);g.transform.localRotation=Quaternion.Euler(V(q.r));g.transform.localScale=V(q.s);
      foreach(var x in g.GetComponentsInChildren<Transform>(true))x.gameObject.layer=S;if(g.GetComponentInChildren<Animator>(true)||g.GetComponentInChildren<Animation>(true))notes.Add("animator not played "+q.asset);if(g.GetComponentInChildren<ParticleSystem>(true))notes.Add("particles not played "+q.asset);
      g.SetActive(false);made[i]=g;}
    var flat=Shader.Find("Hidden/BackdropFlat");if(!flat)throw new InvalidDataException("flat shader");
    int body=0;foreach(var s in job.solids){var solid=new Material(flat){color=new Color32((byte)(body%30*8+8),(byte)(body++/30*8+8),230,255),renderQueue=2000};   // each built-in body has its own colour
      var m=new Mesh{indexFormat=IndexFormat.UInt32};var p=new Vector3[s.v.Length/3];for(int i=0;i<p.Length;i++)p[i]=new Vector3(s.v[i*3],s.v[i*3+1],s.v[i*3+2]);m.vertices=p;m.triangles=s.t;m.RecalculateBounds();var g=new GameObject("env"){layer=E};g.AddComponent<MeshFilter>().sharedMesh=m;g.AddComponent<MeshRenderer>().sharedMaterial=solid;}
    var eye=V(job.eye);float px=Mathf.Tan(job.vfov*.5f*Mathf.Deg2Rad)*2/H*.95f;var tubes=new GameObject[job.tubes.Length];
    for(int i=0;i<tubes.Length;i++){var q=job.tubes[i];var g=new GameObject("tube"){layer=T};g.AddComponent<MeshFilter>().sharedMesh=Ribbon(V(q.a),V(q.b),q.width,eye,px);var m=new Material(flat){renderQueue=3500};m.color=new Color32((byte)(i%30*8+8),(byte)(i/30*8+8),250,255);g.AddComponent<MeshRenderer>().sharedMaterial=m;g.SetActive(false);tubes[i]=g;}
    var cam=new GameObject("cam").AddComponent<Camera>();cam.enabled=false;cam.transform.position=eye;cam.clearFlags=CameraClearFlags.SolidColor;cam.fieldOfView=job.vfov;cam.aspect=(float)W/H;cam.nearClipPlane=.1f;cam.farClipPlane=3000;cam.allowHDR=false;cam.allowMSAA=false;
    var rt=new RenderTexture(W,H,24,RenderTextureFormat.ARGB32,RenderTextureReadWrite.sRGB);rt.Create();var zt=new RenderTexture(W,H,32,RenderTextureFormat.Depth);zt.Create();var zf=new RenderTexture(W,H,0,RenderTextureFormat.RFloat);zf.Create();var zx=new Texture2D(W,H,TextureFormat.RFloat,false);cam.SetTargetBuffers(rt.colorBuffer,zt.depthBuffer);var tx=new Texture2D(W,H,TextureFormat.RGBA32,false);
    Color32[] Shot(int mask,Color c){cam.cullingMask=mask;cam.backgroundColor=c;cam.Render();RenderTexture.active=rt;tx.ReadPixels(new Rect(0,0,W,H),0,0);tx.Apply();return tx.GetPixels32();}
    int Id(Color32 c)=>c.b<246||c.b>254?-1:(int)Math.Round((c.r-8)/8.0)+30*(int)Math.Round((c.g-8)/8.0);
    int Body(Color32 c)=>c.b<226||c.b>234?-1:(int)Math.Round((c.r-8)/8.0)+30*(int)Math.Round((c.g-8)/8.0);
    byte[] Wide(ushort[] q){var o=new byte[q.Length*2];Buffer.BlockCopy(q,0,o,0,o.Length);return o;}
    void Depth(byte[] o){Graphics.Blit(zt,zf);RenderTexture.active=zf;zx.ReadPixels(new Rect(0,0,W,H),0,0);zx.Apply();var z=zx.GetPixelData<float>(0);float n=cam.nearClipPlane,r=cam.farClipPlane;for(int i=0;i<o.Length;i++){float e=n*r/(z[i]*(r-n)+n);o[i]=(byte)Mathf.Clamp(e*.5f,0,255);}}   // metres / 2
    byte[] look=new byte[W*H*3],far=new byte[W*H],show=new byte[W*H],open=new byte[W*H];ushort[] id=new ushort[W*H],bare=new ushort[W*H],bodies=new ushort[W*H];   // numbers need two bytes, some environments hold hundreds of parts
    using(var o=new BinaryWriter(File.Create(job.output)))foreach(var f in job.frames){
      var on=new HashSet<int>(f.prefabs);for(int i=0;i<made.Length;i++)if(made[i])made[i].SetActive(on.Contains(i));
      foreach(var p in f.props){var c=new Vector4(p.v.Length>0?p.v[0]:0,p.v.Length>1?p.v[1]:0,p.v.Length>2?p.v[2]:0,p.v.Length>3?p.v[3]:0);
        if(string.IsNullOrEmpty(p.asset)){if(p.type=="Float")Shader.SetGlobalFloat(p.id,c.x);else if(p.type=="Color")Shader.SetGlobalColor(p.id,c);else if(p.type=="Vector")Shader.SetGlobalVector(p.id,c);continue;}
        string k=p.asset.ToLowerInvariant();if(!mats.TryGetValue(k,out var m)){m=names.Contains(k)?bundle.LoadAsset<Material>(k):null;mats[k]=m;if(!m)notes.Add("missing material "+p.asset);}if(!m)continue;
        if(p.type=="Float")m.SetFloat(p.id,c.x);else if(p.type=="Color")m.SetColor(p.id,c);else if(p.type=="Vector")m.SetVector(p.id,c);else if(p.type=="Keyword"){if(c.x>=1)m.EnableKeyword(p.id);else m.DisableKeyword(p.id);}}
      foreach(var q in f.poses){var mf=tubes[q.i].GetComponent<MeshFilter>();Object.DestroyImmediate(mf.sharedMesh);mf.sharedMesh=Ribbon(V(q.a),V(q.b),job.tubes[q.i].width,eye,px);}
      var lit=new HashSet<int>(f.lit);for(int i=0;i<tubes.Length;i++)tubes[i].SetActive(lit.Contains(i));
      var a=Shot(1<<S|1<<E,new Color(1,0,1,0));Depth(far);var b=Shot(1<<S|1<<E,new Color(0,1,0,0));
      for(int i=0;i<a.Length;i++){int s=(a[i].r-b[i].r)+(b[i].g-a[i].g)+(a[i].b-b[i].b);show[i]=(byte)Mathf.Clamp(s/3,0,255);id[i]=bare[i]=0;int k=Body(a[i]);bodies[i]=(ushort)(k>=0&&k<job.solids.Length&&Body(b[i])==k?k+1:0);}
      var own=Shot(1<<S,new Color(1,0,1,0));var two=Shot(1<<S,new Color(0,1,0,0));for(int i=0;i<own.Length;i++)if(own[i].r==a[i].r&&own[i].g==a[i].g&&own[i].b==a[i].b)bodies[i]=0;   // the map's own colour happened to look like a number
      for(int i=0;i<own.Length;i++)open[i]=(byte)Mathf.Clamp(((own[i].r-two[i].r)+(two[i].g-own[i].g)+(own[i].b-two[i].b))/3,0,255);   // the map's scenery alone
      if(lit.Count>0){var c=Shot(1<<S|1<<E|1<<T,new Color(1,0,1,0));var d=Shot(1<<E|1<<T,Color.black);
        for(int i=0;i<c.Length;i++){int k=Id(c[i]);if(k>=0&&lit.Contains(k)&&(c[i].r!=a[i].r||c[i].g!=a[i].g||c[i].b!=a[i].b))id[i]=(ushort)(k+1);k=Id(d[i]);if(k>=0&&lit.Contains(k))bare[i]=(ushort)(k+1);}}
      o.Write(show);o.Write(Wide(id));o.Write(Wide(bare));o.Write(far);o.Write(Wide(bodies));o.Write(open);
      var seen=Shot(1<<S,Color.black);for(int i=0;i<seen.Length;i++){look[i*3]=seen[i].r;look[i*3+1]=seen[i].g;look[i*3+2]=seen[i].b;}o.Write(look);}   // the scenery as it looks, for the picture only
    File.WriteAllLines(job.output+".notes",notes.ToArray());cam.targetTexture=null;RenderTexture.active=null;bundle.Unload(true);Debug.Log("BACKDROP OK frames "+job.frames.Length);
  }
}
