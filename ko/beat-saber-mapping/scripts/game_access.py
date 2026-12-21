"""Probe the signed-in Windows user's file access without relying on Administrators.

Only the installer's uncommitted candidate can receive a per-user grant. Existing
maps are read-only inputs to this check. No elevated account or system policy changes.
"""
from contextlib import contextmanager
import csv
import json
import os
from pathlib import Path
import re
import subprocess


@contextmanager
def normal_user():
    import ctypes as c
    from ctypes import wintypes as w
    adv = c.WinDLL("advapi32", use_last_error=True)
    core = c.WinDLL("kernel32", use_last_error=True)
    core.GetCurrentProcess.restype = w.HANDLE
    sid = c.c_void_p()
    original, limited = w.HANDLE(), w.HANDLE()

    class Group(c.Structure):
        _fields_ = [("Sid", c.c_void_p), ("Attributes", w.DWORD)]

    def checked(result):
        if not result:
            raise c.WinError(c.get_last_error())

    try:
        checked(adv.ConvertStringSidToSidW("S-1-5-32-544", c.byref(sid)))
        admin = w.BOOL()
        checked(adv.CheckTokenMembership(None, sid, c.byref(admin)))
        if not admin.value:
            yield
            return
        checked(adv.OpenProcessToken(w.HANDLE(core.GetCurrentProcess()), 0x000A, c.byref(original)))
        checked(adv.CreateRestrictedToken(original, 1, 1, c.byref(Group(sid, 0)), 0, None,
                                          0, None, c.byref(limited)))
        checked(adv.ImpersonateLoggedOnUser(limited))
        try:
            checked(adv.CheckTokenMembership(None, sid, c.byref(admin)))
            if admin.value:
                raise RuntimeError("Cannot confirm ordinary game access")
            yield
        finally:
            checked(adv.RevertToSelf())
    finally:
        for token in (limited, original):
            if token.value:
                core.CloseHandle(token)
        if sid.value:
            core.LocalFree(sid)


def check(folder, expected, *, candidate=False):
    if os.name != "nt":
        return "not-windows"
    files = {name.casefold(): name for name in expected}
    info = json.loads((folder/files["info.dat"]).read_text(encoding="utf-8-sig"))
    charts = {d["_beatmapFilename"].casefold() for g in info.get("_difficultyBeatmapSets", [])
              for d in g["_difficultyBeatmaps"]}
    for d in info.get("difficultyBeatmaps", []):
        charts.update(d[k].casefold() for k in ("beatmapDataFilename", "lightshowDataFilename"))
    if not charts or not charts <= files.keys():
        raise ValueError("Check the game-visible chart names")

    def probe():
        with normal_user():
            if set(os.listdir(folder)) != set(expected):
                raise ValueError("Game-visible folder contents differ")
            for name in expected:
                # SongCore may open charts in read/write mode. Never write to the files.
                with (folder/name).open("r+b" if name.casefold() in charts else "rb") as f:
                    if not f.read(1):
                        raise ValueError(f"Empty installed file: {name}")

    try:
        probe()
        return "readable"
    except PermissionError as error:
        if not candidate or error.winerror != 5:
            raise

    if (folder.name != "map" or not folder.parent.name.startswith(".map-stage-")
            or folder.resolve(strict=True) != folder or set(os.listdir(folder)) != set(expected)):
        raise ValueError("Permission changes are restricted to fresh installer staging files")
    system = Path(os.environ["SystemRoot"]) / "System32"
    identity = subprocess.check_output([str(system/"whoami.exe"), "/user", "/fo", "csv", "/nh"], timeout=20)
    row, = csv.reader(identity.decode("ascii", "replace").splitlines())
    sid = row[-1]
    if not re.fullmatch(r"S-1-(?:\d+-)+\d+", sid):
        raise ValueError("Unknown Windows user SID")

    def grant(p, rights):
        if p.resolve(strict=True) != p or p.is_symlink() or p.is_junction():
            raise ValueError("Unexpected staging link")
        if p != folder and (p.parent != folder or not p.is_file() or p.stat().st_nlink != 1):
            raise ValueError("Unexpected staging file")
        subprocess.run([str(system/"icacls.exe"), str(p), "/grant", f"*{sid}:{rights}"],
                       check=True, capture_output=True, timeout=20)

    grant(folder, "RX")
    for name in expected:
        grant(folder/name, "(R,W)" if name.casefold() in charts else "R")
    probe()
    return "readable-after-staging-grant"
