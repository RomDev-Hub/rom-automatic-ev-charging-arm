"""Unit tests for the ported EV charging domain modules in `robot_core`."""

from __future__ import annotations

import math

import numpy as np
import pytest

from robot_core.adapters.sim import ImpedanceGains, SecondOrderImpedance
from robot_core.arm import (
    characteristic_condition_number,
    ray_box_scale_step,
)
from robot_core.calibration import (
    PinholeModel,
    PoseHistoryBuffer,
    fov_deg_from_fx,
    se3_exp,
    se3_interpolate,
    se3_log,
    solve_hand_eye_from_observations,
    solve_hand_eye_park_martin,
    validate_floor_marker_geometry,
)
from robot_core.motion import (
    MAX_BRANCH_JUMP_RAD,
    PHASE_STANDOFF_M,
    ArchimedesSpiralSpec,
    flange_target_pose,
    select_optimal_rail,
)
from robot_core.perception import (
    PortPoseEKF,
    Ray3D,
    UQVerdict,
    body_to_world,
    evaluate_uq_gate,
    load_connector_catalog,
    load_vehicle_catalog,
    outward_normal,
    port_target_frame,
    rear_offset_port_spheres,
    triangulate_rays,
    vehicle_up,
)


def _rotation_error_deg(r_a: np.ndarray, r_b: np.ndarray) -> float:
    trace_val = float(np.clip(0.5 * (np.trace(r_a.T @ r_b) - 1.0), -1.0, 1.0))
    return math.degrees(math.acos(trace_val))


def test_vehicle_and_connector_catalog_parity() -> None:
    connectors = load_connector_catalog()
    vehicles = load_vehicle_catalog()

    assert set(connectors) == {"CCS2", "CCS1", "TYPE2", "CHADEMO", "NACS", "GBT"}
    assert connectors["CCS2"].modeled is True
    assert connectors["CHADEMO"].modeled is False
    assert connectors["NACS"].modeled is False
    assert connectors["GBT"].modeled is False

    assert len(vehicles) == 12
    assert vehicles["vinfast/vf8"].connector == "CCS2"
    assert vehicles["tesla/model3"].connector == "CCS2"
    assert vehicles["renault/zoe"].connector == "CCS2"
    assert vehicles["renault/zoe"].serviceable is True
    assert vehicles["nissan/leaf"].serviceable is False

    for spec in vehicles.values():
        assert spec.connector in connectors
        assert spec.ac_connector in connectors
        assert spec.battery_kwh > 0.0
        assert spec.max_charge_kw > 0.0
        assert all(d > 0.0 for d in spec.dims_m)


def test_body_to_world_and_port_target_frame_with_pitch_roll() -> None:
    vehicles = load_vehicle_catalog()
    vf8 = vehicles["vinfast/vf8"]

    # Flat parked vehicle along +X world: left-side port faces +Y world.
    frame_flat = port_target_frame(vf8, center_xy=(0.0, 2.0), yaw_rad=0.0)
    assert np.allclose(frame_flat[:3, 3], [0.957, 2.947, 0.840], atol=1e-9)
    assert np.allclose(frame_flat[:3, 2], [0.0, -1.0, 0.0], atol=1e-9)
    assert np.allclose(frame_flat[:3, 1], [0.0, 0.0, 1.0], atol=1e-9)
    assert math.isclose(float(np.linalg.det(frame_flat[:3, :3])), 1.0, abs_tol=1e-9)

    # Pitched and rolled vehicle preserves SE(3) orthogonality and rotated keying.
    yaw = math.radians(25.0)
    pitch = math.radians(4.5)
    roll = math.radians(-3.0)
    frame_tilted = port_target_frame(
        vf8, center_xy=(0.4, 2.1), yaw_rad=yaw, pitch_rad=pitch, roll_rad=roll
    )
    rot = frame_tilted[:3, :3]
    assert np.allclose(rot.T @ rot, np.eye(3), atol=1e-9)
    assert math.isclose(float(np.linalg.det(rot)), 1.0, abs_tol=1e-9)

    n_out = outward_normal(vf8.port_side, yaw_rad=yaw, pitch_rad=pitch, roll_rad=roll)
    up_w = vehicle_up(yaw_rad=yaw, pitch_rad=pitch, roll_rad=roll)
    assert np.allclose(frame_tilted[:3, 2], -n_out, atol=1e-9)
    assert float(np.dot(frame_tilted[:3, 1], up_w)) > 0.99
    assert np.allclose(
        frame_tilted[:3, 3],
        body_to_world(vf8.port_body_m, (0.4, 2.1), yaw, pitch_rad=pitch, roll_rad=roll),
        atol=1e-9,
    )

    with pytest.raises(ValueError, match="port_side"):
        outward_normal("top", 0.0)


