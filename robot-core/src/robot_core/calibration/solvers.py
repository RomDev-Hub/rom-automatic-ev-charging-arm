"""Camera intrinsics/distortion model, SE(3) Lie ops, and Park-Martin hand-eye."""

from __future__ import annotations

import math
from bisect import bisect_right
from collections import deque
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

FloatArray = NDArray[np.float64]


def _skew(vec: FloatArray) -> FloatArray:
    """Return the 3x3 skew-symmetric matrix `[vec]_x` for a 3-vector."""
    x, y, z = float(vec[0]), float(vec[1]), float(vec[2])
    return np.array(
        [[0.0, -z, y], [z, 0.0, -x], [-y, x, 0.0]],
        dtype=np.float64,
    )


def _vee(mat: FloatArray) -> FloatArray:
    """Extract the 3-vector from a 3x3 skew-symmetric matrix."""
    return np.array(
        [
            0.5 * (float(mat[2, 1]) - float(mat[1, 2])),
            0.5 * (float(mat[0, 2]) - float(mat[2, 0])),
            0.5 * (float(mat[1, 0]) - float(mat[0, 1])),
        ],
        dtype=np.float64,
    )


def _so3_log(rot: FloatArray) -> FloatArray:
    """Map `R in SO(3)` to rotation vector `phi = theta * u` in `so(3)`."""
    r = np.asarray(rot, dtype=np.float64).reshape(3, 3)
    skew_half = _vee(0.5 * (r - r.T))
    sin_theta = float(np.linalg.norm(skew_half))
    cos_theta = 0.5 * (float(np.trace(r)) - 1.0)
    theta = math.atan2(sin_theta, cos_theta)

    if theta < 1e-8:
        return skew_half

    if math.pi - theta < 1e-3:
        # sin(theta) vanishes near pi, so the axis comes from the symmetric part:
        # (R + R^T) / 2 - cos(theta) I = (1 - cos(theta)) u u^T.
        outer = 0.5 * (r + r.T) - cos_theta * np.eye(3, dtype=np.float64)
        k = int(np.argmax(np.diag(outer)))
        axis = np.array(outer[:, k], dtype=np.float64)
        norm = float(np.linalg.norm(axis))
        if norm > 1e-12:
            axis = axis / norm
        if float(np.dot(axis, skew_half)) < 0.0:
            axis = -axis
        return axis * theta

    return skew_half * (theta / sin_theta)


def _so3_exp(phi: FloatArray) -> FloatArray:
    """Map rotation vector `phi = theta * u` in `so(3)` to `R in SO(3)`."""
    w = np.asarray(phi, dtype=np.float64).reshape(3)
    theta = float(np.linalg.norm(w))
    k_mat = _skew(w)
    if theta < 1e-8:
        return np.eye(3, dtype=np.float64) + k_mat + 0.5 * (k_mat @ k_mat)
    u_skew = k_mat / theta
    return (
        np.eye(3, dtype=np.float64)
        + math.sin(theta) * u_skew
        + (1.0 - math.cos(theta)) * (u_skew @ u_skew)
    )


def se3_exp(twist: Sequence[float] | FloatArray) -> FloatArray:
    """Exponential map from `se(3)` `[rho(3), phi(3)]` to `4x4` `SE(3)` matrix."""
    xi = np.asarray(twist, dtype=np.float64).reshape(6)
    rho = xi[:3]
    phi = xi[3:]
    theta = float(np.linalg.norm(phi))
    k_phi = _skew(phi)

    if theta < 1e-8:
        r_mat = np.eye(3, dtype=np.float64) + k_phi + 0.5 * (k_phi @ k_phi)
        v_mat = (
            np.eye(3, dtype=np.float64) + 0.5 * k_phi + (1.0 / 6.0) * (k_phi @ k_phi)
        )
    else:
        theta2 = theta * theta
        theta3 = theta2 * theta
        c1 = (1.0 - math.cos(theta)) / theta2
        c2 = (theta - math.sin(theta)) / theta3
        r_mat = (
            np.eye(3, dtype=np.float64)
            + (math.sin(theta) / theta) * k_phi
            + c1 * (k_phi @ k_phi)
        )
        v_mat = np.eye(3, dtype=np.float64) + c1 * k_phi + c2 * (k_phi @ k_phi)

    t_out = np.eye(4, dtype=np.float64)
    t_out[:3, :3] = r_mat
    t_out[:3, 3] = v_mat @ rho
    return t_out


