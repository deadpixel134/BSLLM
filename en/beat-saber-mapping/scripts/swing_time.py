"""Read-only v3 hand-to-hand timing sheet. An optional matching BSOR v1 supplies observations."""
from __future__ import annotations

import argparse
from bisect import bisect_left, bisect_right
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import struct
import sys
from zipfile import BadZipFile

if __package__:
    from . import diagonal_context as dc
else:
    import diagonal_context as dc
from collections import Counter


def point(n, reach):
    """An illustrative stroke on the note plane, measured in grid cells."""
    x, y, d = n[1:]
    size = math.hypot(dc.DX[d], dc.DY[d])
    return x + reach * dc.DX[d] / size, y + reach * dc.DY[d] / size


def connector(a, b, gap):
    # The transfer is from the exit beyond A to the preparation side of B.
    # A nominal two-dimensional residual is neither a controller path nor free time.
    result = dict(centre_cells=round(math.dist(a[1:3], b[1:3]),3),
                  turn_deg=abs((dc.ANGLES[a[3]]-dc.ANGLES[b[3]])%360-180))
    for r in (0.5,1.0):
        exit_a, ready_b, exit_b = point(a,r), point(b,-r), point(b,r)
        length=math.dist(exit_a,ready_b)
        result[f"reach_{r:g}"] = dict(
            exit=[round(x,3) for x in exit_a], ready_next=[round(x,3) for x in ready_b],
            exit_next=[round(x,3) for x in exit_b], bridge_cells=round(length,3),
            bridge_per_sec=round(length*1000/gap,3))
    return result


def map_identity(path, bpm):
    """Reproduce the legacy Info plus ordered difficulty bytes used as the level identifier."""
    root=path.parent.resolve()
    raw=(root/"Info.dat").read_bytes()
    info=json.loads(raw.decode("utf-8-sig"))
    if info.get("_beatsPerMinute") != bpm or info.get("_songTimeOffset",0)!=0:
        raise ValueError("Replay comparison needs the actual base BPM and a zero song offset")
    matches=[]
    digest=hashlib.sha1(raw,usedforsecurity=False)
    for group in info["_difficultyBeatmapSets"]:
        for row in group["_difficultyBeatmaps"]:
            p=(root/row["_beatmapFilename"]).resolve()
            if not p.is_relative_to(root) or p.stat().st_size > 256*2**20:
                raise ValueError("Invalid sibling difficulty")
            with p.open("rb") as f:
                for chunk in iter(lambda:f.read(2**20),b""):
                    digest.update(chunk)
            if p==path.resolve():
                matches.append((group.get("_beatmapCharacteristicName","Standard"),row["_difficulty"]))
    if len(matches)!=1:
        raise ValueError("Need one matching difficulty in Info.dat")
    return (digest.hexdigest(),*matches[0])


