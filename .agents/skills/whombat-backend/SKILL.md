---
name: whombat-backend
description: Use when adding or changing a Whombat backend feature end to end, from model and schema through the Python API method, filters, and REST route to tests.
---

# Backend workflow

Whombat exposes each data operation twice: as a Python API method for scripts and as a REST route for the web app.
This skill is the order of work; the linked skills hold the rules for each step.

1. **Find the nearest example.**
   Open the module for a similar object (for example `api/tags.py`, `routes/tags.py`, `schemas/tags.py`, `filters/tags.py`) and mirror its structure and naming.
2. **Model.**
   If storage changes, edit `models/` and follow `whombat-migration`.
3. **Schemas.**
   Add or update Pydantic schemas in `schemas/` and export them from `schemas/__init__.py`.
4. **Python API.**
   Add the method in `api/` and export it from `api/__init__.py`.
   Follow `whombat-db` for queries, names, and exceptions.
5. **Filters.**
   Add list filters in `filters/` and export them.
6. **Route.**
   Add the handler and register the router in `routes/__init__.py`.
   Follow `whombat-rest-api`, and `whombat-logging` for reporting results.
7. **Frontend contract.**
   If the browser uses the change, follow `whombat-frontend-architecture`.
8. **Tests.**
   Follow `whombat-testing`: Python API tests in `back/tests/test_api/`, REST tests in `back/tests/test_routers/`, including the meaningful failures (duplicate identity, missing object, unauthorized access).
9. **Docs.**
   If the Python API surface changed, check the Reference pages and use `whombat-docs`.

Where each layer's responsibilities end is in `whombat-backend-architecture`.
