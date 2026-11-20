import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Any, ClassVar

import numpy as np

from web.simulation import create

ROOT = Path(__file__).resolve().parents[1]
METHODS = {
    "leapfrog": "LeapFrog",
    "rk4": "RungeKutta4",
    "trapnewt": "TrapNewt",
    "animate": "Animate Only",
}


class SaturnTest(unittest.TestCase):
    directory: ClassVar[str]
    presets: ClassVar[dict[str, Any]]

    @classmethod
    def setUpClass(cls) -> None:
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.directory = directory.name
        subprocess.run(
            [
                "javac",
                "--release",
                "25",
                "-d",
                cls.directory,
                *sorted((ROOT / "astro/galaxy").glob("*.java")),
                *sorted((ROOT / "myutil").glob("*.java")),
                ROOT / "scripts/OrbitReference.java",
            ],
            check=True,
            timeout=60,
        )
        cls.presets = {preset["name"]: preset for preset in cls.java("catalog")}

    @classmethod
    def java(cls, *args: str) -> list[Any]:
        output = subprocess.check_output(
            [
                "java",
                "--add-opens",
                "java.base/java.lang=ALL-UNNAMED",
                "-Djava.awt.headless=true",
                "-cp",
                cls.directory,
                "astro.galaxy.OrbitReference",
                *args,
            ],
            text=True,
            timeout=45,
        )
        result = json.loads(output.splitlines()[-1])
        assert isinstance(result, list)
        return result

    def compare(
        self,
        name: str,
        method: str,
        count: int | None = None,
        static_force: float = 0.0002354,
        dt: float | None = None,
    ) -> None:
        preset = self.presets[name]
        model = create(
            json.dumps(
                {
                    "method": method,
                    "dt": preset["dt"] if dt is None else dt,
                    "static_force": static_force,
                    "count": len(preset["bodies"]) if count is None else count,
                }
            ),
            json.dumps(preset),
        )
        before = 0
        for step, elapsed, angle, bodies, derivatives in self.java(
            "trace",
            name,
            METHODS[method],
            "" if count is None else str(count),
            str(static_force),
            "" if dt is None else str(dt),
            "0",
            "1",
            "16",
            "32",
        ):
            if step > before:
                model.advance(step - before)
            body_data = np.array(bodies)
            actual = np.column_stack((model.positions, model.velocities))
            np.testing.assert_allclose(actual, body_data[:, 3:], rtol=2e-11, atol=1e-11)
            np.testing.assert_allclose(model.masses, body_data[:, 0], rtol=2e-14)
            np.testing.assert_array_equal(model.radii, body_data[:, 1])
            np.testing.assert_array_equal(model.colors, body_data[:, 2])
            np.testing.assert_allclose(
                model.acceleration,
                derivatives,
                rtol=2e-10,
                atol=2e-10,
            )
            self.assertEqual(model.time, elapsed)
            self.assertEqual(angle, 0.0)
            before = step

    def test_site_ships_the_original_presets_and_parameters(self) -> None:
        self.assertEqual(list(self.presets), ["Saturn"])
        deployed = json.loads((ROOT / "build/site/presets.json").read_text())
        self.assertEqual(deployed, list(self.presets.values()))

    def test_all_integrator_branches_with_static_electricity(self) -> None:
        for method in METHODS:
            with self.subTest(method=method):
                self.compare("Saturn", method)

    def test_leapfrog_preserves_softened_ring_force_at_varied_counts(self) -> None:
        for count, static_force in ((2, 0.0002354), (31, -0.0002354), (200, 0)):
            with self.subTest(count=count, static_force=static_force):
                self.compare("Saturn", "leapfrog", count, static_force, 0.00002)

    def test_only_ring_particles_receive_electric_acceleration(self) -> None:
        preset = json.dumps(self.presets["Saturn"])
        params = {"count": 100, "dt": 0.00001, "method": "leapfrog", "static_force": 0}
        neutral = create(json.dumps(params), preset)
        charged = create(json.dumps(params), preset)
        charged.set_timing(0.00001, 0.0002354)
        neutral.advance(1)
        charged.advance(1)
        np.testing.assert_array_equal(neutral.positions, charged.positions)
        np.testing.assert_array_equal(neutral.acceleration[0], charged.acceleration[0])
        self.assertGreater(
            float(np.linalg.norm(neutral.acceleration[1:] - charged.acceleration[1:])),
            1.0,
        )
