"""Read-only audit of public repository default branches. No raw findings leave the runner."""
import collections
import hashlib
import json
import os
import pathlib
import re
import shutil
import stat
import subprocess
import sys
import tempfile

MAX_BYTES = 100 * 1024 * 1024
EMAIL = re.compile(rb'(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,63}\b')
NUMBER = re.compile(rb'(?<![0-9])[0-9]{9}(?![0-9])')
LOCAL = re.compile(rb'(?i)(?:[A-Z]:[\\/](?:Users|Documents and Settings)[\\/]|/(?:Users|home)/)[^/\s\\]{1,80}')
CREDENTIAL = re.compile(rb"""(?i)(?:api[_-]?key|client[_-]?secret|access[_-]?token|password|passwd|auth[_-]?token|webhook[_-]?url)\s*[:=]\s*["'][^"'\r\n]{5,500}["']""")
PHONE = re.compile(rb'(?i)(?:phone|mobile|telephone|tel|contact)\s*[:=]\s*["\x27]?\+?[0-9][0-9 ()-]{7,18}[0-9]')
def valid_id(m):
    digits = [int(chr(x)) for x in m.group()]
    return len(set(digits)) > 1 and sum((d * (1 + i % 2)) // 10 + (d * (1 + i % 2)) % 10 for i,d in enumerate(digits)) % 10 == 0
def classify(raw):
    kinds=[]
    if EMAIL.search(raw): kinds.append("email-candidate")
    if LOCAL.search(raw): kinds.append("local-path")
    if any(valid_id(m) for m in NUMBER.finditer(raw)): kinds.append("nine-digit-checksum-candidate")
    if CREDENTIAL.search(raw): kinds.append("credential-assignment")
    if PHONE.search(raw): kinds.append("phone-candidate")
    return kinds
def run(args, cwd=None, timeout=900):
    return subprocess.run(args,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=timeout,check=False)
def audit(name, root):
    result={"repository":name,"completed":False,"tracked":0,"files_read":0,"text_files":0,"binary_files":0,"oversize":0,"symlinks":0,"submodules":0,"lfs_pointers":0,"pdf_files":0,"pdf_failures":0,"read_failures":0,"secret_scan_completed":False}
    target=root/name
    env=os.environ.copy()
    env["GIT_LFS_SKIP_SMUDGE"]="1"
    clone=subprocess.run(["git","-c","core.hooksPath=/dev/null","clone","--quiet","--depth=1","--single-branch","--no-tags","https://github.com/alroy214/"+name+".git",str(target)],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=900)
    if clone.returncode: result["error"]="clone-failed"; return result
    head=run(["git","rev-parse","HEAD"],target)
    result["head"]=head.stdout.decode("ascii",errors="replace").strip() if head.returncode==0 else None
    listed=run(["git","ls-files","--stage","-z"],target)
    if listed.returncode: result["error"]="index-list-failed"; return result
    findings=collections.defaultdict(set)
    def record(path,kind):
        findings[kind].add(hashlib.sha256(path).hexdigest())
    for entry in listed.stdout.split(b"\0"):
        if not entry: continue
        mode,rawpath=entry.split(b"\t",1)
        result["tracked"]+=1
        for kind in classify(rawpath):record(rawpath,"filename-"+kind)
        if mode.startswith(b"160000"):result["submodules"]+=1;continue
        p=target/os.fsdecode(rawpath)
        if p.is_symlink():result["symlinks"]+=1;continue
        try:
            if p.stat().st_size>MAX_BYTES:result["oversize"]+=1;continue
            raw=p.read_bytes()
            result["files_read"]+=1
        except OSError:
            result["read_failures"]+=1;continue
        if raw.startswith(b"version https://git-lfs.github.com/spec/v1"):
            result["lfs_pointers"]+=1;continue
        if b"\0" in raw[:8192] and not raw.startswith((b"\xff\xfe",b"\xfe\xff")):result["binary_files"]+=1
        else:result["text_files"]+=1
        for kind in classify(raw):record(rawpath,kind)
        if raw.startswith((b"\xff\xfe",b"\xfe\xff")):
            for kind in classify(raw.decode("utf-16",errors="replace").encode("utf-8")):record(rawpath,kind)
        if raw.startswith(b"%PDF-"):
            result["pdf_files"]+=1
            try:
                for cmd in [["pdftotext","-layout",str(p),"-"],["pdfinfo",str(p)]]:
                    extracted=run(cmd,timeout=90)
                    if extracted.returncode: result["pdf_failures"]+=1
                    else:
                        for kind in classify(extracted.stdout):record(rawpath,"pdf-"+kind)
            except (OSError,subprocess.TimeoutExpired):result["pdf_failures"]+=1
    report=root/"report.json"
    report.unlink(missing_ok=True)
    conf=root/"scanner.toml"
    conf.write_text("[extend]\nuseDefault = true\n")
    ignore=root/"empty-ignore"
    ignore.mkdir(exist_ok=True)
    proc=run(["gitleaks","dir",str(target),"--config",str(conf),"--gitleaks-ignore-path",str(ignore),"--redact=100","--no-banner","--no-color","--max-archive-depth=2","--max-decode-depth=2","--max-target-megabytes=100","--report-format=json","--report-path",str(report),"--exit-code=7"],timeout=1200)
    if proc.returncode in (0,7):
        try:
            leaks=json.loads(report.read_text()) if report.exists() else []
            if not isinstance(leaks,list): raise ValueError()
            rules=collections.Counter()
            for leak in leaks:
                rule=leak.get("RuleID","unknown")
                if not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}",rule):rule="other"
                rules[rule]+=1
                path=leak.get("File","")
                prefix=str(target)+os.sep
                if path.startswith(prefix):path=path[len(prefix):]
                record(os.fsencode(path),"gitleaks-"+rule)
            result["secret_scan_completed"]=True
            result["secret_candidates"]=len(leaks)
            result["rules"]=dict(rules)
        except (OSError,ValueError,TypeError):result["error"]="invalid-scanner-report"
    else:result["error"]="scanner-failed"
    report.unlink(missing_ok=True)
    result["findings"]={k:len(v) for k,v in sorted(findings.items())}
    result["candidate_file_hashes"]={k:sorted(v)[:250] for k,v in sorted(findings.items())}
    result["completed"]=result["secret_scan_completed"] and result["read_failures"]==0
    return result

failed=False
with tempfile.TemporaryDirectory(prefix="public-privacy-audit-") as folder:
    root=pathlib.Path(folder)
    for name in sys.argv[1:]:
        if not re.fullmatch(r"[A-Za-z0-9_.-]+",name):raise SystemExit(2)
        try:
            result=audit(name,root)
        except Exception as exc:
            result={"repository":name,"completed":False,"error":type(exc).__name__}
        print("PRIVACY_AUDIT_RESULT "+json.dumps(result,separators=(",",":")),flush=True)
        failed=failed or not result.get("completed")
        shutil.rmtree(root/name,ignore_errors=True)
if failed:raise SystemExit(1)