def recording(path, identity, ticks):
    """Strict local alignment, no profile access or user labels in the output."""
    slots=defaultdict(list)
    for i,t in enumerate(ticks):
        if not t.placed:
            raise ValueError("Replay matching needs unambiguous grid notes")
        for h,x,y,d in t.blocks:
            slots[int((x-1)*1000+(y-1)*100+10*h+d)].append((t.ms/1000,i,h))
    if not slots:
        raise ValueError("Empty chart")
    # https://github.com/BeatLeader/BS-Open-Replay
    with path.open("rb") as f:
        def read(fmt):
            return struct.unpack(fmt,f.read(struct.calcsize(fmt)))

        def string():
            n,=read("<i")
            if not 0<=n<=16384:
                raise ValueError("Invalid BSOR header")
            return f.read(n)

        if read("<iBB")!=(0x442D3D69,1,0):
            raise ValueError("Expected a BSOR v1 replay")
        for _ in range(9):
            string()
        level=string().decode().lower().removeprefix("custom_level_")
        string()
        string()
        difficulty=string().decode()
        read("<i")
        mode=string().decode()
        string()
        mods=string()
        _,left,_,start,_,speed,section,count=read("<fBffffBi")
        if (level,mode,difficulty)!=identity:
            raise ValueError("Replay level, mode or difficulty differs")
        if left or start!=0 or speed not in (0,1) or mods not in (b"",b"NF"):
            raise ValueError("Use a standard-speed unmirrored take from the beginning")
        if section!=1 or not 2<=count<=1_000_000:
            raise ValueError("Invalid BSOR frame count")
        times,frames=[],[]
        for _ in range(count):
            v=read("<23f")
            if not math.isfinite(v[0]) or (times and times[-1]>v[0]):
                raise ValueError("Non-monotone tracking")
            if times and times[-1]==v[0]:
                times.pop()
                frames.pop()
            times.append(v[0])
            frames.append(v[2:5]+v[9:12]+v[16:19])
        section,count=read("<Bi")
        if section!=2 or not 1<=count<=500_000:
            raise ValueError("Invalid BSOR note count")
        events={}
        for _ in range(count):
            code,at,scheduled,kind=read("<iffi")
            if kind not in range(4) or not all(map(math.isfinite,(at,scheduled))):
                raise ValueError("Invalid note event")
            if kind==3:
                continue
            if kind in (0,1):
                read("<72s")
            entries=slots.get(code%10000,[])
            pos=bisect_left(entries,(scheduled-.005,))
            if (pos==len(entries) or entries[pos][0]>scheduled+.005 or
                    (pos+1<len(entries) and entries[pos+1][0]<=scheduled+.005)):
                raise ValueError("Replay time or note does not match the chart")
            _,i,h=entries[pos]
            if (i,h) in events:
                raise ValueError("Duplicate note event")
            events[i,h]=(kind,at)
        if read("<B")!=(3,) or not events:
            raise ValueError("Incomplete event data")
    return events,times,frames


def tracked_path(times,frames,h,lo,hi):
    """Controller relative to the head, in tracking axes. Skip gaps, never invent motion."""
    left=bisect_right(times,lo)-1
    right=bisect_left(times,hi)
    if not 0<hi-lo<=3 or left<0 or right>=len(times):
        return None
    offset=3+3*h
    for i in range(left,right+1):
        row=frames[i]
        if (i>left and times[i]-times[i-1]>.050) or not all(map(math.isfinite,row)):
            return None
        if not (.40<row[1]<2.60 and .04<row[offset+1]<3 and
                .04<math.dist(row[:3],row[offset:offset+3])<1.50):
            return None

    def sample(t):
        j=max(left+1,min(right,bisect_left(times,t)))
        k=(t-times[j-1])/(times[j]-times[j-1])
        a,b=frames[j-1],frames[j]
        v=[x+k*(y-x) for x,y in zip(a,b)]
        return tuple(v[offset+i]-v[i] for i in range(3)),v[0]

    steps=max(1,round((hi-lo)*90))
    points=[sample(lo+(hi-lo)*j/steps) for j in range(steps+1)]
    displacements=[math.dist(a[0],b[0]) for a,b in zip(points,points[1:])]
    if any(v>.30 for v in displacements):
        return None
    return dict(controller_travel_cm=round(100*sum(displacements),1),
                controller_chord_cm=round(100*math.dist(points[0][0],points[-1][0]),1),
                head_dx_cm=round(100*(points[-1][1]-points[0][1]),1))