def se3_log(transform: FloatArray) -> FloatArray:
    """Logarithmic map from `4x4` `SE(3)` matrix to `se(3)` `[rho(3), phi(3)]`."""
    mat = np.asarray(transform, dtype=np.float64).reshape(4, 4)
    r_mat = mat[:3, :3]
    t_vec = mat[:3, 3]

    phi = _so3_log(r_mat)
    theta = float(np.linalg.norm(phi))
    k_phi = _skew(phi)

    if theta < 1e-8:
        v_inv = (
            np.eye(3, dtype=np.float64) - 0.5 * k_phi + (1.0 / 12.0) * (k_phi @ k_phi)
        )
    else:
        half_theta = 0.5 * theta
        cot_half = math.cos(half_theta) / math.sin(half_theta)
        c_inv = (1.0 - half_theta * cot_half) / (theta * theta)
        v_inv = np.eye(3, dtype=np.float64) - 0.5 * k_phi + c_inv * (k_phi @ k_phi)

    rho = v_inv @ t_vec
    return np.concatenate([rho, phi])


def fov_deg_from_fx(fx: float, width: int) -> float:
    """Compute horizontal FOV (deg) from focal length `fx` (px) and width (px)."""
    if not math.isfinite(fx) or fx <= 0.0:
        raise ValueError(f"Focal length fx must be positive and finite, got {fx}")
    if width <= 0:
        raise ValueError(f"Image width must be positive, got {width}")
    return math.degrees(2.0 * math.atan(float(width) / (2.0 * float(fx))))


