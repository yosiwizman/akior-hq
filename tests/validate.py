"""Independent V1 data validator and deterministic text-only packager."""
import argparse
import hashlib
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path
from collections import Counter

COUNTS = {"executive":6,"personal":19,"legal":10,"business":30,"engineering":43,"knowledge":18,"operations":12,"governance":7}
FIELDS = {"id","activation","responsibilities","procedure","inputs","tools","deliverable","stop_conditions"}
COMMON = {"approved_files","research","documents","analysis","verification"}
DRAFT = COMMON | {"calendar","communications","creative"}
TOOLS = {"draft_research":DRAFT,"coordinate":DRAFT|{"agents"},
         "coordinate_execution":DRAFT|{"agents","terminal","desktop"},
         "independent_review":COMMON|{"agents"}}
SECRET = re.compile(r"(?i)(?:-----BEGIN [A-Z ]*PRIVATE KEY-----|gh[pousr]_[a-z0-9]{20,}|github_pat_[a-z0-9_]{20,}|sk-[a-z0-9_-]{20,}|AKIA[A-Z0-9]{16}|(?:api[_ -]?key|password|secret|token)\s*[:=]\s*['\"]?[A-Za-z0-9_-]{16,}|[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}|[A-Z]:\\Users\\)")
class Invalid(ValueError):
    pass

def require(ok, message):
    if not ok:
        raise Invalid(message)

def no_duplicates(pairs):
    result = {}
    for k, v in pairs:
        require(k not in result, "duplicate JSON key")
        result[k] = v
    return result

