"""Classify existing scanner candidates without exposing their values."""
import collections,json,os,pathlib,re,subprocess,tempfile,hashlib
def call(args,cwd=None,timeout=900):
    return subprocess.run(args,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=timeout,check=False)
with tempfile.TemporaryDirectory() as td:
    root=pathlib.Path(td)
    repo=root/"kernel"
    c=call(["git","-c","core.hooksPath=/dev/null","clone","--quiet","--depth=1","--single-branch","--no-tags","https://github.com/alroy214/samsung-exynos9820.git",str(repo)])
    if c.returncode:raise SystemExit("clone failed")
    head=call(["git","rev-parse","HEAD"],repo).stdout.decode().strip()
    report=root/"leaks.json";conf=root/"scanner.toml";conf.write_text("[extend]\nuseDefault = true\n")
    ignore=root/"empty";ignore.mkdir()
    c=call(["gitleaks","dir",str(repo),"--config",str(conf),"--gitleaks-ignore-path",str(ignore),"--redact=100","--no-banner","--no-color","--max-archive-depth=2","--max-decode-depth=2","--max-target-megabytes=100","--report-format=json","--report-path",str(report),"--exit-code=7"],timeout=1200)
    if c.returncode not in (0,7):raise SystemExit("scan failed")
    leaks=json.loads(report.read_text())
    rows=[]
    for leak in leaks:
        file=pathlib.Path(leak["File"])
        if not file.is_absolute():file=repo/file
        try:rel=file.relative_to(repo);lines=file.read_text(errors="replace").splitlines()
        except (ValueError,OSError):continue
        num=leak.get("StartLine",0)
        line=lines[num-1] if 0<num<=len(lines) else ""
        context="\n".join(lines[max(0,num-3):num+2])
        # Output only bounded classifications and file location, never the line itself.
        patterns={"hex-constant":r"0x[0-9a-fA-F]+", "byte-array":r"(?:0x[0-9a-fA-F]{1,2}\s*,\s*){3,}", "test-vector":r"(?i)\b(?:test|vector|selftest|known.answer|sample|dummy)\b", "hardware-register":r"(?i)\b(?:reg|register|offset|mask|bit|gpio|irq|clock|pll|keycode|keymap)\b", "key-identifier":r"(?i)\b(?:key|token|secret|password|auth)\w*\b", "network-provider":r"(?i)\b(?:api[_ -]?key|oauth|bearer|access[_ -]?token|client[_ -]?secret|firebase|aws|github|slack|webhook)\b", "c-definition":r"^\s*#\s*define\b", "quoted-literal":r'["\x27][^"\x27]{8,}["\x27]'}
        flags=[name for name,pat in patterns.items() if re.search(pat,line if name in ("c-definition","quoted-literal","hex-constant","byte-array") else context)]
        safe_path=re.sub(r"\d{9}","[ID]",str(rel))
        rows.append({"path":safe_path,"line":num,"rule":leak["RuleID"],"flags":flags})
    print("TRIAGE_RESULT "+json.dumps({"head":head,"total":len(leaks),"classified":len(rows),"rows":rows},separators=(",",":")),flush=True)
