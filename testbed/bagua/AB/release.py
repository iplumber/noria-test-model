"""Rebuild the entire benchmark, or verify the published local inventory without solvers."""
import argparse
import hashlib
import io
import json
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import build
from cases import HERE, IDS, require, simulate, table
from records import audit, export, rows
from scenarios import NEW, TOPICS, changes, check_case, counterfactual, pair
from solutions import answer, districts

ALL = {**IDS, **NEW}
VERSION = "2.0.0"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def generate(root):
    artifacts, legacy = build.build(root)
    folders = []
    stats = [artifacts["private/engines.csv"].decode().splitlines()[0].split(",")]
    for case, token in NEW.items():
        print(case, flush=True)
        truth, trial = pair(case, root)
        a, b, checks, dma = simulate(root, case, False, truth)
        stats.extend(checks)
        files = export(root, case, token, trial, b, a, dma)
        packed = build.pack(files)
        artifacts[f"delivery/{token}.zip"] = packed
        folder = root/token
        folder.mkdir()
        folders.append(folder)
        with zipfile.ZipFile(io.BytesIO(packed)) as z:
            require(sorted(z.namelist()) == sorted(files) and z.testzip() is None, token)
            for name in z.namelist():
                (folder/name).write_bytes(z.read(name))
        public = {p.name: p.read_text() for p in folder.iterdir()}
        require(public == files, token)
        text = public[f"BaguaTown-{token}.inp"]
        u, v, checks, test_dma = simulate(root, case, True, text)
        stats.extend(checks)
        for ref, test in ((a, u), (b, v)):
            check_case(case, truth, text, ref, test)
        products, ledger = audit(case, token, public, b, v)
        (root/(token+".csv")).write_text(ledger)
        products.update({"reference.inp": truth, "changes.csv": changes(truth, text),
                         "dma.csv": districts(dma, test_dma)})
        counterfactual(root, case, [(a, u), (b, v)], products, stats)
        products["answer.md"] = answer(case, products)
        for name, content in products.items():
            artifacts[f"private/{case}/{name}"] = content.encode()
    require(len(stats) == 101, "Expected 100 new hydraulic results")
    artifacts["private/engines-v2.csv"] = table(stats).encode()
    return artifacts, legacy, folders


def inventory(artifacts):
    def get(name):
        return artifacts[name] if name in artifacts else (HERE/name).read_bytes()

    old = {r["case"]: r for r in rows(get("private/index.csv").decode())}
    cases, topics = [], []
    require(len(ALL) == len(set(ALL.values())) == 30, "Duplicate ID")
    for topic, label in TOPICS.items():
        ids = sorted(c for c in ALL if c.startswith(topic))
        require(bool(ids), topic)
        topics.append(dict(id=topic, title=label, status="complete", count=len(ids), cases=ids))
        for case in ids:
            token = ALL[case]
            path = f"delivery/{token}.zip"
            key = f"private/{case}/answer.md"
            ref = f"private/{case}/reference.inp"
            data = get(path)
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                require(z.testzip() is None, path)
                trial = z.read(f"BaguaTown-{token}.inp")
            digests = dict(zip_sha256=sha(data), reference_sha256=sha(get(ref)), trial_sha256=sha(trial))
            if case in IDS:
                require(all(old[case][k] == v for k, v in digests.items()), "Frozen release "+case)
            cases.append(dict(id=case, topic=topic, package_id=token, path=path, answer=key,
                              introduced="1.0.0" if case in IDS else VERSION, verification="passed",
                              answer_sha256=sha(get(key)), **digests))
    return (json.dumps(dict(schema=1, version=VERSION, date="2026-12-16", audience="organizers_only",
                            changelog="CHANGELOG.md", grading="private/grading.md",
                            total=len(cases), topics=topics, cases=cases,
                            changes=dict(added=list(NEW), unchanged=list(IDS), withdrawn=[])),
                       ensure_ascii=False, indent=2)+"\n").encode()


def verify():
    require((HERE/"manifest.json").read_bytes() == inventory({}), "Manifest, input, answer or package mismatch")
    require({p.stem for p in (HERE/"delivery").iterdir()} == set(ALL.values()) and
            len(list((HERE/"delivery").iterdir())) == len(ALL), "Unexpected delivery files")
    print("PASS: manifest, 12 topics, 30 packages, reference/trial and answer hashes")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--verify", action="store_true", help="Fast inventory check only")
    modes.add_argument("--write", action="store_true", help="Create missing verified artifacts, never overwrite")
    args = parser.parse_args()
    if args.verify:
        verify()
        return
    with TemporaryDirectory() as d:
        artifacts, legacy, folders = generate(Path(d))
        artifacts["manifest.json"] = inventory(artifacts)
        for name, data in artifacts.items():
            dest = HERE/name
            if dest.exists() or not args.write:
                require(dest.read_bytes() == data, "Archive mismatch: "+name)
        build.monitoring.check_mac(legacy)
        with patch.object(build.monitoring, "HERE", HERE):
            build.monitoring.check_mac(folders)
        if args.write:
            for name, data in artifacts.items():
                dest = HERE/name
                if not dest.exists():
                    dest.parent.mkdir(exist_ok=True, parents=True)
                    with dest.open("xb") as f:
                        f.write(data)
    verify()
    print("PASS:", len(artifacts), "generated artifacts, 124 engine records, 30 Mac CSV imports")


if __name__ == "__main__":
    main()
