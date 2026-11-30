"""7th-axis carriage X selection with chained IK seed continuity (REQ-MOT-003)."""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence

import numpy as np
from numpy.typing import NDArray

from robot_core.motion.standoffs import flange_target_pose

FloatArray = NDArray[np.float64]
RailEvaluator = Callable[[float], tuple[bool, float, float, float] | None]
IKStepSolver = Callable[
    [FloatArray, float, tuple[float, ...]],
    tuple[tuple[float, ...], float] | None,
]

MAX_BRANCH_JUMP_RAD = 0.55
SPEC_RAIL_OFFSETS_M: tuple[float, ...] = (0.0, -0.15, 0.15, -0.30, 0.30, -0.45, 0.45)
DEFAULT_STANDOFF_CHAIN_M: tuple[float, ...] = (0.32, 0.16, 0.08, 0.015, 0.0)


def _segment_sphere_clearance(
    p0: FloatArray,
    p1: FloatArray,
    obstacles: FloatArray,
    link_radius_m: float,
) -> float:
    if obstacles.size == 0:
        return 9.99
    seg = p1 - p0
    seg_len2 = float(np.dot(seg, seg))
    min_clr = 9.99
    for obs in obstacles:
        center = obs[:3]
        rad = float(obs[3]) + link_radius_m
        if seg_len2 <= 1e-12:
            dist = float(np.linalg.norm(center - p0)) - rad
        else:
            t = float(np.clip(np.dot(center - p0, seg) / seg_len2, 0.0, 1.0))
            closest = p0 + t * seg
            dist = float(np.linalg.norm(center - closest)) - rad
        min_clr = min(min_clr, dist)
    return min_clr


def _geometric_rail_evaluator(
    port_pose_world: FloatArray,
    rail_y: float,
    base_z: float,
    standoffs_m: Sequence[float],
    obstacles: FloatArray,
    link_radius_m: float,
    arm_reach_m: float,
    sweet_spot_m: float,
) -> RailEvaluator:
    t_port = np.asarray(port_pose_world, dtype=np.float64).reshape(4, 4)
    port_pos = t_port[:3, 3]
    port_z = t_port[:3, 2]
    z_norm = float(np.linalg.norm(port_z))
    port_z = port_z / max(1e-12, z_norm)

    def _eval(rx: float) -> tuple[bool, float, float, float]:
        base = np.array([rx, rail_y, base_z], dtype=np.float64)
        min_manip = 1e9
        min_margin = 1e9
        min_clr = 9.99
        for standoff in standoffs_m:
            goal = port_pos - float(standoff) * port_z
            delta = goal - base
            dist = float(np.linalg.norm(delta))
            if dist < 0.20 or dist > 0.94 * arm_reach_m:
                return (False, 0.0, 0.0, 0.0)
            r_xy = math.hypot(float(delta[0]), float(delta[1]))
            rho = float(np.clip(dist / arm_reach_m, 0.05, 0.95))
            manip = math.sin(math.pi * rho) * float(np.clip(r_xy / 0.25, 0.2, 1.0))
            margin = max(
                0.0,
                1.5 * (1.0 - abs(dist - sweet_spot_m) / (0.60 * arm_reach_m)),
            )
            clr = _segment_sphere_clearance(base, goal, obstacles, link_radius_m)
            min_manip = min(min_manip, manip)
            min_margin = min(min_margin, margin)
            min_clr = min(min_clr, clr)
        return (True, min_manip, min_margin, min_clr)

    return _eval


def _chained_ik_evaluator(
    *,
    port_pose_world: FloatArray,
    tool_length_m: float,
    standoffs_m: Sequence[float],
    ik_step_solver: IKStepSolver,
    seed_q_rad: tuple[float, ...],
    max_branch_jump_rad: float,
    rail_y: float,
    base_z: float,
    obstacles: FloatArray,
    link_radius_m: float,
    arm_reach_m: float,
    sweet_spot_m: float,
) -> RailEvaluator:
    geom_eval = _geometric_rail_evaluator(
        port_pose_world=port_pose_world,
        rail_y=rail_y,
        base_z=base_z,
        standoffs_m=standoffs_m,
        obstacles=obstacles,
        link_radius_m=link_radius_m,
        arm_reach_m=arm_reach_m,
        sweet_spot_m=sweet_spot_m,
    )

    def _eval(rx: float) -> tuple[bool, float, float, float]:
        geom = geom_eval(rx)
        if geom is None or not geom[0]:
            return (False, 0.0, 0.0, 0.0)
        q_cur = tuple(float(v) for v in seed_q_rad)
        min_manip = 1e9
        for index, standoff in enumerate(standoffs_m):
            target = flange_target_pose(port_pose_world, standoff, tool_length_m)
            solved = ik_step_solver(target, rx, q_cur)
            if solved is None:
                return (False, 0.0, 0.0, 0.0)
            q_next, manip = solved
            if index > 0:
                max_jump = max(abs(a - b) for a, b in zip(q_next, q_cur, strict=True))
                if max_jump > max_branch_jump_rad:
                    return (False, 0.0, 0.0, 0.0)
            q_cur = tuple(float(v) for v in q_next)
            min_manip = min(min_manip, float(manip))
        return (True, min_manip, geom[2], geom[3])

    return _eval


