"""Independent controls for the prompt-only solvers. No generator or A imports."""

from math import cos, exp, sin, sqrt, tanh
import unittest

import numpy as np
from scipy.linalg import expm

from design_checks import b_ising as ising, b_lindblad as atoms, b_quench as spins


def _costs(width, height):
    """Enumerate ALL spin states in chunks using rotations of packed bits."""
    n = width * height
    mask = (1 << n) - 1
    row = (1 << width) - 1
    first = mask // row
    block = 1 << 17
    for start in range(0, 1 << n, block):
        s = np.arange(start, min(start + block, 1 << n), dtype=np.uint32)
        horizontal = ((s & (mask - first)) >> 1) | ((s & first) << (width - 1))
        vertical = (s >> width) | ((s & row) << (n - width))
        yield np.bitwise_count(s ^ horizontal), np.bitwise_count(s ^ vertical)


class KaufmanTest(unittest.TestCase):
    def test_every_torus_against_enumeration(self):
        for width, height in ((3, 3), (4, 4), (4, 5), (4, 6)):
            with self.subTest(width=width, height=height):
                ratio = 0.84
                root = ising.leading(ratio, width, height)
                points = np.array([0.41, 0.18 + 0.24j, root])
                costs = np.arange(width * height + 1)
                x = np.exp(-2 * np.outer(points, costs))
                y = np.exp(-2 * ratio * np.outer(points, costs))
                exact = np.zeros(len(points), dtype=complex)
                for bx, by in _costs(width, height):
                    for i in range(len(points)):
                        exact[i] += np.sum(x[i, bx] * y[i, by])
                np.testing.assert_allclose(
                    ising.kaufman(points, ratio, width, height), exact, rtol=1e-12, atol=1e-12
                )
                self.assertLess(abs(exact[-1]), 1e-12)
                self.assertEqual(ising._winding(0.99 * root.imag, ratio, width, height), 0)

    def test_isotropic_all_roots(self):
        # For equal couplings, x=exp(-2*z) turns the enumerated sum into
        # a finite polynomial. Inspect all roots in its principal strip.
        bx, by = next(_costs(4, 4))
        roots = np.polynomial.polynomial.polyroots(np.bincount(bx + by))
        beta = -np.log(roots) / 2
        first = min((z for z in beta if z.real > 1e-8 and z.imag > 0), key=lambda z: z.imag)
        self.assertLess(abs(first - ising.leading(1, 4, 4)), 1e-11)

    def test_thermal_moments_below_and_above_transition(self):
        for width, height in ((3, 3), (4, 4)):
            bx, by = next(_costs(width, height))
            n, ratio, jx = width * height, 1.27, 0.73
            energy = jx * (2 * (bx + ratio * by) - n * (1 + ratio))
            for kt in (0.85, 1.76, 2.34):
                w = np.exp(-energy / kt)
                mean = np.average(energy, weights=w)
                c = np.average((energy - mean)**2, weights=w) / (kt**2 * n)
                params = (jx / kt, ratio, width, height, jx)
                self.assertAlmostEqual(ising._thermal(*params, False), mean / n, places=11)
                self.assertAlmostEqual(ising._thermal(*params, True), c, places=11)

    def test_open_chain_and_invalid_boundary_text(self):
        prompt = (
            ising._LATTICE + "Both directions are open. " + ising._CHAIN + ising._Z + ising._U
            + "\nReturn at least 6 significant figures in meV, within 0.1% of the exact value."
            "\nParameters\nLx = 4 1\nLy = 1 1\nJx = 1.220 meV\nkBT = 25.04 meV"
        )
        self.assertAlmostEqual(ising.solve(prompt), -0.75 * 1.22 * tanh(1.22 / 25.04))
        with self.assertRaises(ValueError):
            ising.solve(prompt.replace("open.", "periodic."))