@dataclass(frozen=True, slots=True)
class PinholeModel:
    """Pinhole camera intrinsics with 5-parameter Brown-Conrady distortion."""

    width: int
    height: int
    fx: float
    fy: float
    cx: float
    cy: float
    k1: float = 0.0
    k2: float = 0.0
    p1: float = 0.0
    p2: float = 0.0
    k3: float = 0.0

    def __post_init__(self) -> None:
        if self.fx <= 0.0 or self.fy <= 0.0:
            raise ValueError("Focal lengths fx and fy must be positive.")
        if self.width <= 0 or self.height <= 0:
            raise ValueError("Image dimensions width and height must be positive.")

    @property
    def horizontal_fov_deg(self) -> float:
        """Effective horizontal field of view in degrees matching `fx` and `width`."""
        return fov_deg_from_fx(self.fx, self.width)

    def scaled(self, width: int, height: int) -> PinholeModel:
        """Scale calibrated intrinsics proportionally to a target resolution."""
        if width <= 0 or height <= 0:
            raise ValueError(
                f"Target resolution must be positive, got {width}x{height}"
            )
        if width == self.width and height == self.height:
            return self
        sx = float(width) / float(self.width)
        sy = float(height) / float(self.height)
        return PinholeModel(
            width=width,
            height=height,
            fx=self.fx * sx,
            fy=self.fy * sy,
            cx=self.cx * sx,
            cy=self.cy * sy,
            k1=self.k1,
            k2=self.k2,
            p1=self.p1,
            p2=self.p2,
            k3=self.k3,
        )

    def intrinsics_matrix(self) -> FloatArray:
        """Return the `3x3` pinhole camera matrix `K`."""
        return np.array(
            [[self.fx, 0.0, self.cx], [0.0, self.fy, self.cy], [0.0, 0.0, 1.0]],
            dtype=np.float64,
        )

    def distortion_coeffs(self) -> tuple[float, float, float, float, float]:
        """Return `(k1, k2, p1, p2, k3)` Brown-Conrady coefficients."""
        return (self.k1, self.k2, self.p1, self.p2, self.k3)

    def _distort_normalized(self, x: float, y: float) -> tuple[float, float]:
        r2 = x * x + y * y
        r4 = r2 * r2
        r6 = r4 * r2
        radial = 1.0 + self.k1 * r2 + self.k2 * r4 + self.k3 * r6
        xd = x * radial + 2.0 * self.p1 * x * y + self.p2 * (r2 + 2.0 * x * x)
        yd = y * radial + self.p1 * (r2 + 2.0 * y * y) + 2.0 * self.p2 * x * y
        return (xd, yd)

    def project(self, point_cam: Sequence[float] | FloatArray) -> FloatArray:
        """Project a 3D camera-frame point `(X, Y, Z)` onto pixel `(u, v)`."""
        pt = np.asarray(point_cam, dtype=np.float64).reshape(3)
        z = float(pt[2])
        if z <= 1e-9:
            raise ValueError(f"Point depth Z must be positive, got {z}")
        xd, yd = self._distort_normalized(float(pt[0]) / z, float(pt[1]) / z)
        return np.array(
            [self.fx * xd + self.cx, self.fy * yd + self.cy],
            dtype=np.float64,
        )

    def undistort_normalized(
        self,
        u: float,
        v: float,
        *,
        max_iters: int = 12,
        tol: float = 1e-11,
    ) -> tuple[float, float]:
        """Iteratively invert Brown-Conrady distortion to normalized `(x, y)`."""
        xd_tgt = (float(u) - self.cx) / self.fx
        yd_tgt = (float(v) - self.cy) / self.fy
        x, y = xd_tgt, yd_tgt

        if (
            self.k1 == 0.0
            and self.k2 == 0.0
            and self.p1 == 0.0
            and self.p2 == 0.0
            and self.k3 == 0.0
        ):
            return (x, y)

        tol2 = tol * tol
        for _ in range(max_iters):
            r2 = x * x + y * y
            r4 = r2 * r2
            r6 = r4 * r2
            radial = 1.0 + self.k1 * r2 + self.k2 * r4 + self.k3 * r6
            drad_dr2 = self.k1 + 2.0 * self.k2 * r2 + 3.0 * self.k3 * r4

            xd_cur = x * radial + 2.0 * self.p1 * x * y + self.p2 * (r2 + 2.0 * x * x)
            yd_cur = y * radial + self.p1 * (r2 + 2.0 * y * y) + 2.0 * self.p2 * x * y

            ex = xd_cur - xd_tgt
            ey = yd_cur - yd_tgt
            if ex * ex + ey * ey <= tol2:
                break

            j11 = (
                radial + 2.0 * x * x * drad_dr2 + 2.0 * self.p1 * y + 6.0 * self.p2 * x
            )
            j12 = 2.0 * x * y * drad_dr2 + 2.0 * self.p1 * x + 2.0 * self.p2 * y
            j22 = (
                radial + 2.0 * y * y * drad_dr2 + 6.0 * self.p1 * y + 2.0 * self.p2 * x
            )

            det = j11 * j22 - j12 * j12
            if abs(det) > 1e-12:
                dx = (j22 * ex - j12 * ey) / det
                dy = (-j12 * ex + j11 * ey) / det
                x -= dx
                y -= dy
            else:
                tx = 2.0 * self.p1 * x * y + self.p2 * (r2 + 2.0 * x * x)
                ty = self.p1 * (r2 + 2.0 * y * y) + 2.0 * self.p2 * x * y
                x = (xd_tgt - tx) / radial
                y = (yd_tgt - ty) / radial

        return (x, y)

    def undistort(
        self,
        u: float,
        v: float,
        *,
        max_iters: int = 12,
        tol: float = 1e-11,
    ) -> FloatArray:
        """Return undistorted ideal pinhole pixel coordinates `[u_u, v_u]`."""
        x, y = self.undistort_normalized(u, v, max_iters=max_iters, tol=tol)
        return np.array(
            [self.fx * x + self.cx, self.fy * y + self.cy],
            dtype=np.float64,
        )

    def pixel_to_ray(self, u: float, v: float) -> FloatArray:
        """Convert distorted image pixel `(u, v)` to unit 3D camera-frame ray."""
        x, y = self.undistort_normalized(u, v)
        vec = np.array([x, y, 1.0], dtype=np.float64)
        return vec / float(np.linalg.norm(vec))


