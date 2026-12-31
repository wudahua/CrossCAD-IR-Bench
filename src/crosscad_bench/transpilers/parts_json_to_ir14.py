"""Shared transpiler for the normalized `parts` reconstruction JSON format.

Used by public Hugging Face mirrors of DeepCAD (`TruongSinhAI/deepcad_prompt_json`)
and Fusion 360 Gallery (`chandar-lab/Fusion360-ds`).
"""

from __future__ import annotations

import math
import re
from typing import Any

from .errors import DirtySourceDataError, ProtocolSemanticGapError, TranspilerGapError

DEFAULT_PARTS_SCALE_TO_M = 0.1
_PART_NUM_RE = re.compile(r"(\d+)$")


def _sort_numbered_keys(mapping: dict[str, Any]) -> list[tuple[str, Any]]:
    def _key(item: tuple[str, Any]) -> tuple[int, str]:
        m = _PART_NUM_RE.search(str(item[0]))
        return (int(m.group(1)) if m else 10**9, str(item[0]))

    return sorted(mapping.items(), key=_key)


def _norm(v: tuple[float, float, float]) -> float:
    return math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])


def _dot(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _euler_deg_to_frame(
    euler_deg: list[float],
    translation: list[float],
    scale: float,
) -> dict[str, list[float]]:
    if len(euler_deg) != 3 or len(translation) != 3:
        raise DirtySourceDataError("degenerate_frame", "coordinate_system requires 3 Euler angles and 3D translation.")
    # Standard XYZ extrinsic / ZYX intrinsic degree angles -> orthonormal frame
    rx, ry, rz = (math.radians(float(a)) for a in euler_deg)
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    # R = Rz @ Ry @ Rx
    x_raw = (cz * cy, sz * cy, -sy)
    y_raw = (cz * sy * sx - sz * cx, sz * sy * sx + cz * cx, cy * sx)
    nx = _norm(x_raw)
    if nx <= 1e-12:
        raise DirtySourceDataError("degenerate_frame", "Sketch frame xdir has zero length.")
    xdir = (x_raw[0] / nx, x_raw[1] / nx, x_raw[2] / nx)
    proj = _dot(y_raw, xdir)
    y_orth = (y_raw[0] - xdir[0] * proj, y_raw[1] - xdir[1] * proj, y_raw[2] - xdir[2] * proj)
    ny = _norm(y_orth)
    if ny <= 1e-12:
        raise DirtySourceDataError("degenerate_frame", "Sketch frame axes are collinear.")
    ydir = (y_orth[0] / ny, y_orth[1] / ny, y_orth[2] / ny)
    return {
        "origin": [round(float(translation[i]) * scale, 9) for i in range(3)],
        "xdir": [round(c, 9) for c in xdir],
        "ydir": [round(c, 9) for c in ydir],
    }


def _map_parts_curve(cname: str, curve: dict[str, Any], scale: float) -> dict[str, Any]:
    if not isinstance(curve, dict):
        raise DirtySourceDataError("degenerate_primitive", f"Invalid curve entry {cname!r}.")
    lower = cname.lower()
    if lower.startswith("line") or ("Start Point" in curve and "End Point" in curve and "Mid Point" not in curve):
        p1 = curve.get("Start Point")
        p2 = curve.get("End Point")
        if not (isinstance(p1, list) and len(p1) == 2 and isinstance(p2, list) and len(p2) == 2):
            raise DirtySourceDataError("degenerate_primitive", f"Malformed line curve {cname!r}.")
        x1, y1 = float(p1[0]) * scale, float(p1[1]) * scale
        x2, y2 = float(p2[0]) * scale, float(p2[1]) * scale
        if math.hypot(x2 - x1, y2 - y1) <= 1e-9:
            raise DirtySourceDataError("degenerate_primitive", f"Zero-length line {cname!r}.")
        return {
            "kind": "line",
            "x1": round(x1, 9),
            "y1": round(y1, 9),
            "x2": round(x2, 9),
            "y2": round(y2, 9),
        }
    if lower.startswith("circle") or ("Center" in curve and "Radius" in curve):
        c = curve.get("Center")
        r_raw = curve.get("Radius")
        if not (isinstance(c, list) and len(c) == 2 and isinstance(r_raw, (int, float))):
            raise DirtySourceDataError("degenerate_primitive", f"Malformed circle curve {cname!r}.")
        r = float(r_raw) * scale
        if r <= 1e-9:
            raise DirtySourceDataError("degenerate_primitive", f"Non-positive circle radius={r}.")
        return {
            "kind": "circle",
            "cx": round(float(c[0]) * scale, 9),
            "cy": round(float(c[1]) * scale, 9),
            "radius": round(r, 9),
        }
    if lower.startswith("arc") or ("Start Point" in curve and "Mid Point" in curve and "End Point" in curve):
        p1 = curve.get("Start Point")
        pm = curve.get("Mid Point")
        p2 = curve.get("End Point")
        if not (
            isinstance(p1, list)
            and len(p1) == 2
            and isinstance(pm, list)
            and len(pm) == 2
            and isinstance(p2, list)
            and len(p2) == 2
        ):
            raise DirtySourceDataError("incomplete_arc", f"Malformed arc curve {cname!r}.")
        x1, y1 = float(p1[0]) * scale, float(p1[1]) * scale
        xm, ym = float(pm[0]) * scale, float(pm[1]) * scale
        x2, y2 = float(p2[0]) * scale, float(p2[1]) * scale
        denom = 2.0 * (x1 * (ym - y2) + xm * (y2 - y1) + x2 * (y1 - ym))
        if abs(denom) <= 1e-12:
            raise DirtySourceDataError("degenerate_primitive", f"Collinear/degenerate arc {cname!r}.")
        return {
            "kind": "arc_3point",
            "x1": round(x1, 9),
            "y1": round(y1, 9),
            "xm": round(xm, 9),
            "ym": round(ym, 9),
            "x2": round(x2, 9),
            "y2": round(y2, 9),
        }
    raise TranspilerGapError("unsupported_parts_curve", f"Unsupported curve key in parts JSON: {cname!r}")


def _extract_parts_profile(sketch: dict[str, Any], scale: float) -> list[dict[str, Any]]:
    if not isinstance(sketch, dict) or not sketch:
        raise DirtySourceDataError("empty_sketch", "Part sketch is empty.")
    faces = _sort_numbered_keys(sketch)
    if len(faces) > 1:
        # Multi-face sketch region selection cannot be losslessly reduced to a single IR profile.
        raise ProtocolSemanticGapError(
            "multi_region_subloop",
            f"Sketch contains {len(faces)} distinct face regions requiring sub-loop selection.",
        )
    primitives: list[dict[str, Any]] = []
    for _fname, face in faces:
        if not isinstance(face, dict):
            continue
        for _lname, loop in _sort_numbered_keys(face):
            if not isinstance(loop, dict):
                continue
            for cname, curve in _sort_numbered_keys(loop):
                primitives.append(_map_parts_curve(cname, curve, scale))
    if not primitives:
        raise DirtySourceDataError("empty_sketch", "Part sketch produced zero valid curves.")
    return primitives


def transpile_parts_json(
    data: dict[str, Any],
    *,
    source_format: str,
    scale_to_m: float = DEFAULT_PARTS_SCALE_TO_M,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Convert normalized `parts` reconstruction JSON into `(crosscad-ir/1.4, metadata)`."""
    parts = data.get("parts")
    if not isinstance(parts, dict) or not parts:
        raise DirtySourceDataError("missing_sequence", f"{source_format} JSON missing non-empty 'parts'.")

    nodes: list[dict[str, Any]] = []
    step_idx = 0
    has_solid = False
    two_sides_splits = 0
    prev_body_id: str | None = None

    for _pname, part in _sort_numbered_keys(parts):
        if not isinstance(part, dict):
            raise DirtySourceDataError("invalid_json_root", f"Malformed part entry {_pname!r}.")
        cs = part.get("coordinate_system") or {}
        euler = cs.get("Euler Angles") or [0.0, 0.0, 0.0]
        trans = cs.get("Translation Vector") or [0.0, 0.0, 0.0]
        frame = _euler_deg_to_frame(euler, trans, scale_to_m)
        profile = _extract_parts_profile(part.get("sketch") or {}, scale_to_m)
        ext = part.get("extrusion") or {}
        if not isinstance(ext, dict):
            raise DirtySourceDataError("missing_sequence", f"Part {_pname!r} missing extrusion dict.")

        d_fwd = float(ext.get("extrude_depth_towards_normal", 0.0)) * scale_to_m
        d_opp = float(ext.get("extrude_depth_opposite_normal", 0.0)) * scale_to_m
        op_raw = str(ext.get("operation") or "NewBodyFeatureOperation")
        if op_raw in ("NewBodyFeatureOperation", "JoinFeatureOperation"):
            ir_op = "boss"
        elif op_raw == "CutFeatureOperation":
            ir_op = "cut"
        elif op_raw == "IntersectFeatureOperation":
            ir_op = "intersect"
        else:
            raise TranspilerGapError("unsupported_parts_op", f"Unsupported operation: {op_raw!r}")

        step_idx += 1
        sk_id = f"sk_{step_idx}"
        normal = [
            round(frame["xdir"][1] * frame["ydir"][2] - frame["xdir"][2] * frame["ydir"][1], 9),
            round(frame["xdir"][2] * frame["ydir"][0] - frame["xdir"][0] * frame["ydir"][2], 9),
            round(frame["xdir"][0] * frame["ydir"][1] - frame["xdir"][1] * frame["ydir"][0], 9),
        ]
        sk_node = {
            "id": sk_id,
            "type": "sketch",
            "ref": {"plane": {"origin": frame["origin"], "normal": normal}},
            "frame": frame,
            "profile": profile,
        }

        if abs(d_fwd) <= 1e-9 and abs(d_opp) <= 1e-9:
            raise DirtySourceDataError("zero_extrude_depth", f"Part {_pname!r} has zero extrusion depth.")

        if abs(d_fwd) > 1e-9 and abs(d_opp) > 1e-9:
            if abs(abs(d_fwd) - abs(d_opp)) <= 1e-6:
                nodes.append(sk_node)
                ex_id = f"ex_{step_idx}"
                ex_node: dict[str, Any] = {
                    "id": ex_id,
                    "type": "extrude",
                    "sketch": sk_id,
                    "operation": "boss" if ir_op == "intersect" else ir_op,
                    "end": "mid_plane",
                    "depth": round(abs(d_fwd) + abs(d_opp), 9),
                    "reversed": False,
                }
                if ir_op == "intersect":
                    if prev_body_id is None:
                        raise DirtySourceDataError("intersect_without_base_body", f"Intersect {_pname} has no prior body.")
                    ex_node["merge_result"] = False
                    nodes.append(ex_node)
                    cmb_id = f"cmb_{step_idx}"
                    nodes.append({
                        "id": cmb_id,
                        "type": "combine",
                        "combine_type": "common",
                        "main_body": prev_body_id,
                        "tool_bodies": [ex_id],
                    })
                    prev_body_id = cmb_id
                else:
                    nodes.append(ex_node)
                    prev_body_id = ex_id
                has_solid = True
            elif op_raw == "NewBodyFeatureOperation" and not has_solid:
                nodes.append(sk_node)
                nodes.append({
                    "id": f"ex_{step_idx}a",
                    "type": "extrude",
                    "sketch": sk_id,
                    "operation": "boss",
                    "end": "blind",
                    "depth": round(abs(d_fwd), 9),
                    "reversed": d_fwd < 0.0,
                })
                nodes.append({**sk_node, "id": f"sk_{step_idx}b"})
                nodes.append({
                    "id": f"ex_{step_idx}b",
                    "type": "extrude",
                    "sketch": f"sk_{step_idx}b",
                    "operation": "boss",
                    "end": "blind",
                    "depth": round(abs(d_opp), 9),
                    "reversed": d_opp >= 0.0,
                })
                two_sides_splits += 1
                prev_body_id = f"ex_{step_idx}b"
                has_solid = True
            else:
                raise ProtocolSemanticGapError(
                    "two_sides_asymmetric_extrude",
                    f"Asymmetric two-side {op_raw} ({_pname}) cannot be losslessly lowered to crosscad-ir/1.4.",
                )
        else:
            depth = d_fwd if abs(d_fwd) > 1e-9 else -d_opp
            nodes.append(sk_node)
            ex_id = f"ex_{step_idx}"
            ex_node = {
                "id": ex_id,
                "type": "extrude",
                "sketch": sk_id,
                "operation": "boss" if ir_op == "intersect" else ir_op,
                "end": "blind",
                "depth": round(abs(depth), 9),
                "reversed": depth < 0.0,
            }
            if ir_op == "intersect":
                if prev_body_id is None:
                    raise DirtySourceDataError("intersect_without_base_body", f"Intersect {_pname} has no prior body.")
                ex_node["merge_result"] = False
                nodes.append(ex_node)
                cmb_id = f"cmb_{step_idx}"
                nodes.append({
                    "id": cmb_id,
                    "type": "combine",
                    "combine_type": "common",
                    "main_body": prev_body_id,
                    "tool_bodies": [ex_id],
                })
                prev_body_id = cmb_id
            else:
                nodes.append(ex_node)
                prev_body_id = ex_id
            has_solid = True

    graph: dict[str, Any] = {
        "schema_version": "crosscad-ir/1.4",
        "units": "meters",
        "extrude_direction_basis": "sketch_frame",
        "nodes": nodes,
    }
    meta = {
        "source_format": source_format,
        "schema_variant": "parts_json",
        "scale_to_m": scale_to_m,
        "feature_count": step_idx,
        "two_sides_splits": two_sides_splits,
    }
    return graph, meta
