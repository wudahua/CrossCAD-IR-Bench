"""Headless OCCT worker executed inside an isolated FreeCADCmd subprocess.

DO NOT import this module from the host Python process.
"""

from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path
from typing import Any

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(line_buffering=True)
    except Exception:
        pass

import FreeCAD  # noqa: E402
import Part  # noqa: E402


def _load_shape(path_str: str) -> tuple[Any, list[str]]:
    path = Path(path_str)
    suffix = path.suffix.lower()
    notes: list[str] = []
    if suffix == ".fcstd":
        doc = FreeCAD.openDocument(str(path))
        try:
            shapes = []
            meta_name = doc.Meta.get("crosscad_result_object") if hasattr(doc, "Meta") else None
            if meta_name:
                target = doc.getObject(meta_name)
                if target is not None and hasattr(target, "Shape") and not target.Shape.isNull():
                    shapes.append(target.Shape.copy())
            if not shapes:
                for obj in doc.Objects:
                    if obj.TypeId.startswith(("Sketcher::", "PartDesign::Plane", "PartDesign::Line", "PartDesign::Point", "App::Origin", "App::Line", "App::Plane")):
                        continue
                    if hasattr(obj, "Shape") and not obj.Shape.isNull():
                        # Skip intermediate PartDesign features that are not Body Tip
                        if obj.TypeId.startswith("PartDesign::") and obj.TypeId != "PartDesign::Body":
                            continue
                        vis = True
                        try:
                            if hasattr(obj, "InList") and any(p.TypeId == "PartDesign::Body" for p in obj.InList):
                                vis = False
                        except Exception:
                            pass
                        if vis:
                            shapes.append(obj.Shape.copy())
            if not shapes:
                for obj in doc.Objects:
                    if hasattr(obj, "Shape") and not obj.Shape.isNull() and obj.TypeId != "Sketcher::SketchObject":
                        shapes.append(obj.Shape.copy())
            if not shapes:
                raise RuntimeError(f"No valid B-Rep shapes found in {path.name}")
            if len(shapes) == 1:
                return shapes[0], notes
            return Part.makeCompound(shapes), notes
        finally:
            FreeCAD.closeDocument(doc.Name)
    if suffix in (".step", ".stp"):
        sh = Part.Shape()
        sh.read(str(path))
        if sh.isNull():
            raise RuntimeError(f"Failed to read STEP shape from {path.name}")
        return sh, notes
    if suffix == ".brep":
        sh = Part.Shape()
        sh.read(str(path))
        if sh.isNull():
            raise RuntimeError(f"Failed to read BREP shape from {path.name}")
        return sh, notes
    raise ValueError(f"Unsupported shape format: {suffix}")


def _count_boundary_loops(shape: Any) -> tuple[int, int]:
    """Return (boundary_edge_count, boundary_loop_count)."""
    boundary_edges = []
    for edge in shape.Edges:
        try:
            if getattr(edge, "isDegenerated", lambda: False)() or edge.Length <= 1e-9:
                continue
        except Exception:
            continue
        try:
            faces = shape.ancestorsOfType(edge, Part.Face)
        except Exception:
            faces = []
        if len(faces) == 1:
            boundary_edges.append(edge)
    if not boundary_edges:
        return 0, 0

    # Connected components of boundary edges by vertex hash proximity
    adj: dict[int, set[int]] = {i: set() for i in range(len(boundary_edges))}
    vkey_to_edges: dict[tuple[int, int, int], list[int]] = {}
    for idx, edge in enumerate(boundary_edges):
        for vtx in edge.Vertexes:
            key = (round(vtx.X * 1e4), round(vtx.Y * 1e4), round(vtx.Z * 1e4))
            vkey_to_edges.setdefault(key, []).append(idx)
    for idxs in vkey_to_edges.values():
        for i in idxs:
            for j in idxs:
                if i != j:
                    adj[i].add(j)
    visited: set[int] = set()
    loops = 0
    for i in range(len(boundary_edges)):
        if i in visited:
            continue
        loops += 1
        stack = [i]
        while stack:
            cur = stack.pop()
            if cur in visited:
                continue
            visited.add(cur)
            stack.extend(adj[cur] - visited)
    return len(boundary_edges), loops


def _count_connected_components(shape: Any) -> int:
    faces = list(shape.Faces)
    if not faces:
        return 0
    if len(faces) == 1:
        return 1
    parent = list(range(len(faces)))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb

    face_id_by_hash = {f.hashCode(): i for i, f in enumerate(faces)}
    for edge in shape.Edges:
        try:
            adj_faces = shape.ancestorsOfType(edge, Part.Face)
        except Exception:
            continue
        idxs = [face_id_by_hash[f.hashCode()] for f in adj_faces if f.hashCode() in face_id_by_hash]
        for k in range(1, len(idxs)):
            union(idxs[0], idxs[k])
    return len({find(i) for i in range(len(faces))})


