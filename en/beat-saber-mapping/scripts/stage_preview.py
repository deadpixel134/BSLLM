"""Preview selected beats from a stage_scene plan using only Python's standard library.
A rectified perspective sketch of the planned shapes and supplied masks. No game or XR required.
"""
import argparse
import math
from pathlib import Path
import sys
from xml.etree import ElementTree as ET

import stage_scene as sc
import stage_layout as sl


def ease(beat, start, peak, stop):
    if beat<=start or beat>=stop:
        return 0.
    t=(beat-start)/(peak-start) if beat<=peak else (stop-beat)/(stop-peak)
    return 1-(1-t)**3


def sketch(scene, beats):
    result=sc.plan(scene)
    if not beats or len(beats)>8 or any(not math.isfinite(t) or t<0 for t in beats):
        raise ValueError("Choose one to eight finite nonnegative beats")
    settings=scene.get("settings",{})
    eye=settings.get("eye",sl.preset()["eye_m"])
    limits=sl.box(settings.get("flat_view",settings.get("view",[-40,-25,40,25])))
    if max(map(abs,limits))>=89:
        raise ValueError("Choose a rectified view smaller than 89 degrees on each side")
    l,b,r,t=map(sl.slope,limits)
    factor=min(984/(r-l),600/(t-b))
    w,h=(r-l)*factor,(t-b)*factor
    width,height=math.ceil(w+40),math.ceil(h+70)
    doc=ET.Element("svg",xmlns="http://www.w3.org/2000/svg",width=str(width),height=str(height*len(beats)+36),
                   viewBox=f"0 0 {width} {height*len(beats)+36}")
    node=ET.SubElement
    node(doc,"title").text="Stage layout projection"
    node(doc,"rect",width="100%",height="100%",fill="#0a1019")
    def label(parent,x,y,s):
        node(parent,"text",x=str(x),y=str(y),fill="#d1deef",
             style="font-family:Malgun Gothic,Noto Sans KR,system-ui,sans-serif;font-size:15px").text=s
    colors={v["id"]:v.get("rgb",[.6,.7,.8]) for v in scene["cues"]}
    def coord(x,y):
        return (x-l)*factor,(t-y)*factor
    for i,beat in enumerate(beats):
        top=i*height
        label(doc,20,top+28,f"Beat {beat:g}")
        canvas=node(doc,"svg",x="20",y=str(top+43),width=str(w),height=str(h),overflow="hidden")
        node(canvas,"rect",width="100%",height="100%",fill="#101c2b")
        def rect(box,fill,stroke,opacity="1"):
            x,y=coord(box[0],box[3])
            node(canvas,"rect",x=f"{x:.2f}",y=f"{y:.2f}",width=f"{(box[2]-box[0])*factor:.2f}",
                 height=f"{(box[3]-box[1])*factor:.2f}",fill=fill,stroke=stroke,opacity=opacity)
        def mask(box,fill,stroke,opacity="1"):
            rect([sl.slope(v) for v in box],fill,stroke,opacity)
        def project(pt):
            x,y,z=pt
            return coord(x/z,(y-eye)/z)
        for p in sorted(result["placed"], key=lambda o:-o["plane_center_m"][2]):
            a,peak,end=p["beats"]
            strength=ease(beat,a,peak,end)
            if strength<=0:continue
            color="#"+"".join(f"{round(255*min(1,max(0,v))**.7):02x}" for v in colors[p["id"]])
            if p["shape"]=="guide":
                mask(p["reserve_deg"],"none",color)
            elif p["shape"]=="ray":
                root,tip=p["endpoints_m"]
                endpt=[x+(y-x)*strength for x,y in zip(root,tip)]
                ax,ay=project(root)
                bx,by=project(endpt)
                weight=p["width_m"]*strength*factor/2
                length=math.hypot(bx-ax,by-ay)
                if length<1e-8:continue
                ux,uy=(ay-by)/length,(bx-ax)/length
                polygon=[]
                for x,y,d in [(ax,ay,root[2]),(bx,by,endpt[2]),(bx,by,-endpt[2]),(ax,ay,-root[2])]:
                    polygon.append(f"{x+ux*weight/d:.2f},{y+uy*weight/d:.2f}")
                node(canvas,"polygon",points=" ".join(polygon),fill=color)
            else:
                u=(beat-a)/(end-a)
                x,y,z=p["plane_center_m"]
                if "path_m" in p:
                    x,y,z=[v+(q-v)*u for v,q in zip(*p["path_m"])]
                elif p["shape"]=="streak":
                    z+=(p["end_depth_m"]-z)*u
                for dx,dy,dw,dh in sc.strokes(p["shape"],*p["size_m"]):
                    halfw,halfh=dw*strength/2,dh*strength/2
                    rect([(x+dx-halfw)/z,(y-eye+dy-halfh)/z,
                          (x+dx+halfw)/z,(y-eye+dy+halfh)/z],color,"none")
        for window in scene.get("windows",[]):
            if not window["beats"][0]<=beat<window["beats"][1]:continue
            for mark in window.get("notes",[]):
                mask(mark,"#304867","#c3dbf7")
            for obstacle in window.get("block",[]):
                mask(obstacle,"#5d2e32","#fb9672",".82")
        for panel in settings.get("hud") or sl.preset()["fallback_hud_deg"]:
            mask(panel,"#c1c9d7","#edf3ff",".20")
    label(doc,20,height*len(beats)+11,"Blue  Notes     Gray  HUD     Orange  Obstacles     |     Layout only. Environment meshes and bloom omitted.")
    return ET.tostring(doc,encoding="utf-8",xml_declaration=True), result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene",type=Path)
    parser.add_argument("--beats",nargs="+",type=float,required=True)
    parser.add_argument("--out",type=Path,required=True)
    a=parser.parse_args()
    try:
        if a.out.suffix.lower()!=".svg":raise ValueError("Use a new .svg file")
        svg,plan=sketch(sc.read(a.scene),a.beats)
        if plan["rejected"]:
            raise ValueError("Resolve rejected cues in stage_scene first")
        with a.out.open("xb") as f:f.write(svg)
        print("Preview only. Check the plan for unknown depths and missing view data.")
    except (KeyError,ValueError,OSError,TypeError) as err:
        parser.error(str(err))


if __name__=="__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    main()