class QuenchTest(unittest.TestCase):
    def test_two_site_closed_form(self):
        for detuning in (0, 0.85):
            j, t = 1.42, 2.93
            w = sqrt(j**2 + detuning**2)
            expected = 1 - 2 * (j / w)**2 * sin(w * t / 2)**2
            result = spins.imbalance(j, 1.5, [-0.76, -0.76 + detuning], t)
            self.assertAlmostEqual(result, expected, places=13)

    def test_free_fermions(self):
        for n in (3, 4, 6, 8, 9, 10):
            j, t = 1.23, 3.15
            fields = np.cos(1.31 * np.arange(n))
            hopping = np.diag(np.full(n - 1, j / 2), 1)
            u = expm(-1j * t * (np.diag(fields) + hopping + hopping.T))
            occupied = (abs(u[:, ::2])**2).sum(axis=1)
            expected = (-1)**np.arange(n) @ (2 * occupied - 1) / n
            self.assertAlmostEqual(spins.imbalance(j, 0.0, fields, t), expected, places=12)

    def test_uniform_shift_and_full_space(self):
        h = np.array([0.6, 0.1, -0.3, 0.4, -0.05, -0.87])
        self.assertEqual(spins._operators(len(h))[0].shape, (64, 64))
        self.assertAlmostEqual(
            spins.imbalance(1.26, 0.72, h, 2.1), spins.imbalance(1.26, 0.72, h + 1.5, 2.1),
            places=12,
        )

    def test_parser_rejects_model_and_units_drift(self):
        prompt = (
            spins._H + "Set h_j=h. " + spins._END
            + "\nReturn at least 6 significant figures in 1, within ±0.001."
            "\nParameters\nN = 2 1\nJ = 1.500 rad/ps\nDelta = 0.5000 1\nh = 1.000 rad/ps\nt = 0.1000 ps"
        )
        self.assertAlmostEqual(spins.solve(prompt), cos(0.15), places=13)
        for changed in (prompt.replace("/2 for", " for"), prompt.replace("rad/ps", "Hz"),
                        prompt + "\nN = 2 1", prompt.replace("h_j=h.", "h_j=2h.")):
            with self.assertRaises(ValueError):
                spins.solve(changed)


class OpenSystemTest(unittest.TestCase):
    def test_diagonal_dynamics(self):
        for n in (1, 2, 3):
            p = atoms.population(n, 0, 0.5, 0.4, 1.9, 0.7, 0.31, 2.1)
            self.assertAlmostEqual(p, exp(-0.7 * 2.1), places=10)

    def test_resonant_optical_bloch(self):
        # For uncoupled sites the first inversion obeys z''+(a+gamma)z'
        # +(Omega^2+a gamma)z = -a gamma, z(0)=1, z'(0)=-2 gamma.
        for phi in (0, 0.24):
            omega, gamma, t = 1.72, 0.81, 2.64
            a = gamma / 2 + phi
            beta = (gamma + a) / 2
            w = sqrt(omega**2 + a * gamma - beta**2)
            steady = -a * gamma / (omega**2 + a * gamma)
            sine = (beta * (1 - steady) - 2 * gamma) / w
            z = steady + exp(-beta * t) * ((1 - steady) * cos(w * t) + sine * sin(w * t))
            for n in (1, 2, 3):
                p = atoms.population(n, omega, 0, 0.31, 0, gamma, phi, t)
                self.assertAlmostEqual(p, (1 + z) / 2, places=10)

    def test_unitary_interacting_limit(self):
        # Independent tensor ordering: first site on the left.
        eye = np.eye(2)
        p, x = np.diag([0, 1]), np.array([[0., 1.], [1., 0.]])
        drive, d, gradient, j, t = 1.62, -0.76, 0.45, 1.21, 3.16

        def lift(a, b, c):
            return np.kron(a, np.kron(b, c))

        h = (lift(drive * x / 2 + d * p, eye, eye)
             + lift(eye, drive * x / 2 + (d + gradient) * p, eye)
             + lift(eye, eye, drive * x / 2 + (d + 2 * gradient) * p)
             + j * (lift(p, p, eye) + lift(eye, p, p)))
        state = expm(-1j * h * t)[:, -1]
        actual = atoms.population(3, drive, d, gradient, j, 0, 0, t)
        self.assertAlmostEqual(actual, sum(abs(state[4:])**2), places=10)

    def test_parser_rejects_jump_convention_change(self):
        prompt = (
            atoms._MODEL + "\nReturn at least 6 significant figures in 1, within ±0.001."
            "\nParameters\nN = 1 1\nOmega = 0 rad/us\ndelta = 0 rad/us\nb = 0 rad/us\nJ = 0 rad/us"
            "\ngamma = 1.200 1/us\nphi = 0.3100 1/us\nt = 0.4000 us"
        )
        self.assertAlmostEqual(atoms.solve(prompt), exp(-0.48), places=10)
        with self.assertRaises(ValueError):
            atoms.solve(prompt.replace("phi/2", "phi"))