def _shape_metrics(shape: Any) -> dict[str, Any]:
    solids = list(shape.Solids)
    shells = list(shape.Shells)
    closed_shells = 0
    open_shells = 0
    for sh in shells:
        try:
            if sh.isClosed():
                closed_shells += 1
            else:
                open_shells += 1
        except Exception:
            open_shells += 1
    vol_mm3 = float(sum(s.Volume for s in solids)) if solids else 0.0
    area_mm2 = float(shape.Area)
    try:
        if solids:
            com = shape.CenterOfMass
        else:
            total_area = 0.0
            wx = wy = wz = 0.0
            for face in shape.Faces:
                fa = float(face.Area)
                if fa > 1e-12:
                    fc = face.CenterOfMass
                    wx += fc.x * fa
                    wy += fc.y * fa
                    wz += fc.z * fa
                    total_area += fa
            if total_area > 0.0:
                com = FreeCAD.Vector(wx / total_area, wy / total_area, wz / total_area)
            elif shells:
                com = shells[0].CenterOfMass
            else:
                com = FreeCAD.Vector(0, 0, 0)
    except Exception:
        com = FreeCAD.Vector(0, 0, 0)
    bb = shape.optimalBoundingBox()
    b_edges, b_loops = _count_boundary_loops(shape)
    return {
        "volume_m3": round(vol_mm3 * 1e-9, 12),
        "surface_area_m2": round(area_mm2 * 1e-6, 12),
        "center_of_mass_m": [round(com.x * 1e-3, 9), round(com.y * 1e-3, 9), round(com.z * 1e-3, 9)],
        "tight_bbox_m": {
            "min": [round(bb.XMin * 1e-3, 9), round(bb.YMin * 1e-3, 9), round(bb.ZMin * 1e-3, 9)],
            "max": [round(bb.XMax * 1e-3, 9), round(bb.YMax * 1e-3, 9), round(bb.ZMax * 1e-3, 9)],
        },
        "solid_count": len(solids),
        "shell_count": len(shells),
        "closed_shell_count": closed_shells,
        "open_shell_count": open_shells,
        "face_count": len(shape.Faces),
        "edge_count": len(shape.Edges),
        "boundary_edge_count": b_edges,
        "boundary_loop_count": b_loops,
        "connected_component_count": _count_connected_components(shape),
    }


def _sample_points_on_shape(shape: Any, n_samples: int, seed: int = 20261231) -> list[Any]:
    """Area-weighted deterministic point sampling over shape faces via tessellation."""
    rng = random.Random(seed)
    tris_pool: list[tuple[float, Any, Any, Any]] = []
    total_area = 0.0
    for face in shape.Faces:
        f_area = float(face.Area)
        if f_area <= 1e-12:
            continue
        deflection = max(0.05, math.sqrt(f_area) * 0.02)
        try:
            verts, tris = face.tessellate(deflection)
        except Exception:
            continue
        for i0, i1, i2 in tris:
            p0, p1, p2 = verts[i0], verts[i1], verts[i2]
            ta = 0.5 * (p1 - p0).cross(p2 - p0).Length
            if ta <= 1e-12:
                continue
            total_area += ta
            tris_pool.append((total_area, p0, p1, p2))
    if not tris_pool or total_area <= 0.0:
        return []

    pts = []
    import bisect

    cum_areas = [t[0] for t in tris_pool]
    for _ in range(max(1, n_samples)):
        r = rng.random() * total_area
        idx = bisect.bisect_left(cum_areas, r)
        if idx >= len(tris_pool):
            idx = len(tris_pool) - 1
        _, p0, p1, p2 = tris_pool[idx]
        u = math.sqrt(rng.random())
        v = rng.random()
        w0 = 1.0 - u
        w1 = u * (1.0 - v)
        w2 = u * v
        pts.append(p0 * w0 + p1 * w1 + p2 * w2)
    return pts


def _percentile(sorted_vals: list[float], q: float) -> float:
    if not sorted_vals:
        return 0.0
    pos = (len(sorted_vals) - 1) * q
    lo = int(math.floor(pos))
    hi = min(lo + 1, len(sorted_vals) - 1)
    frac = pos - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


def _directional_distances(src: Any, dst: Any, n_samples: int, seed: int) -> dict[str, Any]:
    pts = _sample_points_on_shape(src, n_samples, seed=seed)
    if not pts:
        return {
            "sample_count": 0,
            "median_mm": None,
            "p95_mm": None,
            "max_mm": None,
            "worst_point_mm": None,
        }
    dists: list[float] = []
    max_d = -1.0
    worst_pt: list[float] | None = None
    for p in pts:
        d = float(Part.Vertex(p).distToShape(dst)[0])
        dists.append(d)
        if d > max_d:
            max_d = d
            worst_pt = [round(p.x, 6), round(p.y, 6), round(p.z, 6)]
    dists.sort()
    return {
        "sample_count": len(dists),
        "median_mm": round(_percentile(dists, 0.5), 6),
        "p95_mm": round(_percentile(dists, 0.95), 6),
        "max_mm": round(max_d, 6),
        "worst_point_mm": worst_pt,
    }


