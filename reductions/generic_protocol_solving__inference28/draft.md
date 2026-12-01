> **DRAFT. NOT FILED.** Written by the typing-dashboard harness for human review. Do not file before completing the checklist at the end.

# Draft: generic_protocol_solving: checkers disagree (inference)

## Summary

Checkers give different results for the following minimal program. This draft reports what was observed; it does **not** claim any checker is wrong.

## Minimal reproducer

```python
from collections.abc import Iterable
from typing import reveal_type

def flat[T](xs: Iterable[Iterable[T]]) -> list[T]:
    return [y for x in xs for y in x]
reveal_type(flat([[1], ['a']]))
```

Reduced from `generic_protocol_solving` (29 lines -> 6) by an AST-aware reducer that preserves the divergence signature; the reduced program was re-run from scratch (`independently_verified: true`).

## Observed behavior

| Checker | Version | Result |
|---|---|---|
| basedpyright | `basedpyright 1.40.2` | reveals `list[int | str]` |
| Mypy | `mypy 2.4.1 (compiled: yes)` | reveals `list[Never]` |
| Pyrefly | `pyrefly 1.5.1` | reveals `list[int | str]` |
| Pyright | `pyright 1.1.414` | reveals `list[int | str]` |
| ty | `ty 0.0.115 (82a4d6828 2026-11-30)` | reveals `list[int | str]` |
| Zuban | `zuban 0.11.1` | reveals `builtins.list[builtins.int | builtins.str]` |

Target Python 3.15, target platform linux, profile `baseline`. Checkers other than those listed were also run; see `reduction.json` next to this draft.

## Expected behavior

**Not established.** No expected result has been derived from the specification for this program. Before filing, identify the relevant specification text (or state that the behavior is unspecified) and fill this section.

## Specification references

- https://typing.python.org/en/latest/spec/protocol.html#generic-protocols

## Reproduction

```sh
mkdir -p /tmp/repro && cd /tmp/repro
cat > case.py <<'PY'
from collections.abc import Iterable
from typing import reveal_type

def flat[T](xs: Iterable[Iterable[T]]) -> list[T]:
    return [y for x in xs for y in x]
reveal_type(flat([[1], ['a']]))
PY
# basedpyright: pyrightconfig.json
cat > pyrightconfig.json <<'CFG'
{"pythonVersion": "3.15", "pythonPlatform": "Linux", "typeCheckingMode": "standard", "include": ["case.py"]}
CFG
basedpyright --outputjson
# mypy: mypy.ini
cat > mypy.ini <<'CFG'
[mypy]
python_version = 3.15
ignore_missing_imports = False
CFG
mypy --config-file mypy.ini --output json --no-incremental --cache-dir /dev/null --no-site-packages --platform linux case.py
# pyrefly: pyrefly.toml
cat > pyrefly.toml <<'CFG'
python-version = "3.15"
python-platform = "linux"
project-includes = ["case.py"]
CFG
pyrefly check --output-format json --config pyrefly.toml
# pyright: pyrightconfig.json
cat > pyrightconfig.json <<'CFG'
{"pythonVersion": "3.15", "pythonPlatform": "Linux", "typeCheckingMode": "standard", "include": ["case.py"]}
CFG
pyright --outputjson
# ty: ty.toml
cat > ty.toml <<'CFG'
[environment]
python-version = "3.15"
python-platform = "linux"
CFG
ty check --config-file ty.toml --output-format gitlab --no-progress --color never case.py
# zuban: mypy.ini
cat > mypy.ini <<'CFG'
[mypy]
python_version = 3.15
ignore_missing_imports = False
CFG
zuban check --config-file mypy.ini --python-version 3.15 --show-column-numbers --show-error-codes --platform linux case.py
```

## Existing issue search (keyword search, verify manually)