def solve_hand_eye_park_martin(
    motions_a: Sequence[FloatArray],
    motions_b: Sequence[FloatArray],
    *,
    min_rotation_rad: float = 1e-3,
) -> FloatArray:
    """Solve `A_k X = X B_k` on `SE(3)` using the Park & Martin (1994) Lie solver.

    Uses `so(3)` logarithmic rotation vectors to compute the exact least-squares
    rotation `R_X in SO(3)` via SVD polar projection, followed by stacked linear
    least squares `(R_{A,k} - I) t_X = R_X t_{B,k} - t_{A,k}` for translation `t_X`.
    """
    if len(motions_a) != len(motions_b):
        raise ValueError(
            f"Expected equal motion counts, got {len(motions_a)} vs {len(motions_b)}"
        )
    if len(motions_a) < 2:
        raise ValueError(f"Need at least 2 motion pairs, got {len(motions_a)}")

    m_mat = np.zeros((3, 3), dtype=np.float64)
    rot_pairs: list[tuple[FloatArray, FloatArray]] = []
    used = 0

    for raw_a, raw_b in zip(motions_a, motions_b, strict=True):
        a = np.asarray(raw_a, dtype=np.float64).reshape(4, 4)
        b = np.asarray(raw_b, dtype=np.float64).reshape(4, 4)
        alpha = _so3_log(a[:3, :3])
        beta = _so3_log(b[:3, :3])
        if float(np.linalg.norm(alpha)) < min_rotation_rad:
            continue
        if float(np.linalg.norm(beta)) < min_rotation_rad:
            continue
        m_mat += np.outer(alpha, beta)
        rot_pairs.append((a, b))
        used += 1

    if used < 2:
        raise ValueError(
            "Insufficient non-trivial rotational motions for Park-Martin solve."
        )

    u_mat, singular_vals, vt_mat = np.linalg.svd(m_mat)
    if float(singular_vals[1]) <= 1e-6:
        raise ValueError(
            "Calibration rotations are nearly parallel; rotation X is unobservable."
        )

    det_sign = 1.0 if float(np.linalg.det(u_mat @ vt_mat)) >= 0.0 else -1.0
    r_x = u_mat @ np.diag([1.0, 1.0, det_sign]) @ vt_mat

    eye3 = np.eye(3, dtype=np.float64)
    lhs_blocks: list[FloatArray] = []
    rhs_blocks: list[FloatArray] = []
    for a, b in rot_pairs:
        lhs_blocks.append(a[:3, :3] - eye3)
        rhs_blocks.append(r_x @ b[:3, 3] - a[:3, 3])

    lhs = np.vstack(lhs_blocks)
    rhs = np.concatenate(rhs_blocks)
    t_x, _, rank, _ = np.linalg.lstsq(lhs, rhs, rcond=None)
    if int(rank) < 3:
        raise ValueError(
            "Translation system is rank-deficient; check calibration excitation."
        )

    x_out = np.eye(4, dtype=np.float64)
    x_out[:3, :3] = r_x
    x_out[:3, 3] = t_x.reshape(3)
    return x_out


