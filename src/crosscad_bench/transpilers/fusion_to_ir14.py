"""Transpiler from Fusion 360 Gallery Reconstruction JSON to `crosscad-ir/1.4`."""

from __future__ import annotations

import math
from typing import Any

from .deepcad_to_ir14 import orthonormalize_frame
from .errors import DirtySourceDataError, ProtocolSemanticGapError, TranspilerGapError

DEFAULT_SCALE_TO_M = 0.01  # Fusion 360 Gallery stores coordinates in centimeters.


def _extract_fusion_frame(entity: dict[str, Any], scale: float) -> dict[str, list[float]]:
    tf = entity.get("transform") or {}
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
    return {"origin": [round(c, 9) for c in origin_m], "xdir": [1.0, 0.0, 0.0], "ydir": [0.0, 1.0, 0.0]}


def _map_fusion_curve(curve: dict[str, Any], scale: float) -> dict[str, Any]:
    ctype = curve.get("type")
    if ctype == "SketchLine":
        p1, p2 = curve["start_point"], curve["end_point"]
        x1, y1 = float(p1["x"]) * scale, float(p1["y"]) * scale
        x2, y2 = float(p2["x"]) * scale, float(p2["y"]) * scale
        if math.hypot(x2 - x1, y2 - y1) <= 1e-9:
            raise DirtySourceDataError("degenerate_primitive", "Zero-length SketchLine in Fusion 360 sketch.")
        return {
            "kind": "line",
            "x1": round(x1, 9),
            "y1": round(y1, 9),
            "x2": round(x2, 9),
            "y2": round(y2, 9),
        }
    if ctype == "SketchCircle":
        c = curve["center_point"]
        r = float(curve["radius"]) * scale
        if r <= 1e-9:
            raise DirtySourceDataError("degenerate_primitive", f"Non-positive SketchCircle radius={r}.")
        return {
            "kind": "circle",
            "cx": round(float(c["x"]) * scale, 9),
            "cy": round(float(c["y"]) * scale, 9),
            "radius": round(r, 9),
        }
    if ctype == "SketchArc":
        c = curve["center_point"]
        cx, cy = float(c["x"]) * scale, float(c["y"]) * scale
        r = float(curve["radius"]) * scale
        if r <= 1e-9:
            raise DirtySourceDataError("degenerate_primitive", f"Non-positive SketchArc radius={r}.")
        a1 = float(curve["start_angle"])
        a2 = float(curve["end_angle"])
        if abs(a2 - a1) <= 1e-9:
            raise DirtySourceDataError("degenerate_primitive", "Zero-sweep SketchArc in Fusion 360 sketch.")
        am = 0.5 * (a1 + a2)
        return {
            "kind": "arc_3point",
            "x1": round(cx + r * math.cos(a1), 9),
            "y1": round(cy + r * math.sin(a1), 9),
            "xm": round(cx + r * math.cos(am), 9),
            "ym": round(cy + r * math.sin(am), 9),
            "x2": round(cx + r * math.cos(a2), 9),
            "y2": round(cy + r * math.sin(a2), 9),
        }
    raise TranspilerGapError("unsupported_fusion_curve", f"Unsupported Fusion 360 curve type: {ctype!r}")


def _extract_fusion_profile(sketch_entity: dict[str, Any], scale: float) -> list[dict[str, Any]]:
    primitives: list[dict[str, Any]] = []
    curves = sketch_entity.get("curves")
    if isinstance(curves, dict):
        for curve in curves.values():
            primitives.append(_map_fusion_curve(curve, scale))
    elif isinstance(curves, list):
        for curve in curves:
            primitives.append(_map_fusion_curve(curve, scale))
    else:
        profiles = sketch_entity.get("profiles") or {}
        plist = profiles.values() if isinstance(profiles, dict) else profiles
        for prof in plist:
            for loop in prof.get("loops") or []:
                for curve in loop.get("profile_curves") or []:
                    primitives.append(_map_fusion_curve(curve, scale))
    if not primitives:
        raise DirtySourceDataError("empty_sketch", "Fusion 360 sketch contains no valid profile curves.")
    return primitives


def _extract_distance(extent_obj: dict[str, Any], scale: float) -> float:
    dist = extent_obj.get("distance")
    if isinstance(dist, dict):
        return float(dist.get("value", 0.0)) * scale
    if isinstance(dist, (int, float)):
        return float(dist) * scale
    return 0.0


