# Saturn Simulator

[Run in your browser](https://pubino.github.io/saturn-sim/).

The browser includes the original Saturn ring and all four integrator modes.
Leapfrog applies the legacy distance floor and adds the static electricity term
between ring particles. Runge–Kutta 4 uses softened gravity. TrapNewt uses
unsoftened gravity. The browser wires Runge–Kutta 4 to its original Java branch.

The Python model runs in a Pyodide worker. The build exports initial conditions
from the Java app, and the tests compare coordinates, velocities and
accelerations with the original integrators.

### Browser development

```sh
docker-compose up --build preview
# Preview at http://localhost:8000
docker-compose run --build --rm js-check
docker-compose run --build --rm test
```

For a local build with JDK 25, uv and Node installed:

```sh
uv sync --locked --python 3.13.12
uv run python scripts/build_site.py
uv run playwright install --only-shell chromium
uv run python -m unittest discover -s tests -v
npm ci
npm run check
```

Part of [Prof. Robert Vanderbei's Java Applications](https://pubino.github.io/vanderbei-apps#saturn-sim).

A Java-based gravitational N-body simulator by Professor Robert Vanderbei, Princeton University, focused on Saturn's ring and moon dynamics. This application simulates the complex gravitational interactions between Saturn and particles in its ring system, with optional static electricity effects that can influence dust particle behavior.

## Running the Application

### Prerequisites

- Java 11 or later (tested with Java 25)

### Quick Start

From the `saturn-sim` directory:

```bash
# Build and run
make run

# Or build the macOS app and double-click it
make app
open dist/SaturnSimulator.app
```

### Usage

1. **Select "Saturn"** from the "Instance" dropdown menu
2. Click **Start** to begin the animation
3. Use **Pause/Play** to control the simulation
4. Adjust parameters:
   - **StaticElec**: Static electricity effect strength (affects particle repulsion)
   - **dt**: Time step for numerical integration
   - **warp**: Speed multiplier (frames computed per display update)
   - **n**: Number of ring particles

### Physics Features

- **Gravitational attraction** between Saturn and ring particles
- **Static electricity effects** between particles (optional)
- Multiple numerical integrators for accuracy

### Numerical Integrators

- **LeapFrog** (default): Symplectic, conserves energy well
- **RungeKutta4**: Classic 4th-order Runge-Kutta method
- **TrapNewt**: Trapezoidal with Newton correction

## Development

### Project Structure

```
saturn-sim/
├── astro/galaxy/
│   ├── Saturn.java        # Main application (JApplet-based GUI)
│   ├── SaturnCanvas.java  # Animation canvas and physics engine
│   ├── Body.java          # Celestial body class
│   └── Data.java          # Initial conditions for simulations
├── myutil/
│   ├── AppletFrame.java   # Frame wrapper for running applets standalone
│   ├── GL.java            # Graphics library for 2D drawing
│   ├── SL.java            # String/number parsing utilities
│   └── Format.java        # Number formatting utilities
├── scripts/
│   ├── build.sh           # Build JAR file
│   ├── create-app-bundle.sh   # Create macOS .app bundle
│   ├── setup-notarization.sh  # Setup Apple credentials
│   └── sign-and-notarize.sh   # Sign and notarize for distribution
├── Makefile               # Build automation
├── README.md
└── .gitignore
```

### Building with Make

```bash
# Build JAR file
make

# Build macOS app bundle (with bundled JRE)
make app

# Build and run
make run        # Run JAR
make run-app    # Run macOS app

# Clean build artifacts
make clean      # Remove build directory
make distclean  # Remove build and dist directories
```

### Make Targets

| Target | Description |
|--------|-------------|
| `make` or `make jar` | Compile and create JAR file |
| `make app` | Build macOS .app bundle (unsigned, with bundled JRE) |
| `make sign` | Sign and notarize for distribution |
| `make run` | Build and run the JAR |
| `make run-app` | Build and run the .app bundle |
| `make clean` | Remove build artifacts |
| `make distclean` | Remove all generated files including dist |
| `make help` | Show help message |

### Compiling Manually

```bash
# Compile all files (from saturn-sim directory)
javac -d build -sourcepath . astro/galaxy/Saturn.java

# Run
java -cp build astro.galaxy.Saturn
```

## Scientific Background

Saturn's ring system is one of the most spectacular features in our solar system. This simulation models:

- **Gravitational dynamics** of particles orbiting Saturn
- **Particle-particle interactions** including optional electrostatic effects
- **Ring structure formation** through N-body dynamics

The static electricity parameter allows exploration of how electrostatic repulsion between charged dust particles might affect ring structure and dynamics.

## History

This simulator was originally written as a Java Applet for web browsers. It has been updated to run as a standalone desktop application. The physics engine implements multiple numerical integration methods for solving the gravitational N-body problem.

## References

- Saturn's rings: https://en.wikipedia.org/wiki/Rings_of_Saturn
- N-body problem: https://en.wikipedia.org/wiki/N-body_problem
- Planetary rings: https://en.wikipedia.org/wiki/Planetary_ring
