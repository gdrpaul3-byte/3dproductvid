"""Load the supplied is_a hierarchy. Files are selected by element, not BP representation."""

import json
import re
import zipfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
CACHE = HERE / "cache"
OUT = HERE.parents[1] / "out/body"
SRC = HERE.parents[2] / "assets_bodyparts3d"
MUSCLE = ("erector", "trap", "rhomboid")
BONE = ("spine", "sacrum", "ribs", "girdle", "pelvis", "skull")
groups = dict(
    spine=[9914],
    sacrum=[16202],
    disk=[10446],
    ribs=[7574, 7486, 7487, 7488],
    girdle=[13394, 13321, 13303],
    pelvis=[16585],
    skull=[
        9613,
        52734,
        52735,
        52736,
        52737,
        52740,
        52741,
        52745,
        52746,
        52747,
        52748,
        9710,
        9711,
        54736,
    ],
    erector=[77177, 77178, 77179],
    trap=[32555, 32556, 32557],
    rhomboid=[13379, 13380],
    skin=[7163],
)


def parse(data):
    v = np.fromstring(
        b" ".join(l[2:] for l in data.splitlines() if l.startswith(b"v ")), sep=" ", dtype="f"
    ).reshape(-1, 3)
    f = (
        np.fromstring(
            re.sub(rb"//\d+", b"", b" ".join(l[2:] for l in data.splitlines() if l.startswith(b"f "))),
            sep=" ",
            dtype="i",
        ).reshape(-1, 3)
        - 1
    )
    assert f.min() >= 0 and f.max() < len(v)
    return v, f


def extract():
    CACHE.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)
    names = {
        a: c
        for a, b, c in (
            l.split("\t") for l in (SRC / "isa_parts_list_e.txt").read_text().splitlines()[1:]
        )
    }
    parts = [l.split("\t") for l in (SRC / "isa_element_parts.txt").read_text().splitlines()[1:]]
    table = {}
    with zipfile.ZipFile(SRC / "isa_BP3D_4.0_obj_99.zip") as archive:
        files = {Path(i).stem: i for i in archive.namelist() if i.endswith(".obj")}
        for kind, ids in groups.items():
            for concept in ids:
                for k, name, elem in parts:
                    if k != f"FMA{concept}" or elem in table:
                        continue
                    assert name == names[k]
                    path = CACHE / (elem + ".obj")
                    data = archive.read(files[elem])
                    path.write_bytes(data)
                    hdr = data[:950].decode("utf8", errors="ignore")
                    idx = re.search(r"^# Concept ID : (FMA\d+)", hdr, re.MULTILINE)
                    fid = idx[1] if idx and idx[1] in names else k
                    assert any(row[0] == fid and row[2] == elem for row in parts)
                    v, f = parse(data)
                    np.savez(CACHE / (elem + ".npz"), v=v, f=f)
                    table[elem] = dict(
                        kind=kind, fid=fid, name=names[fid], z=float(np.mean(v[:, 2])), faces=len(f)
                    )
            print(
                kind,
                sum(p["kind"] == kind for p in table.values()),
                sum(p["faces"] for p in table.values() if p["kind"] == kind),
            )
    (CACHE / "index.json").write_text(json.dumps(table, indent=1))
    lines = [
        "# BodyParts3D 4.0 · 사용 부위",
        "",
        "제공된 is_a 계층 두 표와 ZIP의 OBJ를 대조했다. 같은 파일이 여러 상위 개념에 속해도 한 번만 사용했다. 위치는 원본 정점 높이 Z의 평균(mm)이다.",
        "",
        "- C1 atlas와 C2 axis 포함 경추 7개, 흉추 12개, 요추 5개, 통합 천골 1개다. 천골 안의 분절은 분리하지 않았다.",
        "- 추간판 23개를 사용했다. C1–C2에 별도 판을 추가하지 않았다. T12라는 전용 판 이름은 없다. FJ3211은 FMA10446의 일반 판으로, FJ3210과 FJ3212 사이에 있고 T12 하단과 L1 상단에 걸쳐 있어 T12–L1로 추정했다.",
        "- FJ1543과 FJ1543M은 극근의 상부 요소로 묶여 있다. 별도 세부 명칭은 부여하지 않았다.",
        "- **광배근 누락**. 제공된 두 목록과 ZIP 내 헤더에서 latissimus dorsi에 대응하는 요소를 확인할 수 없었다. 다른 부위를 복제하거나 대체 형상을 만들지 않았다.",
        "- 쇄골·위팔뼈와 흉골도 어깨와 흉곽 위치를 위해 포함했다. 머리 전면과 골반 아래는 렌더에서 감쇠한다.",
        "",
        "|분류|영문명|FMA|OBJ|Z mm|",
        "|---|---|---|---|---:|",
    ]
    for e, p in sorted(table.items(), key=lambda i: (list(groups).index(i[1]["kind"]), -i[1]["z"])):
        lines.append("|{kind}|{name}|{fid}|" + e + ".obj|{z:.1f}|")
        lines[-1] = lines[-1].format(**p)
    (OUT / "PARTS.md").write_text("\n".join(lines) + "\n")


def load():
    parts = json.loads((CACHE / "index.json").read_text())
    for e, p in parts.items():
        with np.load(CACHE / (e + ".npz")) as d:
            p.update(v=d["v"], f=d["f"])
    return parts


if __name__ == "__main__":
    extract()
