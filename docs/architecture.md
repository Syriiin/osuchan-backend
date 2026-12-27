# osu!chan architecture

## Code style

- There should be a clear direction of dependency in apps such that circular dependencies are impossible.
  - In cases where an app needs a service triggered by one of its dependencies, use a signal instead of direct reference.
- In general, prefer explicit to implicit
  - Rely less on magic framework features and more on concrete parameters passed to straightforward functions
  - DRY still applies, but only for basic cases (ie. extracting common function bodies), not metaprogramming, *args/**kwargs etc...
- No truthy/falsy, always unambiguous conditionals (eg. `is not None`, `== 0`, `len(x) > 0`)
  - plain `if variable:` is fine only if `variable` is a boolean
- Names should not be abbreviated (minigame_score, not ms), even in iterators except where there is a conflict
- All models, tasks, and services should have a very brief docstring, details only when there is unexpected nuance
- NamedTuple subclasses should be used for DTOs when passing data to self contained logic modules where mutability is not needed
- Explicit type hints should be used for all function parameters, return types, and class members

## App structure

3 entrypoints:
    - `views.py`
    - `tasks.py`
    - `management/commands/...`

`services.py` hold mutations
`views.py` hold views for web request entrypoints
`tasks.py` are triggered by schedule or on the back of other mutations in services, parameters should be primitives
`models.py` hold ORM models and query helpers
`management/commands/...` should call services for any mutations
`signals.py` hold signals used for emitting events for dependents
`receivers.py` hold receivers for signals emitted by dependencies

## Signals (signals.py, receivers.py)

Django signals.

- Used for cross-module communication in the reverse of the direction of dependency, such as for reacting to changes in a dependency.
- Signals represent domain events (eg. `user_updated`) and carry primitive datatypes only.
- Never use ORM signals (eg. `post_save`)

## Models (models.py)

Django ORM models.

- Avoid model default values, explicitly set at instance creation is better
- Model and QuerySet classes may include query helpers
- Mutations should not exist here

## Tasks (tasks.py)

Async celery tasks.

- Parameters should be primitives

## Views (views.py)

Django views.

- Validate all parameters
- Orchestrate ORM queries
  - TODO: consider extracting this to models or `queries.py` layer

## Services (services.py)

Mutating service functions.

- Always wrap in a transaction if non-trivial
- Assert inputs are valid instead of trusting callers
- Parameters may be model instances
