"""Offline, read-only alignment of a map audio file and a video containing its music.
All deltas are video seconds minus audio seconds. No wall-clock timestamps.
"""
from __future__ import annotations
import argparse
from math import floor
import json
from pathlib import Path
import subprocess
import sys
import numpy as np
from scipy import fft, ndimage, signal


if __package__:
    from .stage_media import binary
else:
    from stage_media import binary


def media(path, args):
    exe = binary("ffmpeg") or "ffmpeg"
    return subprocess.run([exe, "-nostdin", "-v","error","-protocol_whitelist","file,pipe",
                           "-threads","2","-i","pipe:0" if isinstance(path,bytes) else str(path),*args,"pipe:1"],check=True,
                          input=path if isinstance(path,bytes) else None,
                          stdout=subprocess.PIPE).stdout


def fingerprint(path):
    # Keep the original lead-in and timestamp gaps relative to media start. Rebuilding
    # PTS from sample count alone puts the first decoded sound at video time zero.
    raw = media(path, ["-vn", "-ac", "1", "-ar", "11025", "-af",
                       "aresample=11025:async=1:first_pts=0", "-f", "f32le"])
    wave = np.frombuffer(raw, np.float32)
    if len(wave) < 11025*5 or not np.isfinite(wave).all():
        raise ValueError("Use a local file with at least five seconds of finite decoded audio")
    # 100 Hz even for noninteger hops. Compress to 10 energy bands, remove local level.
    samples = np.arange(round(len(wave)*100/11025))*110.25
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(wave,256),512)
    freq = np.array([2,5,9,14,22,35,54,84,115,172,240])
    out = []
    for pos in range(0,len(samples),2048):
        window = frames[np.rint(samples[pos:pos+2048]).astype(int)] * np.hanning(512).astype('f')
        m = np.abs(fft.rfft(window,axis=1))**2
        out.append(np.stack([np.log(.05 + m[:,a:b].mean(axis=1)) for a,b in zip(freq,freq[1:])]))
    data = np.concatenate(out,axis=1)
    return (data-ndimage.uniform_filter1d(data,39,axis=1)).astype("f8")


def correlate(a,b):
    n = a.shape[1]
    ref = a-a.mean(axis=1,keepdims=True)
    c = signal.correlate(b,ref,mode="valid",method="fft")[0]
    sums = np.pad(np.cumsum(b,axis=1),((0,0),(1,0)))
    sq = np.r_[0,np.cumsum((b*b).sum(axis=0))]
    den = sq[n:]-sq[:-n]-((sums[:,n:]-sums[:,:-n])**2).sum(axis=0)/n
    return c/np.sqrt(np.maximum(1.e-6,den*(ref*ref).sum()))


