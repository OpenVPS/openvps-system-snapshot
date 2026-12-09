# openvps-system-snapshot

أداة صغيرة تطبع صورة سريعة عن حالة السيرفر في لحظة واحدة: مدة التشغيل، والـ load، والذاكرة والـ swap، واستخدام كل قرص، والبورتات اللي سامع عليها، وأكتر العمليات آخدة ذاكرة. بايثون 3 بدون مكتبات.

Prints one compact snapshot of a server's state: uptime, load, memory and swap, disk usage per mount, listening ports and the processes using the most memory. Pure Python 3, no dependencies. Handy for a support ticket or a quick look before you restart anything.

## التثبيت / Install

```bash
git clone https://github.com/OpenVPS/openvps-system-snapshot.git
cd openvps-system-snapshot
```

## الاستخدام / Usage

```bash
# صورة سريعة في التيرمنال
python3 system_snapshot.py

# أكتر عمليات من حيث الذاكرة
python3 system_snapshot.py --top 10

# JSON للربط مع أي نظام تاني
python3 system_snapshot.py --json

# واحفظ نسخة في ملف عشان تقارن بعدين
python3 system_snapshot.py --out /var/log/snapshot-$(date +%F).json
```

- `--top`: عدد العمليات اللي تظهر حسب الذاكرة (الافتراضي 5) / how many processes to list, default 5.
- `--json`: يطبع JSON / print JSON.
- `--out`: يكتب الـ JSON في ملف كمان / also write the JSON to a file.

المخرجات / Output:

```
system snapshot: web-1  2026-12-09T10:29:36Z
kernel      6.8.0-45-generic
uptime      12d 4h 31m
load        0.42 0.51 0.47  (4 CPUs)
memory      1.8 GB used of 7.8 GB (23.1%), swap 0 B used
disks
  /                        ext4     38.2 GB used of 78.0 GB (49.0%)
  /var                     ext4     12.1 GB used of 40.0 GB (30.3%)
listening   22,80,443
top memory
  postgres                 pid 1187    812.4 MB
  python3                  pid 2401    220.9 MB
```

الأرقام بتتقرا من `/proc` مباشرة (meminfo, mounts, tcp, statm)، فمفيش أي أوامر خارجية مطلوبة غير بايثون نفسه.

Numbers come straight from `/proc` (meminfo, mounts, tcp, statm), so nothing but Python itself is needed.

أكواد الخروج / Exit codes:

- `0`: الصورة اتطبعات (أو اتحفظت) بنجاح / snapshot printed or written.
- `2`: مش قادر يكتب ملف `--out` / could not write the --out file.

## كل يوم بـ cron / Daily cron

```bash
0 8 * * * python3 /opt/openvps-system-snapshot/system_snapshot.py --out /var/log/snapshots/$(date +\%F).json
```

## ملحوظة / Note

الصورة دي للحالة الحالية بس. لو عايز تعرف إيه اللي اتغير، خد snapshot كل يوم واقارن الملفات، أو اربط `--json` مع نظام مراقبة.

The snapshot is a point-in-time view. To see what changed, take one daily and compare the files, or feed `--json` into your monitoring.

## الترخيص / License

MIT