- `DetachHead/basedpyright` for `Iterable`: 
  - [Allow variables in iterable-unpacking assignment to narrow together](https://github.com/DetachHead/basedpyright/issues/1850) (open)
  - [a rule to ban assigning `str` to `Iterable`](https://github.com/DetachHead/basedpyright/issues/128) (open)
  - [`reportIncompatibleMethodOverride` false positive when return type is a covariant generic and the overridden method has an inferred return type](https://github.com/DetachHead/basedpyright/issues/1471) (open)
  - [Report error if unpacking an iterable of unknown size](https://github.com/DetachHead/basedpyright/issues/821) (open)
  - [statically determine the length of certain `Iterable`s eg. `range`](https://github.com/DetachHead/basedpyright/issues/815) (open)
  - [Research if the collections should be `Protocol`s or `ABC`s](https://github.com/DetachHead/basedpyright/issues/294) (open)
- `DetachHead/basedpyright` for `Never Iterable`: no results
- `python/mypy` for `arg-type Iterable`: no results
- `python/mypy` for `Never Iterable`: no results
- `pyrefly-org/pyrefly` for `Iterable`: 
  - [`hasattr(v, "__iter__")` does not narrow `int | Iterable[int]`](https://github.com/pyrefly-org/pyrefly/issues/5582) (open)
  - [An overloaded generic function captured by a `ParamSpec` keeps its type variables unsolved, so calls fail (`map`, `curry(map)`)](https://github.com/pyrefly-org/pyrefly/issues/5814) (open)
  - [`takewhile(predicate, count(0))` is `takewhile[object]`, not `takewhile[int]`, when the predicate takes `object`](https://github.com/pyrefly-org/pyrefly/issues/5813) (open)
  - [`for` loop over a subclass ignores its overridden `__iter__` and uses the base class's type argument](https://github.com/pyrefly-org/pyrefly/issues/5570) (open)
  - [Generic inference with a starred list literal solves T as the union including None when None is present in the literal](https://github.com/pyrefly-org/pyrefly/issues/5158) (open)
  - [`issubclass` make pyrefly forget prior `isinstance` narrowing](https://github.com/pyrefly-org/pyrefly/issues/5139) (open)
- `pyrefly-org/pyrefly` for `Never Iterable`: no results
- `microsoft/pyright` for `Iterable`: 
  - [Find References misses Any inside string type expressions in another file unless that file has been opened](https://github.com/microsoft/pyright/issues/12069) (open)
  - [`yield from` combines single-type iterators](https://github.com/microsoft/pyright/issues/11123) (open)
  - [false positive on map with a conditional expression](https://github.com/microsoft/pyright/issues/10657) (open)
  - [Performance problems when using very large TypedDicts](https://github.com/microsoft/pyright/issues/11759) (open)
  - [Numpy dtype.names seen as None](https://github.com/microsoft/pyright/issues/11528) (open)
  - [Useless lines affect type checking](https://github.com/microsoft/pyright/issues/11176) (open)
- `microsoft/pyright` for `Never Iterable`: 
  - [reportPossiblyUnboundVariable inconsistency with comprehensions](https://github.com/microsoft/pyright/issues/10392) (closed)
  - [`Never` should not be allowed as a type argument for a type parameter with constraints](https://github.com/microsoft/pyright/issues/6557) (closed)
- `astral-sh/ty` for `Iterable`: 
  - [hang on nested iterable types](https://github.com/astral-sh/ty/issues/3827) (open)
  - [Panic with mutually recursive type aliases](https://github.com/astral-sh/ty/issues/5116) (open)
  - [ty fails to narrow type after unittest.TestCase.assertIsNotNone()](https://github.com/astral-sh/ty/issues/5036) (open)
  - [report an error when iterating over a generator if its second type parameter is not `None`](https://github.com/astral-sh/ty/issues/5113) (open)
  - [filter loses contextual typing for predicates returning non-bool values](https://github.com/astral-sh/ty/issues/5101) (open)
  - [calling a type with overloads on `__new__` is not handled in a consistent way](https://github.com/astral-sh/ty/issues/4580) (open)
- `astral-sh/ty` for `Never Iterable`: 
  - [Avoid literal promotion for throwaway (non-escaping) invariant containers](https://github.com/astral-sh/ty/issues/2441) (closed)
- `zubanls/zuban` for `Iterable`: 
  - [Union types not correctly expanding to match overloads](https://github.com/zubanls/zuban/issues/426) (closed)
  - [An empty tuple is erroneously deemed incompatible with other iterables](https://github.com/zubanls/zuban/issues/520) (closed)
  - [Union member order affects type-checking of list() call](https://github.com/zubanls/zuban/issues/407) (closed)
  - [False positive in Cyclopts](https://github.com/zubanls/zuban/issues/433) (closed)
  - [Structural matching fails for protocols with inherited methods](https://github.com/zubanls/zuban/issues/370) (closed)
  - [Type narrow with `match`](https://github.com/zubanls/zuban/issues/335) (closed)
- `zubanls/zuban` for `Never Iterable`: no results

## Checklist before filing

- [ ] Reproduced with the latest release (and the playground, if the tool has one).
- [ ] Relevant specification text identified, or the behavior confirmed as unspecified (then prefer a question/discussion, or a note for the typing council, over a bug report).
- [ ] Checked the issues above and the tracker's own search for duplicates.
- [ ] Read the target project's contribution guidelines; chose the right tracker (candidates: DetachHead/basedpyright, astral-sh/ty, microsoft/pyright, pyrefly-org/pyrefly, python/mypy, zubanls/zuban).
- [ ] Rewrote the title and body in the project's expected format; removed anything that is not necessary.
- [ ] A human reviewed this draft and decided to file.
