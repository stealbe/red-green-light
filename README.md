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