def test_rear_offset_port_spheres_shifts_instead_of_dropping() -> None:
    spheres = np.array(
        [
            [1.0, 0.96, 0.78, 0.25],  # near port -> must shift inward
            [2.5, 0.96, 0.78, 0.25],  # far -> unchanged
        ],
        dtype=np.float64,
    )
    shifted = rear_offset_port_spheres(
        spheres, port_point=[1.0, 0.96, 0.78], outward_norm=[0.0, 1.0, 0.0]
    )
    assert shifted.shape == (2, 4)
    assert math.isclose(float(shifted[0, 1]), 0.84, abs_tol=1e-9)
    assert np.allclose(shifted[1], spheres[1])


def test_triangulate_rays_and_conditioning_guard() -> None:
    target = np.array([1.25, -0.45, 0.82], dtype=np.float64)
    origins = [
        np.array([0.8, -1.1, 1.0]),
        np.array([1.6, -1.0, 0.7]),
        np.array([1.2, -1.2, 0.5]),
    ]
    rays = [Ray3D(origin=o, direction=target - o) for o in origins]
    est, rms = triangulate_rays(rays)
    assert np.allclose(est, target, atol=1e-11)
    assert rms < 1e-11

    with pytest.raises(ValueError, match="parallel"):
        triangulate_rays(
            [
                Ray3D([0.0, 0.0, 0.0], [0.0, 0.0, 1.0]),
                Ray3D([0.2, 0.0, 0.0], [0.0, 0.0, 1.0]),
            ]
        )