def solve_hand_eye_from_observations(
    base_to_tcp: Sequence[FloatArray],
    world_to_cam: Sequence[FloatArray],
    *,
    min_pair_angle_rad: float = 0.08,
) -> FloatArray:
    """Recover `X = T_tcp_cam` from paired `(T_base_tcp, T_world_to_cam)` poses.

    Here `T_base_tcp` maps TCP points into the robot base frame
    (`p_base = T_base_tcp @ p_tcp`), and `T_world_to_cam` maps world target points
    into the camera frame (`p_cam = T_world_to_cam @ p_world`, as returned by PnP).
    Since `T_base_world = G_i @ X @ C_i` is constant across stationary target views,
    each pair `(i, j)` satisfies `A_ij X = X B_ij` with
    `A_ij = inv(G_j) @ G_i` and `B_ij = C_j @ inv(C_i)`.
    """
    n = len(base_to_tcp)
    if n != len(world_to_cam):
        raise ValueError(f"Expected equal pose counts, got {n} vs {len(world_to_cam)}")
    if n < 3:
        raise ValueError(f"Need at least 3 hand-eye observations, got {n}")

    motions_a: list[FloatArray] = []
    motions_b: list[FloatArray] = []
    g_list = [np.asarray(g, dtype=np.float64).reshape(4, 4) for g in base_to_tcp]
    c_list = [np.asarray(c, dtype=np.float64).reshape(4, 4) for c in world_to_cam]

    for i in range(n):
        c_i_inv = np.linalg.inv(c_list[i])
        for j in range(i + 1, n):
            a_ij = np.linalg.inv(g_list[j]) @ g_list[i]
            if float(np.linalg.norm(_so3_log(a_ij[:3, :3]))) < min_pair_angle_rad:
                continue
            b_ij = c_list[j] @ c_i_inv
            motions_a.append(a_ij)
            motions_b.append(b_ij)

    return solve_hand_eye_park_martin(motions_a, motions_b)


def se3_interpolate(
    pose_a: FloatArray,
    pose_b: FloatArray,
    alpha: float,
) -> FloatArray:
    """Geodesic interpolation on SE(3) between `pose_a` (alpha=0) and `pose_b` (alpha=1)."""
    t = max(0.0, min(1.0, float(alpha)))
    ta = np.asarray(pose_a, dtype=np.float64).reshape(4, 4)
    tb = np.asarray(pose_b, dtype=np.float64).reshape(4, 4)
    r_delta = ta[:3, :3].T @ tb[:3, :3]
    phi = _so3_log(r_delta)
    r_interp = ta[:3, :3] @ _so3_exp(t * phi)

    out = np.eye(4, dtype=np.float64)
    out[:3, :3] = r_interp
    out[:3, 3] = (1.0 - t) * ta[:3, 3] + t * tb[:3, 3]
    return out


@dataclass(frozen=True, slots=True)
class PoseSample:
    """Timestamped kinematic state sample for lag-free camera pose lookup."""

    timestamp_s: float
    rail_m: float
    joints_rad: tuple[float, ...]
    flange_pose: FloatArray
    cam_pose: FloatArray