def transpile_fusion360(
    fusion_json: dict[str, Any],
    *,
    scale_to_m: float = DEFAULT_SCALE_TO_M,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Convert a Fusion 360 Gallery JSON (or normalized `parts` JSON) dict into `(ir_graph_1_4, metadata)`."""
    if not isinstance(fusion_json, dict):
        raise DirtySourceDataError("invalid_json_root", "Fusion 360 payload must be a JSON object.")
    if "parts" in fusion_json and "timeline" not in fusion_json:
        from .parts_json_to_ir14 import transpile_parts_json

        # `chandar-lab/Fusion360-ds` stores normalized [0, 1] box coordinates -> default 0.1 m scale.
        eff_scale = 0.1 if scale_to_m == DEFAULT_SCALE_TO_M else scale_to_m
        return transpile_parts_json(fusion_json, source_format="fusion360_gallery", scale_to_m=eff_scale)
    entities = fusion_json.get("entities")
    timeline = fusion_json.get("timeline")
    if not isinstance(entities, dict) or not isinstance(timeline, list) or not timeline:
        raise DirtySourceDataError("missing_timeline", "Fusion 360 JSON missing 'entities' or non-empty 'timeline'.")

    nodes: list[dict[str, Any]] = []
    step_idx = 0
    has_solid = False
    prev_body_id: str | None = None

    for entry in timeline:
        ent_id = entry.get("entity")
        ent = entities.get(ent_id) if isinstance(ent_id, str) else None
        if not isinstance(ent, dict):
            raise DirtySourceDataError("dangling_entity_ref", f"Timeline references missing entity {ent_id!r}.")
        etype = ent.get("type")
        if etype == "Sketch":
            continue
        if etype != "ExtrudeFeature":
            raise TranspilerGapError("unsupported_fusion_feature", f"Unsupported Fusion 360 feature type: {etype!r}")

        profiles = ent.get("profiles") or []
        if not profiles:
            raise DirtySourceDataError("empty_extrude_profiles", f"ExtrudeFeature {ent_id} has no profile reference.")
        sketch_id = profiles[0].get("sketch")
        sketch_ent = entities.get(sketch_id) if isinstance(sketch_id, str) else None
        if not isinstance(sketch_ent, dict):
            raise DirtySourceDataError("dangling_sketch_ref", f"ExtrudeFeature {ent_id} missing sketch {sketch_id!r}.")

        step_idx += 1
        sk_id = f"sk_{step_idx}"
        frame = _extract_fusion_frame(sketch_ent, scale_to_m)
        profile = _extract_fusion_profile(sketch_ent, scale_to_m)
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

        op_raw = ent.get("operation", "NewBodyFeatureOperation")
        extent_type = ent.get("extent_type", "OneSideFeatureExtentType")
        d1 = _extract_distance(ent.get("extent_one") or {}, scale_to_m)
        d2 = _extract_distance(ent.get("extent_two") or {}, scale_to_m)

        if op_raw in ("NewBodyFeatureOperation", "JoinFeatureOperation"):
            ir_op = "boss"
        elif op_raw == "CutFeatureOperation":
            ir_op = "cut"
        elif op_raw == "IntersectFeatureOperation":
            ir_op = "intersect"
        else:
            raise TranspilerGapError("unsupported_fusion_op", f"Unsupported Fusion 360 operation: {op_raw!r}")

        if extent_type == "OneSideFeatureExtentType":
            if abs(d1) <= 1e-9:
                raise DirtySourceDataError("zero_extrude_depth", f"ExtrudeFeature {ent_id} has zero depth.")
            nodes.append(sk_node)
            ex_node: dict[str, Any] = {
                "id": f"ex_{step_idx}",
                "type": "extrude",
                "sketch": sk_id,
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
            nodes.append({
                "id": f"ex_{step_idx}",
                "type": "extrude",
                "sketch": sk_id,
                "operation": "boss" if ir_op == "intersect" else ir_op,
                "end": "mid_plane",
                "depth": round(total_depth, 9),
                "reversed": False,
            })
            prev_body_id = f"ex_{step_idx}"
            has_solid = True
        elif extent_type == "TwoSidesFeatureExtentType":
            if op_raw != "NewBodyFeatureOperation" or has_solid:
                raise ProtocolSemanticGapError(
                    "two_sides_asymmetric_extrude",
                    f"Asymmetric TwoSides {op_raw} ({ent_id}) cannot be losslessly expressed in crosscad-ir/1.4.",
                )
            if abs(d1) <= 1e-9 or abs(d2) <= 1e-9:
                raise DirtySourceDataError("zero_extrude_depth", f"TwoSides ExtrudeFeature {ent_id} has zero depth.")
            nodes.append(sk_node)
            nodes.append({
                "id": f"ex_{step_idx}a",
                "type": "extrude",
                "sketch": sk_id,
                "operation": "boss",
                "end": "blind",
                "depth": round(abs(d1), 9),
                "reversed": d1 < 0.0,
            })
            nodes.append({**sk_node, "id": f"sk_{step_idx}b"})
            nodes.append({
                "id": f"ex_{step_idx}b",
                "type": "extrude",
                "sketch": f"sk_{step_idx}b",
                "operation": "boss",
                "end": "blind",
                "depth": round(abs(d2), 9),
                "reversed": d2 >= 0.0,
            })
            prev_body_id = f"ex_{step_idx}b"
            has_solid = True
        else:
            raise TranspilerGapError("unsupported_extent_type", f"Unsupported Fusion extent_type: {extent_type!r}")

    if not nodes:
        raise DirtySourceDataError("no_extrude_features", "Fusion 360 JSON produced zero IR feature nodes.")

    graph: dict[str, Any] = {
        "schema_version": "crosscad-ir/1.4",
        "units": "meters",
        "extrude_direction_basis": "sketch_frame",
        "nodes": nodes,
    }
    meta = {
        "source_format": "fusion360_gallery",
        "source_intent_available": False,
        "scale_to_m": scale_to_m,
        "feature_count": step_idx,
    }
    return graph, meta
