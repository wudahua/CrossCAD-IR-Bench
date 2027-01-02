"""Transpiler from DeepCAD `cad_json` feature sequences to `crosscad-ir/1.4`.

Implements blueprint section 3.1:
- Uniform `scale_to_m = 0.1` mapping normalized `[-1, 1]` boxes to `+/-100 mm`.
- Orthonormalized local sketch `frame` from `(theta, phi, gamma)` or explicit axes.
- `Line` -> `line`, `Arc` -> `arc_3point`, `Circle` -> `circle`.
- `NewBody`/`Join` -> `boss`, `Cut` -> `cut`, `Intersect` -> `boss(merge_result=False)` + `combine(common)`.
- `OneSide` -> `blind`, `Symmetric` -> `mid_plane`.
- `TwoSides` (asymmetric) -> split into two opposite `blind` extrudes when it is the
  initial standalone solid body creation; otherwise raises `ProtocolSemanticGapError`
  (`two_sides_asymmetric_extrude`) for RFC-004 evidence.
"""

from __future__ import annotations

import math
from typing import Any

from .errors import DirtySourceDataError, ProtocolSemanticGapError, TranspilerGapError

DEFAULT_SCALE_TO_M = 0.1
ORTHO_TOL = 1e-6


def _norm(v: tuple[float, float, float]) -> float:
    return math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])


