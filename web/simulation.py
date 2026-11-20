"""Numerical integration in Robert Vanderbei’s original Saturn model."""

import json
from math import cos, pi, sin, sqrt
from typing import Any, TypedDict, cast

import numpy as np
from numpy.typing import NDArray

G = 1.177e-4
R0 = 0.01
METHODS = ("leapfrog", "rk4", "trapnewt", "animate")
Array = NDArray[np.float64]


class Preset(TypedDict):
    variable: bool
    bodies: list[list[float]]


def conditions(preset: Preset, count: int) -> Array:
    if count == len(preset["bodies"]):
        return np.array(preset["bodies"], dtype=np.float64)

    values = np.empty((count, 7), dtype=np.float64)
    values[0] = preset["bodies"][0]
    radius = 0.05
    mass = 0.01 * values[0, 0] / count
    speed = sqrt(G * values[0, 0] / radius) / radius * radius
    for index in range(1, count):
        angle = index / (count - 1.0) * 2 * pi
        x, y = cos(angle), sin(angle)
        values[index] = [
            mass,
            0.002,
            0xFFFFFF,
            radius * x,
            radius * y,
            -speed * y,
            speed * x,
        ]

    for axis in (5, 6):
        momentum = 0.0
        for index in range(1, count):
            momentum += float(values[index, 0] * values[index, axis])
        values[0, axis] = -momentum / values[0, 0]
    return values


def pair_delta(position: Array) -> tuple[Array, Array]:
    delta = position[None, :, :] - position[:, None, :]
    x, y = delta[..., 0], delta[..., 1]
    return delta, x * x + y * y


def ordered_sum(terms: Array, initial: Array | None = None) -> Array:
    if initial is not None:
        terms = np.concatenate((initial[:, None, :], terms), axis=1)
    return np.cumsum(terms, axis=1)[:, -1, :]