def test_port_pose_ekf_anisotropy_and_uq_gate() -> None:
    ekf = PortPoseEKF()
    truth = np.array([0.5, 1.4, 0.78], dtype=np.float64)

    cam1 = np.array(
        [
            [1.0, 0.0, 0.0, 0.5],
            [0.0, 0.0, 1.0, 0.7],
            [0.0, -1.0, 0.0, 0.78],
            [0.0, 0.0, 0.0, 1.0],
        ],
        dtype=np.float64,
    )
    est1 = ekf.update(truth + np.array([0.0, 0.008, 0.0]), 0.92, cam1, [0.0, -1.0, 0.0])
    assert est1 is not None and not est1.relocked
    assert math.isclose(est1.sigma_range_m, 6.0 * est1.sigma_lateral_m, rel_tol=1e-9)
    var_lat = float(est1.covariance[0, 0])
    var_rng = float(est1.covariance[1, 1])
    assert math.sqrt(var_rng) > 3.5 * math.sqrt(var_lat)

    far_ekf = PortPoseEKF()
    far_est = far_ekf.update([0.5, 3.2, 0.78], 0.9, cam1, [0.0, -1.0, 0.0])
    assert far_est is not None
    assert math.sqrt(float(far_est.covariance[1, 1])) > 5.0 * math.sqrt(
        float(far_est.covariance[0, 0])
    )

    cam2 = np.eye(4, dtype=np.float64)
    cam2[:3, :3] = (
        se3_exp([0.0, 0.0, 0.0, 0.0, math.radians(-35.0), 0.0])[:3, :3] @ cam1[:3, :3]
    )
    cam2[:3, 3] = [0.95, 0.85, 0.78]
    est2 = ekf.update(truth, 0.95, cam2, [0.0, -1.0, 0.0])
    assert est2 is not None
    assert float(est2.covariance[1, 1]) < var_rng * 0.5

    pos_before = est2.position.copy()
    assert ekf.update(truth + np.array([0.12, 0.0, 0.0]), 0.9, cam1) is None
    assert ekf.rejected_total == 1
    assert ekf.reject_streak == 1
    assert ekf.position is not None and np.allclose(ekf.position, pos_before)

    new_truth = truth + np.array([0.15, 0.0, 0.0])
    assert ekf.update(new_truth, 0.9, cam1) is None
    relock = ekf.update(new_truth, 0.9, cam1)
    assert relock is not None and relock.relocked is True
    assert np.allclose(relock.position, new_truth, atol=1e-9)

    assert evaluate_uq_gate(measured=False).verdict is UQVerdict.NONE
    assert (
        evaluate_uq_gate(
            measured=True,
            reproj_rms_px=0.35,
            inlier_ratio=1.0,
            ippe_has_solution=True,
            ippe_second_exists=True,
            ippe_trans_delta_mm=1.2,
            ippe_rot_delta_deg=0.8,
            mean_reproj_err_px=0.4,
            mean_poly_edge_px=45.0,
            points_ordered=True,
        ).verdict
        is UQVerdict.PASS
    )
    assert (
        evaluate_uq_gate(
            measured=True,
            reproj_rms_px=1.4,
            inlier_ratio=1.0,
            ippe_has_solution=True,
            ippe_second_exists=False,
            mean_reproj_err_px=0.4,
            mean_poly_edge_px=45.0,
            points_ordered=True,
        ).verdict
        is UQVerdict.RETRY_NEW_VIEW
    )
    assert (
        evaluate_uq_gate(
            measured=True,
            reproj_rms_px=2.1,
            inlier_ratio=0.5,
            ippe_has_solution=False,
            points_ordered=False,
        ).verdict
        is UQVerdict.ABORT
    )