def select_optimal_rail(
    port_x: float,
    rail_min: float,
    rail_max: float,
    *,
    current_rail_x: float = 0.0,
    exclude_x: float | None = None,
    exclude_margin_m: float = 0.06,
    offsets: Sequence[float] = SPEC_RAIL_OFFSETS_M,
    port_pose_world: FloatArray | None = None,
    rail_y: float = 0.0,
    base_z: float = 0.0,
    standoffs_m: Sequence[float] = DEFAULT_STANDOFF_CHAIN_M,
    obstacles: Sequence[Sequence[float]] = (),
    link_radius_m: float = 0.06,
    arm_reach_m: float = 1.30,
    sweet_spot_m: float = 0.72,
    tool_length_m: float = 0.25,
    evaluator: RailEvaluator | None = None,
    ik_step_solver: IKStepSolver | None = None,
    seed_q_rad: Sequence[float] | None = None,
    max_branch_jump_rad: float = MAX_BRANCH_JUMP_RAD,
) -> float:
    """Select the 7th-axis carriage X target with continuous IK branch gating.

    Evaluates candidate rail offsets around `port_x` within `[rail_min, rail_max]`.
    When `ik_step_solver` and `port_pose_world` are supplied, chains IK seeds
    from the far transit standoff inward to the socket and rejects candidates
    whose consecutive joints jump more than `max_branch_jump_rad`.
    """
    lo, hi = float(rail_min), float(rail_max)
    if lo > hi:
        raise ValueError(f"Invalid rail limits: rail_min={lo} > rail_max={hi}")

    fallback = float(np.clip(port_x, lo, hi))
    for cand in (port_x - 0.15, port_x + 0.15, port_x):
        if lo <= cand <= hi and (
            exclude_x is None or abs(cand - exclude_x) > exclude_margin_m
        ):
            fallback = float(cand)
            break

    obs_arr = (
        np.asarray(obstacles, dtype=np.float64).reshape(-1, 4)
        if obstacles
        else np.empty((0, 4), dtype=np.float64)
    )
    active_eval = evaluator
    if active_eval is None and port_pose_world is not None:
        if ik_step_solver is not None and seed_q_rad is not None:
            active_eval = _chained_ik_evaluator(
                port_pose_world=port_pose_world,
                tool_length_m=tool_length_m,
                standoffs_m=standoffs_m,
                ik_step_solver=ik_step_solver,
                seed_q_rad=tuple(float(v) for v in seed_q_rad),
                max_branch_jump_rad=max_branch_jump_rad,
                rail_y=rail_y,
                base_z=base_z,
                obstacles=obs_arr,
                link_radius_m=link_radius_m,
                arm_reach_m=arm_reach_m,
                sweet_spot_m=sweet_spot_m,
            )
        else:
            active_eval = _geometric_rail_evaluator(
                port_pose_world=port_pose_world,
                rail_y=rail_y,
                base_z=base_z,
                standoffs_m=standoffs_m,
                obstacles=obs_arr,
                link_radius_m=link_radius_m,
                arm_reach_m=arm_reach_m,
                sweet_spot_m=sweet_spot_m,
            )

    if active_eval is None:
        return fallback

    candidates: list[float] = []
    seen: set[float] = set()
    for off in offsets:
        rx = round(float(np.clip(port_x + off, lo, hi)), 3)
        if rx in seen:
            continue
        if exclude_x is not None and abs(rx - exclude_x) <= exclude_margin_m:
            continue
        seen.add(rx)
        candidates.append(rx)

    if not candidates:
        return fallback

    best_score = -1e9
    best_rx = fallback
    for rx in candidates:
        res = active_eval(rx)
        if res is None:
            continue
        ok, min_manip, min_margin, min_clr = res
        if not ok:
            continue
        score = (
            3.0 * float(min_manip)
            + 0.25 * min(1.5, float(min_margin))
            + 0.20 * min(1.0, float(min_clr))
            - 0.03 * abs(rx - current_rail_x)
        )
        if score > best_score:
            best_score = score
            best_rx = rx
    return best_rx


__all__ = [
    "DEFAULT_STANDOFF_CHAIN_M",
    "MAX_BRANCH_JUMP_RAD",
    "SPEC_RAIL_OFFSETS_M",
    "IKStepSolver",
    "RailEvaluator",
    "select_optimal_rail",
]
