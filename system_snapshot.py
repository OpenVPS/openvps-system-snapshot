#!/usr/bin/env python3
"""openvps-system-snapshot: one compact snapshot of a server's state.

Pure Python 3, no dependencies. Useful when you need to know what a box looks
like right now: uptime, load, memory, swap, disk usage, listening ports and the
processes eating memory.

Usage: python3 system_snapshot.py [--top 5] [--json] [--out snapshot.json]
"""
import argparse
import json
import os
import platform
import socket
import sys
import time

REAL_FS = {"ext2", "ext3", "ext4", "xfs", "btrfs", "zfs", "f2fs", "jfs", "reiserfs", "overlay", "vfat", "ntfs"}


def read_file(path):
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


def uptime_seconds():
    try:
        return float(read_file("/proc/uptime").split()[0])
    except (OSError, ValueError, IndexError):
        return None


def load_avg():
    try:
        return list(os.getloadavg())
    except OSError:
        return None


def memory():
    """Return total/available/used in bytes from /proc/meminfo."""
    out = {}
    try:
        for line in read_file("/proc/meminfo").splitlines():
            key, _, rest = line.partition(":")
            value = rest.strip().split()
            if not value:
                continue
            if key in ("MemTotal", "MemFree", "MemAvailable", "SwapTotal", "SwapFree"):
                out[key] = int(value[0]) * 1024
    except (OSError, ValueError):
        return None
    total = out.get("MemTotal", 0)
    avail = out.get("MemAvailable", out.get("MemFree", 0))
    swap_total = out.get("SwapTotal", 0)
    swap_free = out.get("SwapFree", 0)
    return {
        "total": total,
        "available": avail,
        "used": max(total - avail, 0),
        "used_pct": round((total - avail) * 100.0 / total, 1) if total else None,
        "swap_total": swap_total,
        "swap_used": max(swap_total - swap_free, 0),
    }


def disks():
    rows = []
    seen = set()
    try:
        mounts = read_file("/proc/mounts").splitlines()
    except OSError:
        return rows
    for line in mounts:
        parts = line.split()
        if len(parts) < 3:
            continue
        device, mount, fstype = parts[0], parts[1], parts[2]
        if fstype not in REAL_FS or mount in seen:
            continue
        seen.add(mount)
        try:
            st = os.statvfs(mount)
        except OSError:
            continue
        total = st.f_blocks * st.f_frsize
        if total == 0:
            continue
        free = st.f_bavail * st.f_frsize
        used = total - st.f_bfree * st.f_frsize
        rows.append({
            "mount": mount,
            "device": device,
            "fstype": fstype,
            "total": total,
            "used": used,
            "free": free,
            "used_pct": round(used * 100.0 / total, 1),
        })
    rows.sort(key=lambda r: r["mount"])
    return rows


def listening_ports():
    ports = set()
    for path in ("/proc/net/tcp", "/proc/net/tcp6"):
        try:
            lines = read_file(path).splitlines()[1:]
        except OSError:
            continue
        for line in lines:
            parts = line.split()
            if len(parts) > 3 and parts[3] == "0A":
                try:
                    ports.add(int(parts[1].split(":")[1], 16))
                except (ValueError, IndexError):
                    continue
    return sorted(ports)


def top_processes(count):
    """Top processes by resident memory, from /proc/<pid>/statm."""
    rows = []
    try:
        pids = [p for p in os.listdir("/proc") if p.isdigit()]
    except OSError:
        return rows
    page = os.sysconf("SC_PAGE_SIZE") if hasattr(os, "sysconf") else 4096
    for pid in pids:
        try:
            statm = read_file("/proc/%s/statm" % pid).split()
            rss = int(statm[1]) * page
            name = read_file("/proc/%s/comm" % pid).strip()
        except (OSError, ValueError, IndexError):
            continue
        rows.append({"pid": int(pid), "name": name, "rss": rss})
    rows.sort(key=lambda r: r["rss"], reverse=True)
    return rows[:count]


def human(n):
    if n is None:
        return "?"
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return ("%d %s" % (n, unit)) if unit == "B" else ("%.1f %s" % (n, unit))
        n /= 1024.0


def human_uptime(seconds):
    if seconds is None:
        return "?"
    seconds = int(seconds)
    days, rest = divmod(seconds, 86400)
    hours, rest = divmod(rest, 3600)
    minutes = rest // 60
    if days:
        return "%dd %dh %dm" % (days, hours, minutes)
    if hours:
        return "%dh %dm" % (hours, minutes)
    return "%dm" % minutes


def main():
    ap = argparse.ArgumentParser(description="Print a compact snapshot of the server")
    ap.add_argument("--top", type=int, default=5, help="how many processes to list by memory, default 5")
    ap.add_argument("--json", action="store_true", help="print JSON instead of text")
    ap.add_argument("--out", help="also write the JSON snapshot to this file")
    a = ap.parse_args()

    snap = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "hostname": socket.gethostname(),
        "kernel": platform.release(),
        "distribution": platform.platform(),
        "python": platform.python_version(),
        "uptime_seconds": uptime_seconds(),
        "load": load_avg(),
        "cpu_count": os.cpu_count(),
        "memory": memory(),
        "disks": disks(),
        "listening_ports": listening_ports(),
        "top_processes": top_processes(max(a.top, 0)),
    }

    if a.out:
        try:
            with open(a.out, "w", encoding="utf-8") as f:
                json.dump(snap, f, indent=2)
        except OSError as e:
            print("could not write %s: %s" % (a.out, e), file=sys.stderr)
            return 2

    if a.json:
        print(json.dumps(snap, indent=2))
        return 0

    print("system snapshot: %s  %s" % (snap["hostname"], snap["generated_at"]))
    print("kernel      %s" % snap["kernel"])
    print("uptime      %s" % human_uptime(snap["uptime_seconds"]))
    if snap["load"]:
        print("load        %.2f %.2f %.2f  (%s CPUs)" % (
            snap["load"][0], snap["load"][1], snap["load"][2], snap["cpu_count"]))
    mem = snap["memory"]
    if mem:
        print("memory      %s used of %s (%s%%), swap %s used" % (
            human(mem["used"]), human(mem["total"]), mem["used_pct"], human(mem["swap_used"])))
    if snap["disks"]:
        print("disks")
        for d in snap["disks"]:
            print("  %-24s %-8s %s used of %s (%s%%)" % (
                d["mount"], d["fstype"], human(d["used"]), human(d["total"]), d["used_pct"]))
    if snap["listening_ports"]:
        print("listening   %s" % ",".join(str(p) for p in snap["listening_ports"]))
    if snap["top_processes"]:
        print("top memory")
        for p in snap["top_processes"]:
            print("  %-24s pid %-7d %s" % (p["name"], p["pid"], human(p["rss"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
