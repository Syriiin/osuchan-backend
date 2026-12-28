# Testing

## Philosophy

Black box testing from the outside with as little mocks as possible. To the extent that it is sensible, we aim to test the system the same way a user interacts with it.

NOTE: this philosophy is not fully implemented yet, there is much cleanup to be done.

## Stubs

As almost all state in osuchan hinges on data sourced from the osu! API, we maintain a set of stub API data as described in [stubs.md](./stubs.md). This static data should be the foundation of testing. The stubs do include a method of generating new random data, but until we have a good use case for this, I'd like to avoid using generated data for tests.

In addition to data, the stubs also replace adapters to real live services with stub implementations which are no-op or otherwise test/local-dev friendly.

## Test types

The philosophy above covers the majority of cases, but there are cases where it either doesn't work or isn't sensible.

### Developer tests

The vast majority of our tests. These tests drive the application from the entrypoints (views, tasks, commands) within the confined world of the stubs and asserts on observed behaviours; no mocks. This may involve making multiple requests/calls.

Setup for these test can be orchestrated with pytest fixtures.

Assertions should ideally only be on things a user can see, such as the response of a request, or return of a task, but inspecting enqueued tasks is necessary, as we don't want the worker running during tests.

Snapshots are acceptable for asserting on the output of views.

Eg. Testing that requesting a user's profile returns the expected results and also enqueues an async update task.

### Logic tests

Fine grained unit tests for testing many cases against small logic components.
Logic tests should only be used on modules that are self contained such that there are no calls beyond its scope to django, or other modules.
Typically these modules will be pure python with primitive data types.

Eg. Testing the many types of tasks for the lockout bingo minigame.

If there is a desire to use logic tests in other cases, it's likely a sign of an architecture issue.

### Adapter tests

To test the logic of the live adapters which are replaced by stubs in the rest of the tests.

This usually means patching with mocks and asserting on calls.

These tests are very brittle, which is why we aim to keep the live adapters very thin and rarely changing.

### Integration tests

In many ways, our developer tests are integration tests, but as we explicitly dont run the worker, that isn't 100% true.

For cases like the worker where we don't want it running in the developer tests, we create separate special integration tests to test the integration itself, such as celery priority queues, etc...
