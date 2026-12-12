"""Cross-check B against closed forms without reading the generators or method A."""

import cmath
import math
import unittest

from mpmath import mp

from design_checks import b_dynamics as motion
from design_checks import b_wells as wells


def _prompt(model, unit, parameters):
    return (model + f"\nReturn at least 6 significant figures in {unit}, within 0.1% of the exact value."
            + "\nParameters\n" + parameters)


def _pendulum(theta):
    return _prompt(motion._PENDULUM, "s", f"l = 1.125 m\ng = 9.810 m/s^2\ntheta = {theta} deg")


def _duffing(c, k3, force, omega):
    return _prompt(motion._DUFFING, "m",
                   f"m = 1.215 kg\nc = {c} kg/s\nk = 1.133 N/m\nk3 = {k3} N/m^3\n"
                   f"F = {force} N\nomega = {omega} rad/s\nx0 = 0.9072 m\nv0 = 0.4145 m/s\nt = 2.800 s")


def _orbit(mass, eps):
    return _prompt(motion._ORBIT, "rad", f"m = {mass} kg\nk = 1.306 J*m\nepsilon = {eps} J*m^3\n"
                   "r_min = 1.032 m\nr_max = 2.965 m")


def _polynomial(b, d, n):
    return _prompt(wells._POLYNOMIAL, "meV",
                   f"A = 0.7123 meV*nm^2\na = 1.278 meV/nm^2\nb = {b} meV/nm^4\nd = {d} meV/nm^3\nn = {n} 1")


def _double(A, depth, a):
    return _prompt(wells._DOUBLE, "meV", f"A = {A} meV*nm^2\nV0 = {depth} meV\na = {a} nm")


class Motion(unittest.TestCase):
    def test_pendulum_all_amplitudes(self):
        for theta in (1.0, 4.25, 68.0, 112.7, 154.9):
            exact = 4*math.sqrt(1.125/9.81)*float(mp.ellipk(mp.sin(mp.radians(theta)/2)**2))
            for method in (motion.solve, motion.quadrature):
                self.assertAlmostEqual(method(_pendulum(theta)), exact, delta=2e-13)

    def test_undamped_duffing_elliptic_solution_with_nonzero_velocity(self):
        m, k, k3, x, v, t = 1.215, 1.133, 1.17, .9072, .4145, 2.8
        amplitude = mp.sqrt((mp.sqrt((k + k3*x*x)**2 + 2*m*k3*v*v) - k)/k3)
        frequency = mp.sqrt((k + k3*amplitude**2)/m)
        parameter = k3*amplitude**2/(2*m*frequency**2)
        phase = -mp.ellipf(mp.acos(x/amplitude), parameter)
        exact = amplitude * mp.ellipfun("cn", frequency*t + phase, parameter)
        self.assertAlmostEqual(motion.solve(_duffing(0, k3, 0, 0)), float(exact), delta=2e-13)

    def test_driven_linear_limit(self):
        m, c, k, force, w, x, v, t = 1.215, .18, 1.133, .752, 1.09, .9072, .4145, 2.8
        phasor = force / complex(k - m*w*w, c*w)
        alpha = c / (2*m)
        wd = math.sqrt(k/m - alpha*alpha)
        cosine = x - phasor.real
        sine = (v + w*phasor.imag + alpha*cosine)/wd
        exact = ((phasor*cmath.exp(1j*w*t)).real
                 + math.exp(-alpha*t)*(cosine*math.cos(wd*t) + sine*math.sin(wd*t)))
        self.assertAlmostEqual(motion.solve(_duffing(c, 0, force, w)), exact, delta=2e-13)

    def test_orbit_elliptic_solution_and_newtonian_limit(self):
        u, v = 1/1.032, 1/2.965
        for epsilon in (0, .035, .133, .206):
            exact = 0.0
            if epsilon:
                third = (1.306/epsilon - u*v)/(u + v)
                scale = math.sqrt((u + v + third)/(third - v))
                exact = 4*scale*float(mp.ellipk((u - v)/(third - v))) - 2*math.pi
            for mass in (.81, 1.732):
                for method in (motion.solve, motion.quadrature):
                    self.assertAlmostEqual(method(_orbit(mass, epsilon)), exact, delta=2e-13)

    def test_reject_malformed_or_unbound(self):
        for task in (_pendulum(1.1).replace("sin(q)", "cos(q)"), _pendulum(1.1).replace("deg", "rad"),
                     _orbit(1, 2), _duffing(0, 0, 0, 0).replace("rad/s", "Hz")):
            with self.assertRaises(ValueError):
                motion.solve(task)


class Wells(unittest.TestCase):
    def test_nodes_harmonic_and_weak_quartic(self):
        energy = math.sqrt(.7123*1.278)
        for n in range(5):
            self.assertAlmostEqual(wells.solve(_polynomial(0, 0, n)), (2*n+1)*energy, delta=3e-8)
        g = .001*math.sqrt(.7123/1.278**3)
        expansion = energy*(1 + .75*g - 21*g**2/16 + 333*g**3/64)
        self.assertAlmostEqual(wells.solve(_polynomial(.001, 0, 0)), expansion, delta=3e-10)

    def test_asymmetry_reflection_grid_and_box(self):
        for n in range(2, 5):
            task = _polynomial(4.72, 2.15, n)
            value = wells.solve(task)
            self.assertAlmostEqual(value, wells.solve(_polynomial(4.72, -2.15, n)), delta=1e-10)
            fine = wells._spectrum(task, cells=4000, extend=1.125)[0]
            self.assertAlmostEqual(value, fine, delta=2e-8*fine)

    def test_extreme_depths_splitting_scale_grid_and_box(self):
        for depth in (16, 51.84):  # depth/harmonic quantum = 1 and 1.8
            task = _double(1, depth, 1)
            gap = wells.solve(task)
            self.assertGreater(gap, 0)
            self.assertAlmostEqual(gap, wells.solve(_double(4, depth, 2)), delta=1e-11)
            ground, odd = wells._spectrum(task, cells=4000, extend=1.125)
            self.assertAlmostEqual(gap, odd - ground, delta=2e-8*gap)

    def test_reject_model_or_index_mismatch(self):
        for task in (_double(1, 16, 1).replace("E_1 - E_0", "E_0 - E_1"),
                     _polynomial(0, 0, "2.0"), _polynomial(0, 0, 2).replace("meV/nm^2", "meV/nm")):
            with self.assertRaises(ValueError):
                wells.solve(task)