def read_text(path):
    require(path.is_file() and not path.is_symlink(), "missing or unsafe regular file: "+path.name)
    data = path.read_bytes()
    require(len(data) <= 128000, "source file too large: "+path.name)
    text = data.decode("utf-8")
    require(not re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", text), "non-text control character")
    return text

def read_json(path):
    return json.loads(read_text(path), object_pairs_hook=no_duplicates)

def load_roster(root):
    r = read_json(root/"standards/roster.json")
    require(r["active_count"] == 145 and r["counts"] == COUNTS, "unexpected frozen roster counts")
    require(len(r["roles"]) == 145 and len(r["deferred"]) == 7, "incorrect roster size")
    roles = {}
    for x in r["roles"]:
        i = x["id"]
        require(re.fullmatch(r"[a-z][a-z0-9-]*", i) and i == x["name"].lower(), "invalid role ID")
        require(i not in roles and i != "founder", "duplicate or reserved role ID")
        require(x["lane"] in COUNTS and x["authority"] in TOOLS, "invalid lane or authority")
        require(isinstance(x["specialty"], str) and x["specialty"].strip(), "empty specialty")
        roles[i] = x
    require(dict(Counter(x["lane"] for x in roles.values())) == COUNTS, "lane counts mismatch")
    deferred = [x["name"].lower() for x in r["deferred"]]
    require(set(deferred) == {"hyro","ruvo","tilo","skilo","evido","vibi","reti"} and not set(deferred)&roles.keys(), "invalid deferred roster")
    for i in roles:
        seen = set()
        while i != "founder":
            require(i in roles and i not in seen, "invalid reporting graph")
            seen.add(i)
            i = roles[i]["reports_to"]
    return roles

def valid_contract(data, role):
    require(isinstance(data,dict) and set(data)==FIELDS,"incorrect contract fields")
    require(data["id"]==role["id"],"contract ID mismatch")
    for key in FIELDS-{"id","deliverable"}:
        values=data[key]
        require(isinstance(values,list) and 1<=len(values)<=8,"invalid list: "+key)
        require(all(isinstance(v,str) and 0<len(v.strip())<=600 and v==v.strip() and "\n" not in v for v in values),"invalid item: "+key)
        require(len(set(values))==len(values),"duplicate item: "+key)
    require(2<=len(data["procedure"])<=5,"procedure needs 2-5 steps")
    require(isinstance(data["deliverable"],str) and 0<len(data["deliverable"].strip())<=1200,"invalid deliverable")
    require(set(data["tools"])<=TOOLS[role["authority"]],"tool hint exceeds role authority")
    require(not SECRET.search(json.dumps(data,ensure_ascii=False)),"possible secret or personal identifier")
    require(not any("TODO" in str(v) or "TBD" in str(v) for v in data.values()),"placeholder contract")
    return data

def check_source(root, roles, lane=None, complete=False):
    records = {}
    src=root/"source"
    require(src.is_dir() and not src.is_symlink(),"source root missing or unsafe")
    for p in src.iterdir():
        require(p.name in COUNTS and p.is_dir() and not p.is_symlink(),"unexpected source lane")
        for f in p.iterdir():
            require(f.is_file() and not f.is_symlink(),"non-regular lane entry")
            if f.name==".gitkeep":
                require(f.stat().st_size==0,"nonempty placeholder")
                continue
            require(f.suffix==".json" and f.stem in roles,"unexpected role file")
            i=f.stem
            require(roles[i]["lane"]==p.name and i not in records,"wrong lane or duplicate role")
            try:
                records[i]=valid_contract(read_json(f),roles[i])
            except (Invalid,ValueError,TypeError,KeyError) as exc:
                raise Invalid("contract invalid: "+i+" ("+str(exc).split("\n")[0][:140]+")") from None
    require({p.name for p in src.iterdir()}==set(COUNTS),"missing source lane directory")
    if lane:
        require(set(i for i in roles if roles[i]["lane"]==lane)<=records.keys(),"assigned lane incomplete")
    if complete:
        require(set(records)==set(roles),"complete gate: missing roles")
    return records

def check_scope(root,roles,base,branch):
    paths=subprocess.check_output(["git","diff","--name-only","--no-renames","-z",base,"HEAD"],cwd=root).decode("utf-8").split("\0")
    paths=[p for p in paths if p]
    require(paths,"empty PR")
    if branch.startswith("lane/"):
        lane=branch[5:]
        require(lane in COUNTS,"unknown lane branch")
        allowed={f"source/{lane}/{i}.json" for i,r in roles.items() if r["lane"]==lane}
        require(set(paths)<=allowed,"lane changed protected or foreign files")
        return lane
    if branch=="integration/candidate":
        require(all(p.startswith("distribution/akior-hq/") or p in {"STATE.md","CHANGELOG.md"} for p in paths),"integration scope violation")
        return "integration"
    if branch=="advisor/checkpoint":
        require(set(paths)<={"STATE.md","CHANGELOG.md"},"checkpoint scope violation")
        return "checkpoint"
    raise Invalid("branch outside frozen V1 scope")

def package_files(root,roles,records):
    require(set(records)==set(roles),"cannot package incomplete roster")
    rt=root/"standards/runtime"
    templates={"SKILL.md":"SKILL.md","AUTHORITY.md":"references/AUTHORITY.md","WORKFLOW.md":"references/WORKFLOW.md","SETUP.md":"references/SETUP.md","openai.yaml":"agents/openai.yaml"}
    require({p.name for p in rt.iterdir()}==set(templates),"unexpected runtime template")
    files={dest:read_text(rt/src).replace("\r\n","\n") for src,dest in templates.items()}
    require(files["SKILL.md"].startswith("---\nname: akior-hq\ndescription: "),"invalid skill metadata")
    directory=["# Role directory","145 logical roles. Founder retains final authority.","Choose one relevant role and read its section in the linked department file.",""]
    for lane in COUNTS:
        directory.extend([f"## {lane.title()}",f"Contracts: [{lane}.md]({lane}.md)",""])
        body=[f"# {lane.title()} role contracts","","Contents: "+", ".join(r["name"] for r in roles.values() if r["lane"]==lane),""]
        for i,r in roles.items():
            if r["lane"]!=lane:
                continue
            directory.append(f"- {r['name']} ({i}): {r['specialty']}; reports to {r['reports_to']}; {r['authority']}.")
            body.extend([f"## {r['name']} ({i})",f"Specialty: {r['specialty']}",f"Reports to: {r['reports_to']}",f"Authority class: {r['authority']}",""])
            for field in ("activation","responsibilities","procedure","inputs","tools","deliverable","stop_conditions"):
                v=records[i][field]
                body.append("### "+field.replace("_"," ").title())
                body.extend("- "+x for x in v) if isinstance(v,list) else body.append(v)
                body.append("")
        directory.append("")
        files[f"references/{lane}.md"]="\n".join(body)+"\n"
    directory.append("Deferred (not active): HYRO, Ruvo, Tilo, Skilo, Evido, Vibi, Reti.")
    files["references/DIRECTORY.md"]="\n".join(directory)+"\n"
    data={k:v.encode("utf-8") for k,v in sorted(files.items())}
    revision=hashlib.sha256(json.dumps({k:hashlib.sha256(v).hexdigest() for k,v in data.items()},sort_keys=True).encode()).hexdigest()
    data["VERSION.md"]=(f"# AKIOR HQ V1 candidate\n\nContent SHA-256: {revision}\n\nAcceptance is external to this package; a generated candidate is not an accepted release.\n").encode()
    return data

def check_package(files):
    directories={"."}
    for name, data in files.items():
        p=Path(name)
        require(not p.is_absolute() and ".." not in p.parts and p.suffix in {".md",".yaml"},"unsafe package path or executable")
        for parent in p.parents:
            directories.add(parent.as_posix())
        require(len(p.parts)-1<=10,"package nesting limit")
        text=data.decode("utf-8")
        require(not SECRET.search(text),"possible secret or identifier in package")
    require(len(files)<=40 and len(directories)<=12,"GitHub importer file or directory limit")
    require(sum(map(len,files.values()))<=32*1024*1024,"GitHub importer size limit")
    skill=files["SKILL.md"]
    require(len(skill)<=128000 and len(skill.decode())<=96000,"SKILL.md import limit")
    for ref in re.findall(r"\]\(([^)]+)\)",skill.decode()):
        require(ref in files,"broken skill reference")
    return files

def build_package(root,output,files):
    # Refuse overwrite; this build only writes under the explicitly named new output folder.
    target=(root/output).resolve()
    require(target.parent==root.resolve() and target.name.startswith(".build"),"use a new .build* directory at repo root")
    require(not target.exists(),"build output already exists; use another .build* folder")
    target.mkdir()
    folder=target/"akior-hq"
    for name,data in sorted(files.items()):
        dest=folder/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(data)
    archive=target/"akior-hq.zip"
    with zipfile.ZipFile(archive,"w",compression=zipfile.ZIP_STORED) as z:
        for name,data in sorted(files.items()):
            info=zipfile.ZipInfo("akior-hq/"+name,date_time=(1980,1,1,0,0,0))
            info.create_system=3
            info.external_attr=0o100644<<16
            z.writestr(info,data)
    digest=hashlib.sha256(archive.read_bytes()).hexdigest()
    (target/"SHA256SUMS.txt").write_text(digest+"  akior-hq.zip\n",encoding="ascii",newline="\n")
    print("PACKAGE files="+str(len(files))+" SHA256="+digest)

def verify_distribution(root,files):
    folder=root/"distribution/akior-hq"
    require(folder.is_dir() and not folder.is_symlink(),"candidate distribution missing")
    actual={}
    for p in folder.rglob("*"):
        require(not p.is_symlink(),"unsafe distribution link")
        if p.is_file():
            actual[p.relative_to(folder).as_posix()]=p.read_bytes()
    require(actual==files,"distribution differs from generated source")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--root",type=Path,default=Path.cwd())
    mode=p.add_mutually_exclusive_group()
    mode.add_argument("--partial",action="store_true")
    mode.add_argument("--complete",action="store_true")
    mode.add_argument("--lane",choices=COUNTS)
    p.add_argument("--base")
    p.add_argument("--branch")
    p.add_argument("--build")
    args=p.parse_args()
    root=args.root.resolve()
    try:
        roles=load_roster(root)
        require(bool(args.base)==bool(args.branch),"base and branch required together")
        scoped=check_scope(root,roles,args.base,args.branch) if args.base else None
        require(not args.lane or not scoped or args.lane==scoped,"lane mismatch")
        lane=scoped if scoped in COUNTS else args.lane
        complete=args.complete or scoped=="integration"
        records=check_source(root,roles,lane,complete)
        print(f"STRUCTURE PASS: {len(roles)} roster roles; {len(records)} contract files; lane={lane or 'all'}")
        if len(records)==len(roles):
            files=check_package(package_files(root,roles,records))
            if (root/"distribution/akior-hq").exists() or scoped=="integration":
                verify_distribution(root,files)
            if args.build:
                build_package(root,args.build,files)
            print("COMPLETE STRUCTURE PASS; runtime acceptance still pending")
        else:
            require(not args.build,"incomplete roster; packaging refused")
            print("INCOMPLETE: foundation/lane only; no release")
    except (Invalid,ValueError,KeyError,TypeError,OSError,subprocess.CalledProcessError) as exc:
        print("VALIDATION FAIL: "+str(exc).split("\n")[0][:200],file=sys.stderr)
        return 1
    return 0

if __name__=="__main__":
    sys.exit(main())
