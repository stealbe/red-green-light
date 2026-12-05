# RED LIGHT / GREEN LIGHT

![CI](https://github.com/stealbe/red-green-light/actions/workflows/ci.yml/badge.svg?branch=dev)

A CSI-based motion detection system featuring an interactive
game simulation, real-time monitoring, RF research,
and optional physical hardware integration.

## Project Overview

The project focuses on detecting human movement using
Channel State Information (CSI) and integrating detection
results into an interactive RED LIGHT / GREEN LIGHT game.

The primary deliverable is an online simulation.
Physical hardware implementation is optional.

## Technology Stack

### Frontend

- React
- TypeScript
- Vite
- Tailwind CSS
- shadcn/ui

### Backend

- Python 3.12
- FastAPI
- Uvicorn
- Pydantic
- uv

### Development Tools

- Git
- GitHub Actions
- ESLint
- Prettier
- Ruff
- Pytest
- Visual Studio Code

## Project Structure

| Directory      | Description                 |
| -------------- | --------------------------- |
| apps/web       | Web application             |
| apps/backend   | Backend and integration API |
| core/game      | Game engine                 |
| core/csi       | CSI data processing         |
| core/detection | Motion detection            |
| core/tracking  | Participant tracking        |
| simulation     | RF and game simulations     |
| firmware       | Embedded software           |
| validation     | Testing and validation      |
| engineering    | Engineering and CAD files   |
| assets         | Shared models and resources |
| docs           | Project documentation       |
| scripts        | Development automation      |

## Requirements

- Git
- Node.js 24
- npm
- uv
- Python 3.12
- Windows PowerShell for development scripts

## Installation

```powershell
git clone https://github.com/stealbe/red-green-light.git
cd red-green-light
git switch dev
.\scripts\setup.ps1
```

## Development

Start both applications:

```powershell
.\scripts\dev.ps1
```

### Services

| Service    | URL                              |
| ---------- | -------------------------------- |
| Frontend   | http://localhost:5173            |
| Backend    | http://localhost:8000            |
| API Status | http://localhost:8000/api/status |
| Swagger    | http://localhost:8000/docs       |
| ReDoc      | http://localhost:8000/redoc      |

### Manual Frontend Start

```powershell
cd apps/web
npm ci
npm run dev
```

### Manual Backend Start

```powershell
cd apps/backend
uv sync --locked
uv run main.py
```

## Environment Configuration

Copy the `.env.example` files to `.env`
inside each application directory.

Local environment files must not be committed.

## Landing Page

The project landing page (`apps/web/landing`, sources in `apps/web/src/landing`) is the only part
meant to be hosted. It is fully static and embeds an interactive demo that runs entirely in the
visitor's browser on simulated data (no backend, no WebSocket, no real Wi-Fi measurement). The
interface is Ukrainian by default with an English switch. The demo includes a synthetic radio
channel (CSI) with live views and a detector, so visitors can see how Wi-Fi sensing works in
principle; see [docs/landing-demo.md](docs/landing-demo.md) for the model and its limits.

```powershell
cd apps/web
# first time on a clean machine only (do NOT run `npm ci` while a dev server is running: it
# deletes node_modules and Windows will refuse to remove files that are in use)
npm ci
npm run dev:landing      # http://localhost:5174/red-green-light/  (hot reload)
npm run build:landing    # output in apps/web/dist-landing
npm run preview:landing  # http://localhost:4173/red-green-light/  (the production build)
npm run e2e:landing      # builds, serves under /red-green-light/ and tests it in Chromium
```

Publishing: `.github/workflows/pages.yml` deploys it to GitHub Pages on pushes to `main`. One-time
setup: repository Settings → Pages → Source: **GitHub Actions**. The demo uses a TypeScript port of
the game engine (`apps/web/src/engine`) that is verified against recorded traces of the Python
reference engine (`simulation/golden`, regenerate with `core/tools/export_golden.py`).

## End-to-end tests

`npm run e2e` (in `apps/web`) starts its own backend and dev server and never reuses running ones,
because the suite changes configuration and rounds. To run it next to `dev.ps1`, give it other ports:

```powershell
$env:E2E_WEB_PORT = "5183"; $env:E2E_BACKEND_PORT = "8100"; npm run e2e
```

## Code Quality

Format the project:

```powershell
.\scripts\format.ps1
```

Run all local checks:

```powershell
.\scripts\check.ps1
```

## Continuous Integration

GitHub Actions validates changes pushed to main and dev
and pull requests targeting these branches.

### Frontend Checks

- ESLint
- Prettier
- TypeScript
- Production build

### Backend Checks

- Ruff linting
- Ruff formatting
- Pytest

All checks must pass before merging changes into main.

## Git Workflow

- `main` - stable project version
- `dev` - active development and integration

Development takes place in the dev branch.

Stable versions are merged from dev into main
through pull requests.

## Project Status

Game engine (modes A/B), coordinator, mock and replay sources, REST API, WebSocket stream, hardware
controller (virtual, JSON-lines transport, host-tested firmware core), web dashboard (controls,
virtual device, timing editor, motion timeline, provisional 3D field view) and Playwright e2e are
implemented and tested. RF integration, the agreed scene manifest and physical hardware are pending
other owners. See `docs/implementation.md` for the roadmap.
