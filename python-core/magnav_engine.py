"""
MagNav (Magnetic Navigation) Particle Filter Engine for ChakraSat AI.
Simulates GPS-denied positioning using Earth's crustal magnetic anomaly field (EMAG2 model).
"""
import argparse
import json
import numpy as np


def generate_crustal_map(size: int = 100) -> np.ndarray:
    """Generates a deterministic 2D crustal magnetic anomaly grid (in nanoteslas)."""
    x_grid, y_grid = np.meshgrid(np.linspace(0, 100, size), np.linspace(0, 100, size))
    # Background core field (~48,000 nT) + unique crustal magnetic hills & valleys
    return (
        48000.0
        + 320.0 * np.sin(x_grid / 10.0) * np.cos(y_grid / 8.0)
        + 160.0 * np.sin((x_grid + y_grid) / 5.0)
        + 90.0 * np.cos(x_grid / 3.5) * np.sin(y_grid / 4.2)
    )


def sample_map(mag_map: np.ndarray, x: float, y: float) -> float:
    size = mag_map.shape[0]
    ix = int(np.clip(round(x), 0, size - 1))
    iy = int(np.clip(round(y), 0, size - 1))
    return float(mag_map[iy, ix])


def run_magnav_trajectory(steps: int = 25, n_particles: int = 1000, seed: int = 42) -> dict:
    """Runs a full GPS-denied flight simulation and returns step-by-step particle convergence."""
    rng = np.random.default_rng(seed)
    mag_map = generate_crustal_map(100)

    true_x, true_y = 18.0, 22.0
    vx, vy = 1.6, 1.4  # km per step (northeast)

    # Scatter particles uniformly across the 100x100 km operational theater
    particles = rng.uniform(0.0, 100.0, size=(n_particles, 2))
    weights = np.ones(n_particles) / n_particles

    history = []
    for step in range(1, steps + 1):
        true_x = float(np.clip(true_x + vx, 0, 99))
        true_y = float(np.clip(true_y + vy, 0, 99))

        # Magnetometer reading with realistic 2.5 nT sensor noise
        measured_nt = sample_map(mag_map, true_x, true_y) + float(rng.normal(0, 2.5))

        # Propagate particles using inertial velocity + drift noise
        particles += np.array([vx, vy]) + rng.normal(0, 0.45, size=particles.shape)
        particles = np.clip(particles, 0.0, 99.0)

        # Compute likelihood weights
        ix = np.clip(np.round(particles[:, 0]).astype(int), 0, 99)
        iy = np.clip(np.round(particles[:, 1]).astype(int), 0, 99)
        predicted_nt = mag_map[iy, ix]
        diff = np.abs(predicted_nt - measured_nt)
        weights = np.exp(-(diff ** 2) / (2.0 * 12.0 ** 2)) + 1e-300
        weights /= np.sum(weights)

        # Systematic resampling
        indices = rng.choice(n_particles, size=n_particles, p=weights)
        particles = particles[indices]

        est_x = float(np.mean(particles[:, 0]))
        est_y = float(np.mean(particles[:, 1]))
        error_km = float(np.sqrt((est_x - true_x) ** 2 + (est_y - true_y) ** 2))

        # Downsample 80 particles for lightweight UI rendering
        sample_cloud = particles[:80].round(2).tolist()

        history.append({
            "step": step,
            "true_pos": [round(true_x, 2), round(true_y, 2)],
            "est_pos": [round(est_x, 2), round(est_y, 2)],
            "measured_nt": round(measured_nt, 1),
            "error_km": round(error_km, 2),
            "particle_cloud": sample_cloud,
        })

    return {
        "status": "ok",
        "n_particles": n_particles,
        "final_error_km": history[-1]["error_km"],
        "history": history,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--steps", type=int, default=25)
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args()

    result = run_magnav_trajectory(steps=args.steps)
    if args.test:
        print(f"Final MagNav Error: {result['final_error_km']} km")
        assert result["final_error_km"] < 2.0, "Particle filter failed to converge!"
        print("MagNav Test PASSED.")
    else:
        print(json.dumps(result))