class Simulation:
    def __init__(
        self, preset: Preset, count: int, method: str, dt: float, static_force: float
    ) -> None:
        data = conditions(preset, count)
        self.positions: Array = data[:, 3:5].copy()
        self.velocities: Array = data[:, 5:7].copy()
        self.masses: Array = data[:, 0]
        self.radii = cast(list[float], data[:, 1].tolist())
        self.colors = [int(rgb) for rgb in data[:, 2]]
        self.dt = dt
        self.static_force = static_force
        self.method = method
        self.steps = 0
        self.time = 0.0
        self.acceleration: Array = np.zeros_like(self.positions)

    def force(
        self, positions: Array, softened: bool = True, electric: bool = False
    ) -> Array:
        delta, squared = pair_delta(positions)
        r = np.sqrt(squared)
        cube = r * r * r
        if softened:
            np.maximum(cube, R0 * R0 * R0, out=cube)
        np.fill_diagonal(cube, np.inf)
        if not softened and np.any(cube == 0):
            raise ValueError(
                "Two bodies coincide. Choose Runge–Kutta 4 to continue past "
                "this singularity with softened gravity."
            )
        masses = self.masses[None, :, None]
        gravity = G * masses * delta / cube[..., None]
        if not electric or self.static_force == 0:
            return ordered_sum(gravity)

        repulsion = np.zeros_like(gravity)
        repulsion[1:, 1:] = (
            -self.static_force * masses[:, 1:] * delta[1:, 1:] / cube[1:, 1:, None]
        )
        # Java accumulates gravity followed by repulsion for each source body.
        terms = np.stack((gravity, repulsion), axis=2)
        return ordered_sum(terms.reshape(len(self.masses), -1, 2))

    def runge_kutta(self, x: Array, v: Array) -> tuple[Array, Array, Array]:
        dt = self.dt
        k1x, k1v = dt * v, dt * self.force(x)
        k2x, k2v = dt * (v + k1v / 2), dt * self.force(x + k1x / 2)
        k3x, k3v = dt * (v + k2v / 2), dt * self.force(x + k2x / 2)
        a = self.force(x + k3x)
        k4x, k4v = dt * (v + k3v), dt * a
        return (
            x + (k1x / 6 + k2x / 3 + k3x / 3 + k4x / 6),
            v + (k1v / 6 + k2v / 3 + k3v / 3 + k4v / 6),
            a,
        )

    def trap_newt(self, x: Array, v: Array) -> tuple[Array, Array, Array]:
        a = self.force(x, softened=False)
        delta, squared = pair_delta(x)
        r: Array = np.sqrt(squared)
        r2 = r * r
        fifth = r * r * r * r * r
        np.fill_diagonal(fifth, np.inf)

        def correction(vector: Array, scale: float) -> Array:
            source, target = vector[None, :, :], vector[:, None, :]
            dot_source = delta[..., 0] * source[..., 0] + delta[..., 1] * source[..., 1]
            dot_target = delta[..., 0] * target[..., 0] + delta[..., 1] * target[..., 1]
            coeff = scale * G * self.masses[None, :, None]
            return (
                coeff
                * (r2[..., None] * source - 3 * delta * dot_source[..., None])
                / fifth[..., None]
                - coeff
                * (r2[..., None] * target - 3 * delta * dot_target[..., None])
                / fifth[..., None]
            )

        dt2 = self.dt * self.dt
        first = ordered_sum(correction(v, dt2 / 2), a * self.dt)
        second = ordered_sum(correction(first, dt2 / 4), first)
        return x + self.dt * (v + second / 2), v + second, a

    def advance(self, steps: int) -> None:
        if type(steps) is not int or not 1 <= steps <= 500:
            raise ValueError("Use 1 to 500 steps per update.")
        try:
            with np.errstate(divide="raise", invalid="raise", over="raise"):
                for _ in range(steps):
                    x, v = self.positions, self.velocities
                    if self.method == "rk4":
                        x, v, self.acceleration = self.runge_kutta(x, v)
                    elif self.method == "trapnewt":
                        x, v, self.acceleration = self.trap_newt(x, v)
                    elif self.method == "leapfrog":
                        x = x + v * self.dt
                        a = self.force(x, electric=True)
                        v, self.acceleration = v + a * self.dt, a
                    if not np.isfinite(x).all() or not np.isfinite(v).all():
                        raise FloatingPointError("Non-finite position or velocity.")
                    self.positions, self.velocities = x, v
                    self.steps += 1
                    self.time += self.dt
        except FloatingPointError as error:
            raise ValueError(
                "The integrator reached a singularity or exceeded its numerical range."
            ) from error

    def frame(self) -> tuple[int, float, list[list[float]]]:
        return self.steps, self.time, cast(list[list[float]], self.positions.tolist())

    def reference(self) -> tuple[list[float], list[int]]:
        return self.radii, self.colors

    def set_timing(self, dt: float, static_force: float) -> None:
        step = real(dt, 1e-8, 0.2, "Time step")
        strength = real(static_force, -1000, 1000, "Static electricity")
        self.dt, self.static_force = step, strength


def real(value: Any, low: float, high: float, name: str) -> float:
    if type(value) not in (float, int) or not low <= value <= high:
        raise ValueError(f"{name} must be a number from {low:g} to {high:g}.")
    return float(value)


def create(parameters: str, exported: str) -> Simulation:
    options = json.loads(parameters)
    if not isinstance(options, dict):
        raise ValueError("Choose an integrator and simulation parameters.")
    preset = cast(Preset, json.loads(exported))
    count, method = options.get("count"), options.get("method")
    if type(count) is not int or not 2 <= count <= 200:
        raise ValueError("Use 2 to 200 bodies.")
    if not preset["variable"] and count != len(preset["bodies"]):
        raise ValueError("This preset has a fixed number of bodies.")
    if not isinstance(method, str) or method not in METHODS:
        raise ValueError("Choose a supported integrator.")
    dt = real(options.get("dt"), 1e-8, 0.2, "Time step")
    static_force = real(options.get("static_force"), -1000, 1000, "Static electricity")
    return Simulation(preset, count, method, dt, static_force)