def sheet(ticks,start=-math.inf,end=math.inf,hand=None,take=None):
    """One record per same-hand connection, anchored at its first beat."""
    if not start<end:
        raise ValueError("Expected start < end")
    gaps=getattr(ticks,"between",{})
    items=[]
    prior={}
    for j,t in enumerate(ticks):
        for h in sorted({v[0] for v in t.blocks}):
            if hand is not None and h!=hand:
                continue
            blocks=[v for v in t.blocks if v[0]==h]
            n=blocks[0] if len(blocks)==1 else None
            old=prior.get(h)
            prior[h]=(j,n)
            if old is None:
                continue
            i,a=old
            u=ticks[i]
            if not start<=u.beat<end:
                continue
            dt=t.ms-u.ms
            flags=set()
            other=[]
            for k in range(i,j+1):
                flags.update(ticks[k].flags)
                if k<j:
                    flags.update(gaps.get(k,()))
                for v in ticks[k].blocks:
                    if v[0]!=h:
                        other.append([round(ticks[k].ms-u.ms,2),
                                      dc.notation(v) if ticks[k].placed else "manual"])
            row=dict(hand="LR"[h],beat=u.beat,second=round(u.ms/1000,5),
                     cut=dc.notation(a) if a and u.placed else "manual",
                     next_beat=t.beat,next_cut=dc.notation(n) if n and t.placed else "manual",
                     chart_ms=round(dt,3),other_hand_ms=other,flags=sorted(flags))
            if not flags:
                row["plane"]=connector(a,n,dt)
            if take is not None:
                events,times,frames=take
                p,q=events.get((i,h)),events.get((j,h))
                row["events"]=[("good","bad","miss")[e[0]] if e else "unrecorded" for e in (p,q)]
                if p and q and p[0]==q[0]==0 and q[1]>p[1]:
                    row["hit_ms"]=round((q[1]-p[1])*1000,3)
                    row["motion"]=tracked_path(times,frames,h,p[1],q[1])
            items.append(row)
    return sorted(items,key=lambda r:(r["beat"],r["hand"]))


MOST=120                                          # rows shown at once. A whole song is about a megabyte


def summary(rows):
    """Counts and the tightest spots of a long range, so the reader can choose a short one."""
    out=[]
    for hand in "LR":
        mine=[r for r in rows if r["hand"]==hand]
        gaps=sorted(r["chart_ms"] for r in mine)
        if gaps:
            tight=sorted(mine,key=lambda r:r["chart_ms"])[:8]
            out.append(dict(hand=hand,rows=len(mine),chart_ms=dict(min=gaps[0],median=gaps[len(gaps)//2],max=gaps[-1]),
                            flags=dict(Counter(f for r in mine for f in r["flags"])),
                            tightest=[[r["beat"],r["cut"],r["next_cut"],r["chart_ms"]] for r in tight]))
    return dict(summary=True,rows=len(rows),hands=out,
                next=f"summary only, over {MOST} rows. Narrow the range with --start and --end, or print everything with --all")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path",type=Path)
    parser.add_argument("--member")
    parser.add_argument("--bpm",required=True,type=float)
    parser.add_argument("--start",type=float,default=-math.inf)
    parser.add_argument("--end",type=float,default=math.inf)
    parser.add_argument("--all",action="store_true",help="Print every row even for a long range")
    parser.add_argument("--hand",choices=["L","R"])
    parser.add_argument("--bsor",type=Path,help="Local v1 replay. Requires a .dat beside legacy Info.dat")
    args=parser.parse_args()
    try:
        if args.bsor and args.member:
            raise ValueError("For a replay use the installed .dat and Info.dat")
        dc.check_bpm(args.path,args.member,args.bpm)
        ticks=dc.timeline(dc.read_chart(args.path,args.member),args.bpm)
        take=recording(args.bsor,map_identity(args.path,args.bpm),ticks) if args.bsor else None
        rows=sheet(ticks,args.start,args.end,"LR".index(args.hand) if args.hand else None,take)
        rows=rows if args.all or len(rows)<=MOST else summary(rows)
        print(json.dumps(rows,ensure_ascii=False,allow_nan=False,indent=2))
    except (OSError,ValueError,KeyError,TypeError,OverflowError,AttributeError,BadZipFile,struct.error) as exc:
        parser.error(str(exc))


if __name__=="__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    main()
