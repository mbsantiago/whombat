# HTTP REST API

## Authentication

Every REST route requires an active signed-in user, except:

- the health check (`GET /api/v1/health`),
- the auth routes under `/api/v1/auth/` (login, logout, register, password reset and verification),
- first-user setup (`POST /api/v1/users/first/`),
- the interactive API docs (`/docs`, `/openapi.json`).

Clients authenticate with the session cookie set by `POST /api/v1/auth/login`.
Requests without a valid session get `401 Unauthorized`.
Scripts must log in first and send the cookie with each request.
Plugin routes under `/plugins/routes/<name>` also require a session.

### Adding routes

`get_main_router` in `whombat/routes/__init__.py` includes every router on `protected_router`, which applies the active-user dependency, so new routes are protected by default.
Routes that need more than a signed-in user, such as administrator routes, still declare that authorization explicitly (see ADR 0002).

To make a route public, include its router on `main_router` instead and add it to `PUBLIC_ROUTES` in `tests/test_routers/test_authentication_required.py`.
That test requests every route without a session and fails if one does not answer `401`.