def series(audio, video):
    """Scan the shorter source. The runner up can be another performance of the same chorus."""
    reverse = video.shape[1] < audio.shape[1]
    short, long = (video, audio) if reverse else (audio, video)
    size = min(900,short.shape[1]//4)
    if size < 125:
        return []
    count = max(9,min(51,round(short.shape[1]/max(150,size*.55))))
    rows = []
    for start in np.unique(np.round(np.linspace(0,short.shape[1]-size,count)).astype(int)):
        corr = correlate(short[:,start:start+size],long)
        ix = int(np.argmax(corr))
        best = float(corr[ix])
        far = abs(np.arange(len(corr))-ix)>30
        gap = best-float(max(corr[far])) if far.any() else 0.
        a,b = (ix,start) if reverse else (start,ix)
        rows.append(dict(audio=round(float(a+size*.5)/100,4),
                         video=round(float(b+size*.5)/100,4),lag=round(float(b-a)/100,3),
                         score=round(best,4),gap=round(gap,4),
                         clear=bool(best>=.42 and gap>=.055)))
    return rows


def pieces(sound,video,lag,lo,hi):
    """Require a second, local test in every reported second."""
    lo,hi=max(lo,-lag,0),min(hi,sound.shape[1],video.shape[1]-lag)
    parts=[]
    for i in range(lo,hi,100):
        a,b=max(lo,i-100),min(hi,i+200)
        if b-a<100:
            continue
        start=max(0,a+lag-10)
        scores=correlate(sound[:,a:b],video[:,start:b+lag+10])
        if scores.max()<.4 or abs(int(scores.argmax())+start-a-lag)>5:
            continue
        end=min(hi,i+100)
        if parts and parts[-1][1]==i:
            parts[-1][1]=end
        else:
            parts.append([i,end])
    return [(a,b) for a,b in parts if b-a>=180]


def match(audio, video):
    anchors=series(audio,video)
    clear=sorted((q for q in anchors if q["clear"]),key=lambda q:q["audio"])
    runs=[]
    # Separate hypotheses before averaging. Do not span a silent insert using a single offset.
    for q in clear:
        if not runs or abs(np.median([p["lag"] for p in runs[-1]])-q["lag"])>.065:
            runs.append([])
        runs[-1].append(q)
    candidates=[]
    for run in runs:
        if len(run)<3 or run[-1]["audio"]-run[0]["audio"]<1.6:
            continue
        lag=round(float(np.median([q["lag"]for q in run]))*100)
        pad=min(1200,round(min(audio.shape[1],video.shape[1])*.25))
        lo=floor(run[0]["audio"])*100-pad
        hi=(floor(run[-1]["audio"])+1)*100+pad
        for a,b in pieces(audio,video,lag,lo,hi):
            nearby=[q for q in run if a-100<=q["audio"]*100<=b+100]
            if len(nearby)<2:
                continue
            candidates.append(dict(audio=[a/100,b/100],video=[(a+lag)/100,(b+lag)/100],
                                   videoMinusAudio=lag/100,anchors=len(nearby)))
    candidates.sort(key=lambda p:p["audio"])
    # A 3-second verification window can see the same edit from both sides.
    # Remove the disputed span from BOTH timelines. Keep distant evidence only
    # if the cut is ordered and at least two strong anchors remain on each side.
    trimmed=[]
    for left,right in zip(candidates,candidates[1:]):
        width=max(left[key][1]-right[key][0] for key in ("audio","video"))
        if not .0001<width<=3.001 or left["videoMinusAudio"]==right["videoMinusAudio"]:
            continue
        loss=width+.05
        a,b=left["audio"][1]-loss,right["audio"][0]+loss
        if min(a-left["audio"][0],right["audio"][1]-b)<2.0:
            continue
        def support(item,lo,hi):
            return sum(lo<=v["audio"]<=hi and abs(v["lag"]-item["videoMinusAudio"])<=.065 for v in clear)
        nl=support(left,left["audio"][0],a)
        nr=support(right,b,right["audio"][1])
        if min(nl,nr)<2:
            continue
        for key in ("audio","video"):
            left[key][1]=round(left[key][1]-loss,3)
            right[key][0]=round(right[key][0]+loss,3)
        left["anchors"],right["anchors"]=nl,nr
        trimmed.append(dict(audioGap=[left["audio"][1],right["audio"][0]],
                            videoGap=[left["video"][1],right["video"][0]]))
    # Reject ambiguous or out-of-order recuts instead of inventing an alignment.
    intervals=[]
    conflicts=0
    for i,p in enumerate(candidates):
        if any(i!=j and ((q["audio"][0]<p["audio"][1] and p["audio"][0]<q["audio"][1]) or
               (i<j and p["video"][1]>q["video"][0]) or (j<i and q["video"][1]>p["video"][0]))
               for j,q in enumerate(candidates)):
            conflicts+=1
        else:
            intervals.append(p)
    lag=None
    if len(intervals)==1 and len(clear)>=5 and len(runs)==1:
        p=intervals[0]
        length=min(audio.shape[1],video.shape[1])/100
        if p["audio"][1]-p["audio"][0]>=length*.88 and len(clear)>=len(anchors)*.65:
            lag=p["videoMinusAudio"]
    return dict(audioSeconds=audio.shape[1]/100,videoSeconds=video.shape[1]/100,
                state="single" if lag is not None else ("partial" if intervals else "unconfirmed"),
                videoMinusAudio=lag,intervals=intervals,conflictingSpans=conflicts,trimmedBoundaries=trimmed,
                strongAnchors=len(clear),tested=len(anchors),anchors=anchors,
                meaning="video time = audio time + videoMinusAudio, inside each verified interval only",
                limit="Audio signal only. Review picture sync, edits, repeated choruses and visible onset separately.")


def local(path):
    if "://" in path or path.startswith(("\\\\","//")):
        raise ValueError("Supply a local file")
    p=Path(path).expanduser().resolve(strict=True)
    if not p.is_file() or str(p).startswith(("\\\\","//")):
        raise ValueError("Supply a local file")
    return p


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("audio")
    ap.add_argument("video")
    ap.add_argument("--anchors",action="store_true",help="Include all windows and runner-up gaps")
    args=ap.parse_args()
    try:
        a,b=local(args.audio),local(args.video)
        result=match(fingerprint(a),fingerprint(b))
        if not args.anchors:
            result.pop("anchors")
        print(json.dumps(result,ensure_ascii=False,allow_nan=False,indent=2))
    except (ValueError,OSError,subprocess.SubprocessError) as e:
        sys.exit(f"Cannot align local sources. Check the paths, FFmpeg and the audio stream. {e}")


if __name__=="__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    main()