def test_pinhole_scaling_se3_interp_pose_history_and_calib_guards() -> None:
    cam = PinholeModel(
        width=1280,
        height=720,
        fx=920.0,
        fy=918.0,
        cx=640.0,
        cy=360.0,
        k1=-0.28,
        k2=0.09,
        p1=0.0015,
        p2=-0.0012,
        k3=-0.015,
    )
    half = cam.scaled(640, 360)
    assert math.isclose(half.fx, 460.0, rel_tol=1e-9)
    assert math.isclose(
        half.horizontal_fov_deg, fov_deg_from_fx(460.0, 640), rel_tol=1e-9
    )
    assert math.isclose(half.horizontal_fov_deg, cam.horizontal_fov_deg, rel_tol=1e-9)

    pt_cam = np.array([0.32, -0.18, 0.95], dtype=np.float64)
    uv = cam.project(pt_cam)
    ray = cam.pixel_to_ray(float(uv[0]), float(uv[1]))
    assert np.allclose(ray, pt_cam / float(np.linalg.norm(pt_cam)), atol=1e-9)

    uv_undist = cam.undistort(float(uv[0]), float(uv[1]))
    uv_reproj = cam.project(
        [(uv_undist[0] - cam.cx) / cam.fx, (uv_undist[1] - cam.cy) / cam.fy, 1.0]
    )
    assert np.allclose(uv_reproj, uv, atol=1e-6)

    for twist in (
        [0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
        [0.1, -0.2, 0.3, 1e-10, -2e-10, 5e-11],
        [0.4, -0.15, 0.25, 0.35, -0.7, 1.1],
        [0.2, -0.3, 0.1, math.pi - 1e-7, 0.0, 0.0],
    ):
        t_mat = se3_exp(twist)
        assert np.allclose(se3_exp(se3_log(t_mat)), t_mat, atol=1e-9)

    # Near-180 deg SE(3) interpolation maintains machine-precision orthogonality.
    t_pi = se3_exp([0.2, -0.4, 0.6, math.pi - 1.5e-5, 0.0, 0.0])
    t_mid = se3_interpolate(np.eye(4), t_pi, 0.5)
    assert np.max(np.abs(t_mid[:3, :3].T @ t_mid[:3, :3] - np.eye(3))) < 1e-14
    assert math.isclose(
        _rotation_error_deg(np.eye(3), t_mid[:3, :3]), 90.0, abs_tol=1e-3
    )

    # PoseHistoryBuffer midpoint interpolation.
    phb = PoseHistoryBuffer(maxlen=8)
    t_rot90 = se3_exp([0.0, 0.0, 0.0, 0.0, 0.0, math.pi / 2.0])
    t_rot90[:3, 3] = [2.0, 1.0, 1.5]
    t0 = np.eye(4, dtype=np.float64)
    t0[:3, 3] = [1.0, 0.0, 0.5]
    phb.push(10.0, 1.0, (0.0,) * 6, t0, t0)
    phb.push(11.0, 2.0, (1.0,) * 6, t_rot90, t_rot90)
    sample = phb.lookup(10.5)
    assert sample is not None
    assert math.isclose(sample.rail_m, 1.5, abs_tol=1e-9)
    assert np.allclose(sample.cam_pose[:3, 3], [1.5, 0.5, 1.0], atol=1e-9)
    assert math.isclose(
        _rotation_error_deg(
            sample.cam_pose[:3, :3], se3_exp([0, 0, 0, 0, 0, math.pi / 4.0])[:3, :3]
        ),
        0.0,
        abs_tol=1e-6,
    )

    # Degenerate floor marker geometry rejection (< 0.25 m^2 or z < 0.20 m).
    ok_wide, code_wide = validate_floor_marker_geometry(
        [1.0, 2.0, 3.0], [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    )
    assert ok_wide and code_wide is None
    ok_narrow, code_narrow = validate_floor_marker_geometry(
        [1.0, 2.0, 3.0], [(0.0, 0.0), (0.2, 0.0), (0.2, 0.05)]
    )
    assert not ok_narrow and code_narrow == "cmd.calib.degenerate_geometry"
    ok_low_z, code_low_z = validate_floor_marker_geometry(
        [1.0, 2.0, 0.15], [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0)]
    )
    assert not ok_low_z and code_low_z == "cmd.calib.degenerate_geometry"

    # Park-Martin hand-eye recovery.
    x_true = se3_exp([0.045, -0.062, 0.088, 0.12, -0.08, 1.52])
    t_base_world = se3_exp([0.85, 0.65, 0.45, -0.25, 0.18, -1.1])
    twists = [
        [0.10, -0.10, 0.55, 0.25, -0.15, 0.10],
        [0.22, 0.12, 0.60, -0.30, 0.22, -0.45],
        [-0.12, 0.18, 0.58, 0.15, 0.35, 0.60],
        [0.05, -0.22, 0.52, -0.20, -0.32, 0.85],
        [0.18, 0.05, 0.64, 0.38, 0.10, -0.75],
        [-0.08, -0.05, 0.56, -0.12, 0.28, 0.35],
    ]
    g_list = [se3_exp(tw) for tw in twists]
    c_list = [np.linalg.inv(x_true) @ np.linalg.inv(g) @ t_base_world for g in g_list]
    x_est = solve_hand_eye_from_observations(g_list, c_list)
    assert np.allclose(x_est[:3, 3], x_true[:3, 3], atol=1e-9)
    assert _rotation_error_deg(x_est[:3, :3], x_true[:3, :3]) < 1e-7
    with pytest.raises(ValueError, match="at least 2"):
        solve_hand_eye_park_martin([np.eye(4)], [np.eye(4)])


def test_ray_box_step_keeps_direction_and_condition_number() -> None:
    # Ray-box uniform scaling preserves direction under joint saturation.
    q = [0.0, -1.5, 2.0, 0.0, 0.0, 0.0]
    dq = [0.40, 0.10, 0.20, 0.05, -0.05, 0.0]
    lo = [-3.0] * 6
    hi = [0.12, 3.0, 3.0, 3.0, 3.0, 3.0]
    res = ray_box_scale_step(q, dq, lo, hi, max_step_rad=0.25)
    assert res.saturated is True
    step = np.asarray(res.next_q_rad) - np.asarray(q)
    cos_dir = float(np.dot(step, dq) / (np.linalg.norm(step) * np.linalg.norm(dq)))
    assert math.isclose(cos_dir, 1.0, rel_tol=1e-9)

    jac = np.diag([1.0, 1.0, 1.0, 2.5, 2.5, 2.5])
    cond = characteristic_condition_number(jac, characteristic_length_m=0.38)
    assert math.isclose(cond, 1.0 / (2.5 * 0.38), rel_tol=1e-9)


def test_sim_compliance_clamps_offset_and_rotates_wrench() -> None:
    # Rotated wrench & released axial spring when pushing force in SIM compliance.
    imp = SecondOrderImpedance(ImpedanceGains())
    for _ in range(200):
        off = imp.step([30.0, -25.0, 120.0, 1.5, -1.2, 2.0], dt=1.0 / 15.0)
        assert np.all(np.isfinite(off))
        assert np.all(np.abs(off[:3]) <= imp.gains.max_trans_offset_m + 1e-12)

    # Anti-windup zeros outward axial velocity once saturated against the cap.
    assert math.isclose(float(imp.velocity[2]), 0.0, abs_tol=1e-12)

    imp.reset()
    cmd = np.eye(4, dtype=np.float64)
    conn_rot = se3_exp([0.0, 0.0, 0.0, 0.0, 0.0, math.pi / 2.0])
    # Connector-frame +X force maps to command-frame +Y after +90 deg Z rotation;
    # axial setpoint 35 N with K_z=0 drives forward past spring equilibrium (>20 mm).
    t_moved = imp.apply_to_pose(
        cmd,
        [10.0, 0.0, -10.0, 0.0, 0.0, 0.0],
        dt=1.0 / 15.0,
        conn_pose=conn_rot,
        axial_force_setpoint_n=35.0,
    )
    for _ in range(30):
        t_moved = imp.apply_to_pose(
            cmd,
            [10.0, 0.0, -10.0, 0.0, 0.0, 0.0],
            dt=1.0 / 15.0,
            conn_pose=conn_rot,
            axial_force_setpoint_n=35.0,
        )
    assert float(t_moved[1, 3]) > 0.001
    assert float(t_moved[2, 3]) > 0.020


def test_motion_standoffs_spiral_and_rail_branch_gate() -> None:
    # Segment standoffs & bounded Archimedes spiral.
    assert PHASE_STANDOFF_M["S7_ARM_TRANSIT"] == 0.32
    flange = flange_target_pose(np.eye(4), standoff_m=0.32, tool_length_m=0.25)
    assert np.allclose(flange[:3, 3], [0.0, 0.0, -0.57], atol=1e-9)

    spiral = ArchimedesSpiralSpec()
    sx0, sy0 = spiral.offset_xy(0.0)
    assert math.hypot(sx0, sy0) == 0.0
    assert math.hypot(*spiral.offset_xy(5.0)) <= spiral.max_radius_m + 1e-12

    # Rail selection rejects candidates whose chained IK causes a branch flip.
    def fake_ik(target_w: np.ndarray, rail_x: float, seed_q: tuple[float, ...]):
        if abs(rail_x - 0.0) < 0.05 and float(target_w[0, 3]) > -0.1:
            return ((seed_q[0] + MAX_BRANCH_JUMP_RAD + 0.25, *seed_q[1:]), 0.9)
        return (seed_q, 0.65)

    rx = select_optimal_rail(
        port_x=0.0,
        rail_min=-1.5,
        rail_max=1.5,
        port_pose_world=np.eye(4),
        ik_step_solver=fake_ik,
        seed_q_rad=(0.0,) * 6,
    )
    assert abs(rx) > 0.05
