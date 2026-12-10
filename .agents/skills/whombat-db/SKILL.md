---
name: whombat-db
description: Use when writing or changing database queries in the Whombat Python API with SQLAlchemy, including method names, session handling, and which exceptions each operation raises.
---

# Whombat database queries

The Python API talks to the database through async SQLAlchemy.
Following one set of conventions lets callers, routes, and tests predict how an operation behaves, especially when something is missing or duplicated.

## Sessions

- Every operation takes the `AsyncSession` as its first argument after `self`.
  Never open a session inside an API method.
- API methods flush so results and constraint errors surface immediately, and leave committing to the caller.
  Routes commit after a successful write.
- `create_object` and `update_object` in `whombat.core.db` flush inside a savepoint.
  A constraint violation rolls back only that write, so earlier uncommitted work in the session survives and the session stays usable.
  Nothing in `whombat.core.db` commits or rolls back the caller's transaction.

## Shared database code

`whombat.core.db` centralizes the behavior common to all database access: getters, create and delete helpers, sorting and value utilities, types, and the database exceptions.

- Write new shared database functions in `whombat.core.db`, never in the API layer.
  The modules are `getters`, `create`, `update`, `delete`, `utils`, `types`, and `exceptions`.
- Helpers tied to specific models, such as `add_tag_to_object` in `api/common/associations.py`, stay in the API layer.
- `delete_object` removes rows with one statement and returns whether any matched.
  `delete_existing_object` loads the object, deletes it through the ORM so cascades run, and raises `NotFoundError` when it is missing.
- `create_missing_objects` inserts rows whose key is not present yet, using a select first, so it works without a unique constraint on the key.
  Prefer `create_objects_without_duplicates` when the key is backed by a unique constraint and concurrent writers matter.
- Subclass `api.common.BaseAPI` for an object type.
  It provides `get`, `find`, `get_many`, `create_from_data`, `create_many`, `update`, and `delete`.
- Build queries with the existing helpers (`get_object`, `get_objects`, `get_or_create_object`, and the like) before writing raw `select` statements.
- Express list filters as `filters.base.Filter` subclasses so routes and scripts can share them.

## Method names

| Name | Meaning |
| --- | --- |
| `get` | Fetch one object by primary key |
| `find` | Fetch one object by filters |
| `get_many` | List objects with keyword-only `limit`, `offset`, `filters`, and `sort_by`; returns the items and the total count |
| `get_<thing>` | Fetch related objects, such as `get_clip_annotation` |
| `create` | Create one object; raises on duplicates |
| `create_many` | Create several objects in one call |
| `get_or_create` | Return the existing object, or create it |
| `update` | Change an existing object |
| `delete` | Remove an object |
| `add_<x>`, `update_<x>`, `remove_<x>` | Change an association, such as `add_tag` or `remove_note` |
| `from_soundevent`, `to_soundevent` | Convert to and from `soundevent` objects |

## Exceptions

| Situation | Exception |
| --- | --- |
| `get`, `find`, `update`, or `delete` matches nothing | `whombat.exceptions.NotFoundError` |
| `create` or `update` collides with a unique constraint | `whombat.core.db.exceptions.DuplicateObjectError` (`UserAlreadyExists` for users) |
| An operation checks a constraint itself and finds it violated, as in `api/recordings.py` | `whombat.core.db.exceptions.DataIntegrityError` |

`create_object` and `update_object` map every `IntegrityError` to `DuplicateObjectError`, including non-unique constraint failures, so treat `DuplicateObjectError` from them as "likely a duplicate".

- `create` raises for duplicate identities.
  `get_or_create` returns the existing object or creates one.
  The `get_or_create_object` helper also covers the race where another writer creates the object first: it creates inside a savepoint and re-reads after an integrity error.
  Not every API method uses it; `TagAPI.get_or_create` looks the tag up and then creates it, so a lost race raises `DuplicateObjectError`.
  Build new `get_or_create` methods on the helper.
- Define database exceptions in `whombat.core.db.exceptions`.
  Translate SQLAlchemy's `IntegrityError` into the Whombat exceptions above, so callers never need to import SQLAlchemy errors.
- Routes map these exceptions to HTTP; see `whombat-rest-api`.

## Tests

Test missing objects and duplicates through the Python API with the `whombat-testing` skill.
