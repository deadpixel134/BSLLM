"""Create an original 18-second v3 Lightshow exercise in a new, isolated folder.
No install, network, gameplay, source map or personal index. Requires local FFmpeg.
"""
from __future__ import annotations
import argparse
import copy
import io
import json
import math
from pathlib import Path
import struct
import subprocess
import sys
import wave
import zlib
from stage_audit import audit, read
from stage_cues import Clock, Stage, require
from stage_lettering import lettering
from stage_media import binary

FILE="ExpertPlusLightshow.dat"


def layer():
    # The long answer at 10.5 continues across the tempo change at 12 s.
    s=Stage("twoShores",Clock(120,[{"b":24,"m":90}]))
    cool,amber=(.19,.53,.76),(1,.52,.16)
    for group,t,c,length in [(2,4,cool,.34),(3,5,amber,.42),(2,6,cool,.33),
                             (3,7,amber,.42),(0,8,cool,1.82),(4,10.5,amber,3.5),(0,14,cool,1.9)]:
        s.light(t,group,c,.44)
        s.light(t+length,group)
    for side in [-1,1]:
        t=4 if side<0 else 5
        tint=cool if side<0 else amber
        s.ribbon("echo"+str(side),(side*7,.1,17),(.06,3,.05),tint,
                 [(t,0),(t+.26,.93),(8,.5),(10,0)],roll=side*8,
                 offsets=[(t,0,0,0),(8,side*1.1,.32,0),(10,side*1.7,.14,0)])
        x=side*5.8
        s.shape("bank"+str(side),(x,1.35,26),(8,.08,.06),tint,
                [(8,0),(10.5,.42),(13.8,1),(16,0)],roll=side*3)
    # The text is a newly written cue, not transcribed lyrics.
    lettering(s,"word","빈 창",10.5,14.5,(.81,.86,.97),amber,1,elevation=18)
    return s


def source():
    ch={"version":"3.3.0","bpmEvents":[{"b":24,"m":90}],
        "useNormalEventsAsCompatibleEvents":True,"basicEventTypesWithKeywords":{"d":[]},
        "_fxEventsCollection":{"_fl":[],"_il":[]}}
    for k in ("colorNotes","bombNotes","sliders","burstSliders","obstacles","rotationEvents",
              "waypoints","basicBeatmapEvents","colorBoostBeatmapEvents","lightColorEventBoxGroups",
              "lightRotationEventBoxGroups","lightTranslationEventBoxGroups","vfxEventBoxGroups"):
        ch[k]=[]
    chart=dict(_difficulty="ExpertPlus",_difficultyRank=9,_beatmapFilename=FILE,
               _noteJumpMovementSpeed=14,_noteJumpStartBeatOffset=0)
    info=dict(_version="2.1.0",_songName="Two Shores",_songSubName="",_songAuthorName="Stage exercise",
              _levelAuthorName="Stage exercise",_beatsPerMinute=120,_songTimeOffset=0,
              _shuffle=0,_shufflePeriod=.5,_previewStartTime=4,_previewDuration=12,
              _songFilename="Shores.egg",_coverImageFilename="cover.png",
              _environmentName="DefaultEnvironment",_allDirectionsEnvironmentName="GlassDesertEnvironment",
              _difficultyBeatmapSets=[dict(_beatmapCharacteristicName="Lightshow",_difficultyBeatmaps=[chart])])
    return info,ch


def tone():
    rate=44100
    frames=[0.]*(18*rate)
    for start,length,pitch in [(4,.52,220),(5,.67,329.63),(6,.52,246.94),(7,.67,369.99),
       (8,2,196),(8.5,1.5,293.66),(10.5,3.85,220),(11,3.35,440),(12,2.35,329.63),
       (14,2.15,293.66),(14+2/3,1.74,146.83)]:
        a=round(start*rate)
        for j in range(round(length*rate)):
            t=j/rate
            gain=min(1,t/.012)*max(0,1-t/length)**1.2
            frames[a+j]+=.225*gain*(math.sin(math.tau*pitch*t)+.17*math.sin(2*math.tau*pitch*t))
    b=io.BytesIO()
    with wave.open(b,"wb") as stream:
        stream.setparams((1,2,rate,0,"NONE","not compressed"))
        stream.writeframes(b"".join(struct.pack("<h",round(32766*x)) for x in frames))
    return b.getvalue()


def cover():
    def chunk(key,data):
        return struct.pack(">I",len(data))+key+data+struct.pack(">I",zlib.crc32(key+data))
    raw=bytearray()
    for y in range(256):
        raw.append(0)
        for x in range(256):
            d=abs(y-134-abs(x-128)*.17)
            c=(42,148,206) if x<128 else (247,151,56)
            raw.extend(c if d<3 and abs(x-128)>12 else (10+y//18,18+y//16,32+y//14))
    return (b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",256,256,8,2,0,0,0))
            +chunk(b"IDAT",zlib.compress(raw,9))+chunk(b"IEND",b""))


def demo(folder,ffmpeg=None):
    root=Path(folder).resolve()
    require(not root.exists() and root.parent.is_dir(),"Choose a new folder under an existing project")
    require(not any(d.lower() in {"customlevels","customwiplevels","beat saber_data","customsongs"}
                    for d in root.parts),"Use a separate project folder")
    ffmpeg=ffmpeg or binary("ffmpeg") or "ffmpeg"
    data=subprocess.run([ffmpeg,"-hide_banner","-loglevel","error","-nostdin","-i","pipe:0",
                         "-c:a","libvorbis","-q:a","6","-f","ogg","pipe:1"],
                         input=tone(),stdout=subprocess.PIPE,check=True).stdout
    require(data.startswith(b"OggS"),"Expected Ogg Vorbis")
    info,ch=source()
    s=layer()
    after=copy.deepcopy(info)
    after["_difficultyBeatmapSets"][0]["_difficultyBeatmaps"][0]["_customData"]={"_requirements":s.requirements()}
    result=s.merge(ch)
    check=audit(ch,result,info,after,FILE,end=16)
    root.mkdir()
    for target,meta,chart in [("before",info,ch),("stage",after,result)]:
        out=root/target
        out.mkdir()
        for f,x in [("Info.dat",meta),(FILE,chart)]:
            (out/f).write_text(json.dumps(x,indent=2),encoding="utf-8")
    (root/"stage/Shores.egg").write_bytes(data)
    (root/"stage/cover.png").write_bytes(cover())
    assert audit(read(root/"before"/FILE),read(root/"stage"/FILE),read(root/"before/Info.dat"),
                 read(root/"stage/Info.dat"),FILE,end=16)==check
    return check


if __name__=="__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--ffmpeg")
    a=p.parse_args()
    try:
        print(json.dumps(demo(a.out,a.ffmpeg),indent=2))
    except (ValueError,OSError,subprocess.SubprocessError) as e:
        sys.exit(f"Exercise not generated: {e}")