def _seam_check(shape: Any, stations: int = 16) -> dict[str, Any]:
    """Evaluate G0/G1/G2 continuity across shared internal edges (filtering degenerate edges)."""
    shared_edges = []
    for edge in shape.Edges:
        try:
            if getattr(edge, "isDegenerated", lambda: False)() or edge.Length <= 1e-9:
                continue
        except Exception:
            continue
        try:
            faces = shape.ancestorsOfType(edge, Part.Face)
        except Exception:
            continue
        if len(faces) == 2:
            shared_edges.append((edge, faces[0], faces[1]))

    if not shared_edges:
        return {
            "shared_edge_count": 0,
            "sampled_stations": 0,
            "coverage_ratio": 0.0,
            "g0_max_gap_mm": None,
            "g1_max_angle_deg": None,
            "g2_max_curvature_diff": "UNKNOWN",
        }

    total_expected = len(shared_edges) * stations
    g0_vals: list[float] = []
    g1_vals: list[float] = []
    g2_vals: list[float] = []
    g2_failed = False

    for edge, f1, f2 in shared_edges:
        try:
            pts = edge.discretize(Number=max(2, stations))
        except Exception:
            continue
        for p in pts:
            try:
                u1, v1 = f1.Surface.parameter(p)
                u2, v2 = f2.Surface.parameter(p)
                q1 = f1.valueAt(u1, v1)
                q2 = f2.valueAt(u2, v2)
                g0_vals.append(float((q1 - q2).Length))
                n1 = f1.normalAt(u1, v1)
                n2 = f2.normalAt(u2, v2)
                cos_a = max(-1.0, min(1.0, float(n1.dot(n2))))
                g1_vals.append(math.degrees(math.acos(cos_a)))
                try:
                    c1 = f1.curvatureAt(u1, v1)
                    c2 = f2.curvatureAt(u2, v2)
                    g2_vals.append(max(abs(float(c1[0]) - float(c2[0])), abs(float(c1[1]) - float(c2[1]))))
                except Exception:
                    g2_failed = True
            except Exception:
                continue

    return {
        "shared_edge_count": len(shared_edges),
        "sampled_stations": len(g0_vals),
        "coverage_ratio": round(len(g0_vals) / total_expected, 6) if total_expected > 0 else 0.0,
        "g0_max_gap_mm": round(max(g0_vals), 6) if g0_vals else None,
        "g1_max_angle_deg": round(max(g1_vals), 6) if g1_vals else None,
        "g2_max_curvature_diff": (
            "UNKNOWN" if (g2_failed or not g2_vals) else round(max(g2_vals), 6)
        ),
    }


def run_job(job_path: str) -> None:
    job = json.loads(Path(job_path).read_text(encoding="utf-8"))
    ref_shape, ref_notes = _load_shape(job["ref"])
    test_shape, test_notes = _load_shape(job["test"])
    n_samples = int(job.get("samples", 1024))
    seed = int(job.get("seed", 20261231))

    ref_metrics = _shape_metrics(ref_shape)
    test_metrics = _shape_metrics(test_shape)
    r2t = _directional_distances(ref_shape, test_shape, n_samples, seed)
    t2r = _directional_distances(test_shape, ref_shape, n_samples, seed + 1)

    p95_candidates = [x for x in (r2t["p95_mm"], t2r["p95_mm"]) if x is not None]
    max_candidates = [x for x in (r2t["max_mm"], t2r["max_mm"]) if x is not None]

    result: dict[str, Any] = {
        "ok": True,
        "freecad_version": ".".join(FreeCAD.Version()[:3]),
        "occt_version": getattr(Part, "OCC_VERSION", "unknown"),
        "samples_requested": n_samples,
        "ref_metrics": ref_metrics,
        "test_metrics": test_metrics,
        "distance": {
            "ref_to_test": r2t,
            "test_to_ref": t2r,
            "symmetric_p95_mm": round(max(p95_candidates), 6) if p95_candidates else None,
            "symmetric_max_mm": round(max(max_candidates), 6) if max_candidates else None,
        },
        "notes": ref_notes + test_notes,
    }
    if job.get("seam_check"):
        result["seam_continuity"] = _seam_check(
            test_shape, stations=int(job.get("seam_stations", 16))
        )
    Path(job["out"]).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    run_job(sys.argv[-1])
