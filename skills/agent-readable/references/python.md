## Python — Inspect an API

```python
from agent_readable import agent_help

print(agent_help(SomeClass))      # class — constructor, public API, notes
print(agent_help(some_instance))  # instance — dispatches to its class
print(agent_help(some_module))    # module — docstring + public functions/classes/constants
print(agent_help(some_func))      # function or method — signature + docstring
```

From a shell — zero-install one-off (uv fetches and caches the CLI):

```bash
uvx agent-readable sqlite3:Connection
uvx agent-readable pathlib
uvx agent-readable json:dumps
uvx --with requests agent-readable requests:Session   # third-party target
```

pip-series equivalent: `pipx run --spec agent-readable agent-readable <target>`.

For project-local code and pinned dependencies, use the project interpreter with
`agent_readable` available so the results reflect the intended environment:

```bash
agent-readable my_package.temperature:CalibratedSensor
python -m agent_readable sqlite3:Connection
```

### Reading the output

| Section | Source | How to treat it |
|---|---|---|
| `## Signature` / `## Constructor` | live introspection | **Ground truth** for the current call shape |
| `## Public API` | live introspection | Authoritative for which names exist |
| `## Purpose`, per-method summaries | docstrings | As accurate as the author's docstrings |
| `## Agent usage rules` | library boilerplate | Generic guardrails; don't invent behavior |
| `## Notes from class <X>` | `__agent_notes__()` | Behavioral guidance, if supplied and maintained |

Attribute values are live too: public class attributes and module constants are
listed with their current value (safe `repr` for exact primitives — a custom
`__repr__` is never executed), enums list their members, and module docs include
C builtins — so `agent_help(math)` shows `sin` and `pi`, not just pure-Python code.

If a note contradicts a visible signature, trust the signature. Among multiple
`## Notes from class` sections, the **leaf class wins**.

***

## Python — Document an API

### Docstrings first

`agent_help()` reads docstrings directly: the class docstring becomes `## Purpose`,
each method's first paragraph its `## Public API` summary.

### `__agent_notes__()` — cross-method rules only

Add a class method for rules that span methods:

```python
class Sensor:
    """Reads a value from a hardware sensor."""

    def __init__(self, pin: int, *, unit: str = "C"): ...
    def calibrate(self, offset: float): ...
    def read(self) -> float: ...

    @classmethod
    def __agent_notes__(cls) -> str:
        return """
Call `calibrate()` once during setup, before the first `read()`.
"""
```

**Belongs here:** lifecycle/ordering, preconditions, cleanup, sync vs async,
streaming vs non-streaming, do/don't lists.

**Doesn't belong here:** per-method behavior (→ that method's docstring),
duplicated docstring content.

Only add `__agent_notes__` when signatures + docstrings leave room for misuse.
If the API is straightforward, skip them — they add maintenance burden.

Notes accumulate across the MRO (leaf wins on conflict). Don't call `super()` —
collection is automatic. `AgentReadableMixin` only adds IDE hints; it's not required.
A `__agent_notes__()` that raises is silently skipped — it won't break the
document, but its rules won't be seen either; call the method directly when diagnosing missing notes.

### Verify the contract

Check that the hook's rules appear in generated help. When a rule depends on
enforced behavior, test that behavior, such as whether calling `read()`
before calibration raises the expected error.

### Custom `__agent_help__()` — rarely

Define `__agent_help__(cls)` with `@classmethod` so inspection of the class
can call it without constructing an instance. It replaces the generated
base document. Notes from the MRO are still appended after it. Use it for a curated base document
while inherited notes keep flowing through; defining both is a supported
combination. For full verbatim control of the *entire* output, don't define
`__agent_notes__()` anywhere in the MRO — there is no other way to suppress
notes. (On 0.2.x the notes were dropped with a warning when both were defined —
mind the installed version when authoring shared code.)