def _dot(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _scale(v: tuple[float, float, float], s: float) -> tuple[float, float, float]:
    return (v[0] * s, v[1] * s, v[2] * s)


def _sub(a: tuple[float, float, float], b: tuple[float, float, float]) -> tuple[float, float, float]:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _round_vec(v: tuple[float, float, float]) -> list[float]:
    return [round(float(v[0]), 9), round(float(v[1]), 9), round(float(v[2]), 9)]


def euler_to_frame(
    theta: float,
    phi: float,
    gamma: float,
    origin_m: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> dict[str, list[float]]:
    """Construct and Gram-Schmidt orthonormalize a local sketch frame from DeepCAD Euler angles."""
    ct, st = math.cos(theta), math.sin(theta)
    cp, sp = math.cos(phi), math.sin(phi)
    cg, sg = math.cos(gamma), math.sin(gamma)

    # Z-Y-Z rotation matrix columns -> local X and Y axes in world space.
    # Matches standard DeepCAD `euler_angles_to_matrix` convention.
    x_raw = (
        ct * cp * cg - sp * sg,
        st * cp * cg + cp * 0.0 + ct * 0.0 + (st * 0.0) if False else (ct * sg + sp * cp * cg),
        -cp * 0.0 + st * cg,
    )
    # Use clean explicit R = Rz(theta) @ Ry(phi) @ Rz(gamma):
    x_raw = (
        ct * cp * cg - st * sg,
        st * cp * cg + ct * sg,
        -sp * cg,
    )
    y_raw = (
        -ct * cp * sg - st * cg,
        -st * cp * sg + ct * cg,
        sp * sg,
    )
    return orthonormalize_frame(origin_m, x_raw, y_raw)


def orthonormalize_frame(
    origin_m: tuple[float, float, float],
    x_raw: tuple[float, float, float],
    y_raw: tuple[float, float, float],
) -> dict[str, list[float]]:
    """Apply Gram-Schmidt orthonormalization and assert unit/orthogonal tolerances."""
    nx = _norm(x_raw)
    if nx <= 1e-12:
        raise DirtySourceDataError("degenerate_frame", "Sketch frame xdir has zero length.")
    xdir = _scale(x_raw, 1.0 / nx)
    proj = _dot(y_raw, xdir)
    y_orth = _sub(y_raw, _scale(xdir, proj))
    ny = _norm(y_orth)
    if ny <= 1e-12:
        raise DirtySourceDataError("degenerate_frame", "Sketch frame xdir and ydir are collinear.")
    ydir = _scale(y_orth, 1.0 / ny)
    if abs(_norm(xdir) - 1.0) > ORTHO_TOL or abs(_norm(ydir) - 1.0) > ORTHO_TOL:
        raise DirtySourceDataError("frame_not_unit", "Orthonormalized sketch axes failed unit norm check.")
    if abs(_dot(xdir, ydir)) > ORTHO_TOL:
        raise DirtySourceDataError("frame_not_orthogonal", "Orthonormalized sketch axes are not orthogonal.")
    return {
        "origin": _round_vec(origin_m),
        "xdir": _round_vec(xdir),
        "ydir": _round_vec(ydir),
    }


def _pt2(obj: dict[str, Any], scale: float) -> tuple[float, float]:
    return (float(obj["x"]) * scale, float(obj["y"]) * scale)


def _map_curve(curve: dict[str, Any], scale: float) -> dict[str, Any]:
    ctype = curve.get("type")
    if ctype == "Line3D":
        x1, y1 = _pt2(curve["start_point"], scale)
        x2, y2 = _pt2(curve["end_point"], scale)
        if math.hypot(x2 - x1, y2 - y1) <= 1e-9:
            raise DirtySourceDataError("degenerate_primitive", "Zero-length Line3D in DeepCAD sketch.")
        return {
            "kind": "line",
            "x1": round(x1, 9),
            "y1": round(y1, 9),
            "x2": round(x2, 9),
            "y2": round(y2, 9),
        }
    if ctype == "Circle3D":
        cx, cy = _pt2(curve["center_point"], scale)
        r = float(curve["radius"]) * scale
        if r <= 1e-9:
            raise DirtySourceDataError("degenerate_primitive", f"Non-positive Circle3D radius={r}.")
        return {
            "kind": "circle",
            "cx": round(cx, 9),
            "cy": round(cy, 9),
            "radius": round(r, 9),
        }
    if ctype == "Arc3D":
        if all(k in curve for k in ("start_point", "mid_point", "end_point")):
            x1, y1 = _pt2(curve["start_point"], scale)
            xm, ym = _pt2(curve["mid_point"], scale)
            x2, y2 = _pt2(curve["end_point"], scale)
        elif all(k in curve for k in ("center_point", "radius", "start_angle", "end_angle")):
            cx, cy = _pt2(curve["center_point"], scale)
            r = float(curve["radius"]) * scale
            if r <= 1e-9:
                raise DirtySourceDataError("degenerate_primitive", f"Non-positive Arc3D radius={r}.")
            a1 = float(curve["start_angle"])
            a2 = float(curve["end_angle"])
            if abs(a2 - a1) <= 1e-9:
                raise DirtySourceDataError("degenerate_primitive", "Zero-sweep Arc3D in DeepCAD sketch.")
            am = 0.5 * (a1 + a2)
            x1, y1 = cx + r * math.cos(a1), cy + r * math.sin(a1)
            xm, ym = cx + r * math.cos(am), cy + r * math.sin(am)
            x2, y2 = cx + r * math.cos(a2), cy + r * math.sin(a2)
        else:
            raise DirtySourceDataError("incomplete_arc", "Arc3D missing start/mid/end or center/radius/angles.")
        denom = 2.0 * (x1 * (ym - y2) + xm * (y2 - y1) + x2 * (y1 - ym))
        if abs(denom) <= 1e-12:
            raise DirtySourceDataError("degenerate_primitive", "Collinear/degenerate Arc3D points.")
        return {
            "kind": "arc_3point",
            "x1": round(x1, 9),
            "y1": round(y1, 9),
            "xm": round(xm, 9),
            "ym": round(ym, 9),
            "x2": round(x2, 9),
            "y2": round(y2, 9),
        }
    raise TranspilerGapError("unsupported_deepcad_curve", f"Unsupported DeepCAD curve type: {ctype!r}")


def _extract_sketch_frame(sketch_entity: dict[str, Any], scale: float) -> dict[str, list[float]]:
    tf = sketch_entity.get("transform") or {}
    origin_raw = tf.get("origin") or {"x": 0.0, "y": 0.0, "z": 0.0}
    origin_m = (
        float(origin_raw.get("x", 0.0)) * scale,
        float(origin_raw.get("y", 0.0)) * scale,
        float(origin_raw.get("z", 0.0)) * scale,
    )
    if "x_axis" in tf and "y_axis" in tf:
        xa, ya = tf["x_axis"], tf["y_axis"]
        return orthonormalize_frame(
            origin_m,
            (float(xa["x"]), float(xa["y"]), float(xa["z"])),
            (float(ya["x"]), float(ya["y"]), float(ya["z"])),
        )
    if any(k in tf for k in ("theta", "phi", "gamma")):
        return euler_to_frame(
            float(tf.get("theta", 0.0)),
            float(tf.get("phi", 0.0)),
            float(tf.get("gamma", 0.0)),
            origin_m=origin_m,
        )
    return {"origin": _round_vec(origin_m), "xdir": [1.0, 0.0, 0.0], "ydir": [0.0, 1.0, 0.0]}


def _extract_sketch_profile(sketch_entity: dict[str, Any], scale: float) -> list[dict[str, Any]]:
    primitives: list[dict[str, Any]] = []
    profiles = sketch_entity.get("profiles")
    if isinstance(profiles, dict):
        profile_list = list(profiles.values())
    elif isinstance(profiles, list):
        profile_list = profiles
    else:
        profile_list = []

    if profile_list:
        for prof in profile_list:
            loops = prof.get("loops") or []
            for loop in loops:
                for curve in loop.get("profile_curves") or []:
                    primitives.append(_map_curve(curve, scale))
    else:
        for curve in sketch_entity.get("curves") or []:
            primitives.append(_map_curve(curve, scale))

    if not primitives:
        raise DirtySourceDataError("empty_sketch", "DeepCAD sketch contains no valid profile curves.")
    return primitives


def _extract_extent_depth(extent: dict[str, Any], key: str, scale: float) -> float:
    node = extent.get(key)
    if isinstance(node, dict) and "distance" in node:
        dist_obj = node["distance"]
        val = float(dist_obj["value"]) if isinstance(dist_obj, dict) else float(dist_obj)
    elif key in extent and isinstance(extent[key], (int, float)):
        val = float(extent[key])
    else:
        val = 0.0
    return val * scale


def transpile_deepcad(
    cad_json: dict[str, Any],
    *,
    scale_to_m: float = DEFAULT_SCALE_TO_M,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Convert a DeepCAD `cad_json` (or normalized `parts` JSON) dict into `(ir_graph_1_4, metadata)`."""
    if not isinstance(cad_json, dict):
        raise DirtySourceDataError("invalid_json_root", "DeepCAD payload must be a JSON object.")
    if "parts" in cad_json and "sequence" not in cad_json:
        from .parts_json_to_ir14 import transpile_parts_json

        return transpile_parts_json(cad_json, source_format="deepcad", scale_to_m=scale_to_m)
    entities = cad_json.get("entities")
    sequence = cad_json.get("sequence")
    if not isinstance(entities, dict) or not isinstance(sequence, list) or not sequence:
        raise DirtySourceDataError("missing_sequence", "DeepCAD JSON missing 'entities' or non-empty 'sequence'.")

    nodes: list[dict[str, Any]] = []
    two_sides_splits = 0
    step_idx = 0
    has_solid = False
    prev_body_id: str | None = None

    for step in sequence:
        ent_id = step.get("entity")
        ent_type = step.get("type")
        ent = entities.get(ent_id) if isinstance(ent_id, str) else None
        if not isinstance(ent, dict):
            raise DirtySourceDataError("dangling_entity_ref", f"Sequence references missing entity {ent_id!r}.")
        if ent_type == "Sketch":
            continue
        if ent_type != "ExtrudeFeature":
            raise TranspilerGapError("unsupported_deepcad_feature", f"Unsupported DeepCAD feature type: {ent_type!r}")

        profiles_ref = ent.get("profiles") or []
        if not profiles_ref:
            raise DirtySourceDataError("empty_extrude_profiles", f"ExtrudeFeature {ent_id} has no profile reference.")
        sketch_id = profiles_ref[0].get("sketch")
        sketch_ent = entities.get(sketch_id) if isinstance(sketch_id, str) else None
        if not isinstance(sketch_ent, dict):
            raise DirtySourceDataError("dangling_sketch_ref", f"ExtrudeFeature {ent_id} references missing sketch {sketch_id!r}.")

        step_idx += 1
        sk_node_id = f"sk_{step_idx}"
        frame = _extract_sketch_frame(sketch_ent, scale_to_m)
        profile = _extract_sketch_profile(sketch_ent, scale_to_m)
        sk_node = {
            "id": sk_node_id,
            "type": "sketch",
            "ref": {"plane": {"origin": frame["origin"], "normal": [
                round(frame["xdir"][1] * frame["ydir"][2] - frame["xdir"][2] * frame["ydir"][1], 9),
                round(frame["xdir"][2] * frame["ydir"][0] - frame["xdir"][0] * frame["ydir"][2], 9),
                round(frame["xdir"][0] * frame["ydir"][1] - frame["xdir"][1] * frame["ydir"][0], 9),
            ]}},
            "frame": frame,
            "profile": profile,
        }

        op_raw = ent.get("operation", "NewBodyFeatureOperation")
        extent_type = ent.get("extent_type", "OneSideFeatureExtentType")
        d1 = _extract_extent_depth(ent, "extent_one", scale_to_m)
        d2 = _extract_extent_depth(ent, "extent_two", scale_to_m)

        if op_raw in ("NewBodyFeatureOperation", "JoinFeatureOperation"):
            ir_op = "boss"
        elif op_raw == "CutFeatureOperation":
            ir_op = "cut"
        elif op_raw == "IntersectFeatureOperation":
            ir_op = "intersect"
        else:
            raise TranspilerGapError("unsupported_deepcad_op", f"Unsupported DeepCAD operation: {op_raw!r}")

        if extent_type == "OneSideFeatureExtentType":
            if abs(d1) <= 1e-9:
                raise DirtySourceDataError("zero_extrude_depth", f"ExtrudeFeature {ent_id} has zero depth.")
            nodes.append(sk_node)
            ex_node: dict[str, Any] = {
                "id": f"ex_{step_idx}",
                "type": "extrude",
                "sketch": sk_node_id,
                "operation": "boss" if ir_op == "intersect" else ir_op,
                "end": "blind",
                "depth": round(abs(d1), 9),
                "reversed": d1 < 0.0,
            }
            if ir_op == "intersect":
                if prev_body_id is None:
                    raise DirtySourceDataError("intersect_without_base_body", f"Intersect ExtrudeFeature {ent_id} has no prior body.")
                ex_node["merge_result"] = False
                nodes.append(ex_node)
                cmb_id = f"cmb_{step_idx}"
                nodes.append({
                    "id": cmb_id,
                    "type": "combine",
                    "combine_type": "common",
                    "main_body": prev_body_id,
                    "tool_bodies": [f"ex_{step_idx}"],
                })
                prev_body_id = cmb_id
            else:
                nodes.append(ex_node)
                prev_body_id = f"ex_{step_idx}"
            has_solid = True

        elif extent_type == "SymmetricFeatureExtentType":
            total_depth = abs(d1) * 2.0 if abs(d1) > 1e-9 else abs(d2)
            if total_depth <= 1e-9:
                raise DirtySourceDataError("zero_extrude_depth", f"Symmetric ExtrudeFeature {ent_id} has zero depth.")
            nodes.append(sk_node)
            ex_node = {
                "id": f"ex_{step_idx}",
                "type": "extrude",
                "sketch": sk_node_id,
                "operation": "boss" if ir_op == "intersect" else ir_op,
                "end": "mid_plane",
                "depth": round(total_depth, 9),
                "reversed": False,
            }
            if ir_op == "intersect":
                if prev_body_id is None:
                    raise DirtySourceDataError("intersect_without_base_body", f"Intersect ExtrudeFeature {ent_id} has no prior body.")
                ex_node["merge_result"] = False
                nodes.append(ex_node)
                cmb_id = f"cmb_{step_idx}"
                nodes.append({
                    "id": cmb_id,
                    "type": "combine",
                    "combine_type": "common",
                    "main_body": prev_body_id,
                    "tool_bodies": [f"ex_{step_idx}"],
                })
                prev_body_id = cmb_id
            else:
                nodes.append(ex_node)
                prev_body_id = f"ex_{step_idx}"
            has_solid = True

        elif extent_type == "TwoSidesFeatureExtentType":
            if abs(d1) <= 1e-9 or abs(d2) <= 1e-9:
                raise DirtySourceDataError(
                    "zero_extrude_depth",
                    f"TwoSides ExtrudeFeature {ent_id} has zero extent on one side.",
                )
            # Lossless split is only safe for initial standalone body boss creation.
            if op_raw == "NewBodyFeatureOperation" and not has_solid:
                sk_node_b = {
                    **sk_node,
                    "id": f"sk_{step_idx}b",
                }
                nodes.append(sk_node)
                nodes.append({
                    "id": f"ex_{step_idx}a",
                    "type": "extrude",
                    "sketch": sk_node_id,
                    "operation": "boss",
                    "end": "blind",
                    "depth": round(abs(d1), 9),
                    "reversed": d1 < 0.0,
                })
                nodes.append(sk_node_b)
                nodes.append({
                    "id": f"ex_{step_idx}b",
                    "type": "extrude",
                    "sketch": f"sk_{step_idx}b",
                    "operation": "boss",
                    "end": "blind",
                    "depth": round(abs(d2), 9),
                    "reversed": d2 >= 0.0,
                })
                two_sides_splits += 1
                prev_body_id = f"ex_{step_idx}b"
                has_solid = True
            else:
                raise ProtocolSemanticGapError(
                    "two_sides_asymmetric_extrude",
                    f"Asymmetric TwoSides {op_raw} ({ent_id}) cannot be losslessly lowered "
                    "to a single crosscad-ir/1.4 extrude node.",
                )
        else:
            raise TranspilerGapError(
                "unsupported_extent_type",
                f"Unsupported DeepCAD extent_type: {extent_type!r}",
            )

    if not nodes:
        raise DirtySourceDataError("no_extrude_features", "DeepCAD JSON produced zero IR feature nodes.")

    # Omit source_cad (CrossCAD-IR enum only allows solidworks/creo/catia/freecad).
    graph: dict[str, Any] = {
        "schema_version": "crosscad-ir/1.4",
        "units": "meters",
        "extrude_direction_basis": "sketch_frame",
        "nodes": nodes,
    }
    meta = {
        "source_format": "deepcad",
        "source_intent_available": False,
        "scale_to_m": scale_to_m,
        "feature_count": step_idx,
        "two_sides_splits": two_sides_splits,
    }
    return graph, meta
