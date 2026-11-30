"""3D multi-view ray triangulation and 6-DOF port-pose EKF with anisotropy."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum

import numpy as np
from numpy.typing import NDArray

FloatArray = NDArray[np.float64]


@dataclass(frozen=True, slots=True)
class Ray3D:
    """Weighted 3D camera observation ray `p(t) = origin + t * direction`."""

    origin: FloatArray
    direction: FloatArray
    weight: float = 1.0

    def __post_init__(self) -> None:
        orig = np.asarray(self.origin, dtype=np.float64).reshape(3)
        dir_raw = np.asarray(self.direction, dtype=np.float64).reshape(3)
        norm = float(np.linalg.norm(dir_raw))
        if norm <= 1e-12:
            raise ValueError("Ray3D direction must have non-zero norm.")
        if self.weight <= 0.0:
            raise ValueError(f"Ray3D weight must be positive, got {self.weight}")
        object.__setattr__(self, "origin", orig)
        object.__setattr__(self, "direction", dir_raw / norm)


def triangulate_rays(
    rays: Sequence[Ray3D],
    *,
    min_singular: float = 1e-6,
) -> tuple[FloatArray, float]:
    """Solve weighted least-squares intersection of two or more 3D rays.

    Minimizes `sum_i w_i * ||(I - d_i d_i^T) (x - o_i)||^2`. Returns
    `(point_world, rms_residual_m)`.
    """
    if len(rays) < 2:
        raise ValueError(f"Need at least 2 rays to triangulate, got {len(rays)}")

    eye3 = np.eye(3, dtype=np.float64)
    a_mat = np.zeros((3, 3), dtype=np.float64)
    b_vec = np.zeros(3, dtype=np.float64)

    for ray in rays:
        d = ray.direction.reshape(3, 1)
        proj = eye3 - d @ d.T
        a_mat += ray.weight * proj
        b_vec += ray.weight * (proj @ ray.origin)

    eigvals = np.linalg.eigvalsh(a_mat)
    if float(eigvals[0]) <= min_singular:
        raise ValueError(
            "Rays are parallel or poorly conditioned for 3D triangulation."
        )

    point = np.linalg.solve(a_mat, b_vec)
    sq_sum = 0.0
    w_sum = 0.0
    for ray in rays:
        diff = point - ray.origin
        perp = diff - float(np.dot(diff, ray.direction)) * ray.direction
        sq_sum += ray.weight * float(np.dot(perp, perp))
        w_sum += ray.weight
    rms_m = math.sqrt(sq_sum / max(1e-12, w_sum))
    return (point, rms_m)


def _rodrigues_so3(axis: FloatArray, angle: float) -> FloatArray:
    """Compute SO(3) rotation matrix for unit `axis` and scalar `angle` (rad)."""
    ax = np.asarray(axis, dtype=np.float64).reshape(3)
    norm = float(np.linalg.norm(ax))
    if norm <= 1e-12 or abs(angle) <= 1e-12:
        return np.eye(3, dtype=np.float64)
    u = ax / norm
    k_mat = np.array(
        [
            [0.0, -u[2], u[1]],
            [u[2], 0.0, -u[0]],
            [-u[1], u[0], 0.0],
        ],
        dtype=np.float64,
    )
    return (
        np.eye(3, dtype=np.float64)
        + math.sin(angle) * k_mat
        + (1.0 - math.cos(angle)) * (k_mat @ k_mat)
    )


@dataclass(frozen=True, slots=True)
class PortEstimate:
    """Snapshot produced by an accepted (or re-locked) `PortPoseEKF` update."""

    position: FloatArray
    normal: FloatArray
    covariance: FloatArray
    sigma_lateral_m: float
    sigma_range_m: float
    residual_m: float
    meas_count: int
    mahalanobis_d2: float
    relocked: bool


class PortPoseEKF:
    """6-DOF error-state EKF fusing noisy 3D port observations in world frame.

    Models `6:1` optical-axis vs lateral range noise anisotropy in the current
    camera frame and gates gross outliers with a 3-DOF chi-square Mahalanobis
    test (`chi2(df=3, 0.99) = 11.34`, REQ-MIS-038).
    """

    CHI2_3_GATE: float = 11.34
    RANGE_TO_LATERAL_RATIO: float = 6.0
    INNOV_MIN_GATE_M: float = 0.015
    RELOCK_STREAK: int = 3

    def __init__(self) -> None:
        self.position: FloatArray | None = None
        self.normal: FloatArray = np.array([0.0, 1.0, 0.0], dtype=np.float64)
        self.covariance: FloatArray = np.diag([0.008**2] * 3 + [0.08**2] * 3).astype(
            np.float64
        )
        self.meas_count: int = 0
        self.residual_m: float = 0.008
        self.sigma_lateral_m: float = 0.008
        self.reject_streak: int = 0
        self.rejected_total: int = 0

    def reset(self) -> None:
        """Reset filter state and diagnostics back to uninitialized priors."""
        self.position = None
        self.normal = np.array([0.0, 1.0, 0.0], dtype=np.float64)
        self.covariance = np.diag([0.008**2] * 3 + [0.08**2] * 3).astype(np.float64)
        self.meas_count = 0
        self.residual_m = 0.008
        self.sigma_lateral_m = 0.008
        self.reject_streak = 0
        self.rejected_total = 0

    def update(
        self,
        meas_pos: Sequence[float] | FloatArray,
        confidence: float,
        cam_to_world: FloatArray,
        meas_normal: Sequence[float] | FloatArray | None = None,
    ) -> PortEstimate | None:
        """Incorporate a 3D port position/normal measurement observed from `cam_to_world`.

        Returns `PortEstimate` on initialization, accepted fusion, or re-lock after
        `RELOCK_STREAK` consecutive rejected observations; returns `None` when a
        single transient outlier is rejected by the Mahalanobis gate.
        """
        meas_p = np.asarray(meas_pos, dtype=np.float64).reshape(3)
        cam_t = np.asarray(cam_to_world, dtype=np.float64).reshape(4, 4)
        cam_p = cam_t[:3, 3]
        r_cam = cam_t[:3, :3]

        if meas_normal is not None:
            mn = np.asarray(meas_normal, dtype=np.float64).reshape(3)
            mn_len = float(np.linalg.norm(mn))
            mn = mn / mn_len if mn_len > 1e-9 else self.normal.copy()
        else:
            mn = self.normal.copy()

        dist = float(np.linalg.norm(meas_p - cam_p))
        sig_lat = float(np.clip(0.0003 + 0.0018 * dist, 0.0004, 0.02))
        sig_rng = sig_lat * self.RANGE_TO_LATERAL_RATIO
        r_pos = r_cam @ np.diag([sig_lat**2, sig_lat**2, sig_rng**2]) @ r_cam.T
        conf_clamped = float(np.clip(confidence, 0.0, 1.0))
        sig_ang = math.radians(max(0.4, 3.0 * (1.0 - conf_clamped)))
        r_ori = (
            r_cam @ np.diag([sig_ang**2, sig_ang**2, (2.0 * sig_ang) ** 2]) @ r_cam.T
        )

        r_6 = np.zeros((6, 6), dtype=np.float64)
        r_6[:3, :3] = r_pos
        r_6[3:, 3:] = r_ori

        if self.position is None:
            return self._init_lock(
                meas_p,
                mn,
                r_6,
                sig_lat,
                sig_rng,
                residual_m=0.008,
                maha2=0.0,
                relocked=False,
            )

        v_p = meas_p - self.position
        innov = float(np.linalg.norm(v_p))
        s_pos = self.covariance[:3, :3] + r_pos + np.eye(3, dtype=np.float64) * 1e-9
        try:
            sol = np.linalg.solve(s_pos, v_p)
            maha2 = float(v_p @ sol)
        except np.linalg.LinAlgError:
            maha2 = (innov / max(1e-4, self.sigma_lateral_m)) ** 2

        if maha2 > self.CHI2_3_GATE and innov > self.INNOV_MIN_GATE_M:
            self.reject_streak += 1
            self.rejected_total += 1
            if self.reject_streak < self.RELOCK_STREAK:
                return None
            return self._init_lock(
                meas_p,
                mn,
                r_6,
                sig_lat,
                sig_rng,
                residual_m=innov,
                maha2=maha2,
                relocked=True,
            )

        self.reject_streak = 0
        q_6 = np.diag([1e-7, 1e-7, 1e-7, 2e-6, 2e-6, 2e-6]).astype(np.float64)
        p_pred = self.covariance + q_6
        s_6 = p_pred + r_6 + np.eye(6, dtype=np.float64) * 1e-10
        k_6 = p_pred @ np.linalg.inv(s_6)

        v_theta = np.cross(self.normal, mn)
        z_err = np.concatenate([v_p, v_theta])
        dx = k_6 @ z_err

        self.position = self.position + dx[:3]
        ang = float(np.linalg.norm(dx[3:]))
        if ang > 1e-9:
            n_new = _rodrigues_so3(dx[3:] / ang, ang) @ self.normal
            n_len = float(np.linalg.norm(n_new))
            if n_len > 1e-9:
                self.normal = n_new / n_len

        eye6 = np.eye(6, dtype=np.float64)
        i_kh = eye6 - k_6
        self.covariance = i_kh @ p_pred @ i_kh.T + k_6 @ r_6 @ k_6.T
        self.residual_m = 0.7 * self.residual_m + 0.3 * innov
        self.sigma_lateral_m = math.sqrt(
            float(np.min(np.linalg.eigvalsh(self.covariance[:3, :3])))
        )
        self.meas_count += 1

        return PortEstimate(
            position=self.position.copy(),
            normal=self.normal.copy(),
            covariance=self.covariance.copy(),
            sigma_lateral_m=self.sigma_lateral_m,
            sigma_range_m=sig_rng,
            residual_m=self.residual_m,
            meas_count=self.meas_count,
            mahalanobis_d2=maha2,
            relocked=False,
        )

    def _init_lock(
        self,
        meas_p: FloatArray,
        meas_normal: FloatArray,
        r_6: FloatArray,
        sig_lat: float,
        sig_rng: float,
        *,
        residual_m: float,
        maha2: float,
        relocked: bool,
    ) -> PortEstimate:
        self.position = meas_p.copy()
        self.normal = meas_normal.copy()
        self.covariance = r_6.copy()
        self.covariance[:3, :3] += np.eye(3, dtype=np.float64) * (0.002**2)
        self.meas_count = 1
        self.residual_m = residual_m
        self.sigma_lateral_m = sig_lat
        self.reject_streak = 0
        return PortEstimate(
            position=self.position.copy(),
            normal=self.normal.copy(),
            covariance=self.covariance.copy(),
            sigma_lateral_m=self.sigma_lateral_m,
            sigma_range_m=sig_rng,
            residual_m=self.residual_m,
            meas_count=self.meas_count,
            mahalanobis_d2=maha2,
            relocked=relocked,
        )


class UQVerdict(StrEnum):
    """Uncertainty gate verdict per REQ-PER-044."""

    PASS = "PASS"
    RETRY_NEW_VIEW = "RETRY_NEW_VIEW"
    ABORT = "ABORT"
    NONE = "NONE"


@dataclass(frozen=True, slots=True, kw_only=True)
class UQAssessment:
    """Detailed outcome of the 3-signal UQ gate (REQ-PER-043, REQ-PER-044)."""

    verdict: UQVerdict
    s1_pass: bool
    s2_pass: bool
    s3_pass: bool
    failed_codes: tuple[str, ...]


def evaluate_uq_gate(
    *,
    measured: bool,
    reproj_rms_px: float | None = None,
    inlier_ratio: float | None = None,
    ippe_has_solution: bool = True,
    ippe_second_exists: bool = False,
    ippe_trans_delta_mm: float | None = None,
    ippe_rot_delta_deg: float | None = None,
    ippe_second_reproj_px: float | None = None,
    mean_reproj_err_px: float | None = None,
    mean_poly_edge_px: float | None = None,
    points_ordered: bool = True,
) -> UQAssessment:
    """Evaluate uncertainty signals S1, S2, S3 and produce a `UQVerdict`.

    Rules match REQ-PER-043 and REQ-PER-044:
    - S1: `reproj_rms_px <= 0.80` and `inlier_ratio >= 0.85`.
    - S2: unique IPPE solution, OR `(trans_delta <= 3.0 mm and rot_delta <= 2.0 deg)`,
      OR `ippe_second_reproj_px >= 1.5 * reproj_rms_px`; fails when IPPE fails.
    - S3: `points_ordered` and `(1 - mean_reproj_err_px / mean_poly_edge_px) >= 0.85`.
    """
    if not measured:
        return UQAssessment(
            verdict=UQVerdict.NONE,
            s1_pass=False,
            s2_pass=False,
            s3_pass=False,
            failed_codes=(),
        )

    s1_pass = (
        reproj_rms_px is not None
        and inlier_ratio is not None
        and math.isfinite(reproj_rms_px)
        and math.isfinite(inlier_ratio)
        and reproj_rms_px <= 0.80
        and inlier_ratio >= 0.85
    )

    if not ippe_has_solution:
        s2_pass = False
    elif not ippe_second_exists:
        s2_pass = True
    else:
        close_amb = (
            ippe_trans_delta_mm is not None
            and ippe_rot_delta_deg is not None
            and ippe_trans_delta_mm <= 3.0
            and ippe_rot_delta_deg <= 2.0
        )
        clear_margin = (
            reproj_rms_px is not None
            and ippe_second_reproj_px is not None
            and ippe_second_reproj_px >= 1.5 * reproj_rms_px
        )
        s2_pass = close_amb or clear_margin

    s3_pass = False
    if (
        points_ordered
        and mean_reproj_err_px is not None
        and mean_poly_edge_px is not None
        and math.isfinite(mean_reproj_err_px)
        and math.isfinite(mean_poly_edge_px)
        and mean_poly_edge_px > 1e-6
    ):
        fit_score = 1.0 - (mean_reproj_err_px / mean_poly_edge_px)
        s3_pass = fit_score >= 0.85

    failed: list[str] = []
    if not s1_pass:
        failed.append("uq.s1_reprojection")
    if not s2_pass:
        failed.append("uq.s2_ambiguity")
    if not s3_pass:
        failed.append("uq.s3_correspondence")

    if len(failed) == 0:
        verdict = UQVerdict.PASS
    elif len(failed) == 1:
        verdict = UQVerdict.RETRY_NEW_VIEW
    else:
        verdict = UQVerdict.ABORT

    return UQAssessment(
        verdict=verdict,
        s1_pass=s1_pass,
        s2_pass=s2_pass,
        s3_pass=s3_pass,
        failed_codes=tuple(failed),
    )


__all__ = [
    "PortEstimate",
    "PortPoseEKF",
    "Ray3D",
    "UQAssessment",
    "UQVerdict",
    "evaluate_uq_gate",
    "triangulate_rays",
]