class PoseHistoryBuffer:
    """Ring buffer of timestamped poses with monotonic linear/SO(3) lookup."""

    def __init__(self, maxlen: int = 256) -> None:
        if maxlen < 2:
            raise ValueError(f"PoseHistoryBuffer maxlen must be >= 2, got {maxlen}")
        self._samples: deque[PoseSample] = deque(maxlen=maxlen)

    def push(
        self,
        timestamp_s: float,
        rail_m: float,
        joints_rad: Sequence[float],
        flange_pose: FloatArray,
        cam_pose: FloatArray,
    ) -> None:
        """Append a monotonic pose sample."""
        ts = float(timestamp_s)
        if self._samples and ts < self._samples[-1].timestamp_s:
            raise ValueError(
                "PoseHistoryBuffer requires non-decreasing timestamps: "
                f"{ts} < {self._samples[-1].timestamp_s}"
            )
        self._samples.append(
            PoseSample(
                timestamp_s=ts,
                rail_m=float(rail_m),
                joints_rad=tuple(float(v) for v in joints_rad),
                flange_pose=np.asarray(flange_pose, dtype=np.float64)
                .reshape(4, 4)
                .copy(),
                cam_pose=np.asarray(cam_pose, dtype=np.float64).reshape(4, 4).copy(),
            )
        )

    def __len__(self) -> int:
        return len(self._samples)

    def lookup(self, timestamp_s: float) -> PoseSample | None:
        """Return interpolated `PoseSample` at `timestamp_s`, clamped at ends."""
        n = len(self._samples)
        if n == 0:
            return None
        ts = float(timestamp_s)
        if n == 1 or ts <= self._samples[0].timestamp_s:
            return self._samples[0]
        if ts >= self._samples[-1].timestamp_s:
            return self._samples[-1]

        times = [s.timestamp_s for s in self._samples]
        idx = bisect_right(times, ts)
        s0 = self._samples[idx - 1]
        s1 = self._samples[idx]
        dt = s1.timestamp_s - s0.timestamp_s
        alpha = 0.0 if dt <= 1e-12 else (ts - s0.timestamp_s) / dt
        joints = tuple(
            (1.0 - alpha) * a + alpha * b
            for a, b in zip(s0.joints_rad, s1.joints_rad, strict=True)
        )
        return PoseSample(
            timestamp_s=ts,
            rail_m=(1.0 - alpha) * s0.rail_m + alpha * s1.rail_m,
            joints_rad=joints,
            flange_pose=se3_interpolate(s0.flange_pose, s1.flange_pose, alpha),
            cam_pose=se3_interpolate(s0.cam_pose, s1.cam_pose, alpha),
        )


def _convex_hull_area_2d(points_xy: Sequence[Sequence[float]]) -> float:
    pts = sorted({(float(p[0]), float(p[1])) for p in points_xy})
    if len(pts) < 3:
        return 0.0

    def cross(
        o: tuple[float, float], a: tuple[float, float], b: tuple[float, float]
    ) -> float:
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower: list[tuple[float, float]] = []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0.0:
            lower.pop()
        lower.append(p)
    upper: list[tuple[float, float]] = []
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0.0:
            upper.pop()
        upper.append(p)
    hull = lower[:-1] + upper[:-1]
    if len(hull) < 3:
        return 0.0
    area2 = 0.0
    for i in range(len(hull)):
        x1, y1 = hull[i]
        x2, y2 = hull[(i + 1) % len(hull)]
        area2 += x1 * y2 - x2 * y1
    return 0.5 * abs(area2)


def validate_floor_marker_geometry(
    camera_pos_world: Sequence[float] | FloatArray,
    marker_points_xy: Sequence[Sequence[float]],
    *,
    min_z_m: float = 0.20,
    min_hull_area_m2: float = 0.25,
) -> tuple[bool, str | None]:
    """Reject degenerate extrinsics poses (underground or narrow marker cluster).

    Returns `(True, None)` when valid, otherwise
    `(False, "cmd.calib.degenerate_geometry")` per REQ-CAL-011.
    """
    pos = np.asarray(camera_pos_world, dtype=np.float64).reshape(3)
    if not np.all(np.isfinite(pos)) or float(pos[2]) < float(min_z_m):
        return (False, "cmd.calib.degenerate_geometry")
    area = _convex_hull_area_2d(marker_points_xy)
    if area < float(min_hull_area_m2):
        return (False, "cmd.calib.degenerate_geometry")
    return (True, None)


__all__ = [
    "PinholeModel",
    "PoseHistoryBuffer",
    "PoseSample",
    "fov_deg_from_fx",
    "se3_exp",
    "se3_interpolate",
    "se3_log",
    "solve_hand_eye_from_observations",
    "solve_hand_eye_park_martin",
    "validate_floor_marker_geometry",
]
