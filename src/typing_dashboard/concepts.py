"""Glossary of typing concepts shown in help dialogs and on the Concepts page.

Short, deliberately conservative explanations, each linking to the specification (or, where
the spec says nothing, to the page that does). ``tests/test_concepts.py`` checks structure;
``typing-dashboard check-links`` checks that every URL and anchor still resolves.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

SPEC = "https://typing.python.org/en/latest/spec"


@dataclass(frozen=True)
class Concept:
    title: str
    summary: str
    url: str | None = None
    link_label: str = "Typing specification"
    group: str = "Typing concepts"
    #: Short illustrative snippet shown in the help dialog.
    example: str | None = None
    #: (label, url) of a beginner-friendly guide, usually mypy's documentation.
    guide: tuple[str, str] | None = None


def _c(title: str, summary: str, url: str | None = None, label: str = "Typing specification", group: str = "Typing concepts") -> Concept:
    return Concept(title, summary, url, label, group)


GLOSSARY: dict[str, Concept] = {
    # --- generics ------------------------------------------------------------------
    "generics": _c("Generics", "Classes and functions parameterized by type variables, so one definition can relate its input and output types, e.g. def first[T](xs: list[T]) -> T.", f"{SPEC}/generics.html"),
    "bound": _c("TypeVar upper bound", "A bound restricts what a type variable may be solved to. With T bounded by int, int and its subtypes are accepted and str is rejected.", f"{SPEC}/generics.html#type-variables-with-an-upper-bound"),
    "constraints": _c("Constrained TypeVar", "A type variable limited to an explicit list of types, e.g. T: (int, str). Unlike a bound, the solution is exactly one of the listed types, never a subtype of one.", f"{SPEC}/generics.html"),
    "variance": _c("Variance", "How subtyping of a generic type follows subtyping of its argument. Covariant: read-only containers. Contravariant: write-only consumers. Invariant: both, which is why list[int] is not a list[float].", f"{SPEC}/generics.html#variance"),
    "pep695": _c("PEP 695 syntax", "Python 3.12 syntax for generics and aliases: def f[T](x: T), class C[T], type X = .... Type parameters are scoped to the definition and variance is inferred automatically.", f"{SPEC}/generics.html#variance-inference", "Variance inference in the spec"),
    "defaults": _c("Type parameter defaults (PEP 696)", "A type parameter can declare a default, used when the argument is omitted: class Pair[A, B = int] means Pair[str] is Pair[str, int].", f"{SPEC}/generics.html#type-parameter-defaults"),
    "paramspec": _c("ParamSpec", "A variable that captures a whole parameter list, so a decorator can return a callable with exactly the same parameters as the function it wraps.", f"{SPEC}/generics.html#paramspec"),
    "concatenate": _c("Concatenate", "Adds or removes leading parameters of a ParamSpec-based callable, e.g. a decorator that injects the first argument and hides it from callers.", f"{SPEC}/generics.html#paramspec"),
    "typevartuple": _c("TypeVarTuple", "A variadic type variable standing for any number of types, e.g. the element types of a tuple or the types of *args.", f"{SPEC}/generics.html#typevartuple"),
    "self": _c("Self", "In a method, Self means the type of the receiver, so a method returning Self on a base class returns the subclass when called on a subclass.", f"{SPEC}/generics.html#self"),
    # --- overloads -----------------------------------------------------------------
    "overload": _c("Overloads", "Several signatures declared for one function. A call is matched against them in order; if an argument is a union, the checker may expand it and combine the results.", f"{SPEC}/overload.html"),
    "consistency": _c("Overload consistency", "Overloads should not overlap unsafely (a broader earlier overload hiding a later one, or overlapping parameters with incompatible returns). Which of these is reported as an error is partly checker policy.", f"{SPEC}/overload.html#invalid-overload-definitions"),
    # --- narrowing -----------------------------------------------------------------
    "narrowing": _c("Type narrowing", "Refining a variable's type inside a branch, from checks such as isinstance, is None, in, len or a user-defined guard. The spec only standardizes TypeGuard and TypeIs: other forms are left to each checker.", f"{SPEC}/narrowing.html"),
    "typeguard": _c("TypeGuard", "A user-defined check whose True result narrows the argument to the declared type. Nothing is learned from a False result.", f"{SPEC}/narrowing.html#typeguard"),
    "typeis": _c("TypeIs", "Like TypeGuard but stricter: the narrowed type must be consistent with the input, and both branches narrow (the False branch excludes the type).", f"{SPEC}/narrowing.html#typeis"),
    "isinstance": _c("isinstance narrowing", "Inside if isinstance(x, C), x is narrowed to C; in the else branch, C is removed from the possibilities. Details with bool/int, protocols or Any vary between checkers.", f"{SPEC}/narrowing.html"),
    "truthiness": _c("Truthiness narrowing", "if x: removes None (and values that are always falsy); if not x: keeps what may be falsy, such as 0, '' or None. Not standardized by the spec.", f"{SPEC}/narrowing.html"),
    "equality": _c("Equality narrowing", "Narrowing by == or != against a literal, e.g. a Literal union. Not standardized by the spec; checkers differ in when they narrow.", f"{SPEC}/narrowing.html"),
    "in": _c("Containment narrowing", "Narrowing by x in (a, b) or x in items. Not standardized by the spec; checkers differ on what they conclude.", f"{SPEC}/narrowing.html"),
    "len": _c("len() narrowing", "Distinguishing tuples of different fixed lengths in a union with len(t) == n. Not standardized by the spec.", f"{SPEC}/narrowing.html"),
    "walrus": _c("Assignment expressions", "Narrowing through (v := f()) is not None: the checker must apply the narrowing to the variable bound by :=.", f"{SPEC}/narrowing.html"),
    "match": _c("match statements", "Structural pattern matching narrows the subject in each case; exhaustiveness is usually checked with assert_never in a final case.", "https://docs.python.org/3/reference/compound_stmts.html#the-match-statement", "Python reference"),
    "assert_never": _c("assert_never", "assert_never(x) asks the checker to prove that x has type Never, i.e. every possibility has been handled. If a case is missing, the call is reported.", "https://docs.python.org/3/library/typing.html#typing.assert_never", "Python documentation"),
    "optional": _c("Optional / None", "Optional[X] is X | None. Using the value without checking for None (attribute access, calls) is the classic error.", f"{SPEC}/concepts.html#union-with-none"),
    "union": _c("Union types", "int | str accepts either. Operations must be valid for every member, which is why narrowing matters.", f"{SPEC}/concepts.html#union-types"),
    # --- literals / inference ------------------------------------------------------
    "literal": _c("Literal types", "Literal[3] is the type of exactly the value 3. Whether an expression keeps its literal type (Literal[3]) or is widened (int) is mostly implementation-defined.", f"{SPEC}/literal.html"),
    "operators": _c("Operations on literals", "Whether Literal[1] + Literal[2] gives Literal[3] or int (and similar for strings, comparisons) is not specified and differs between checkers.", f"{SPEC}/literal.html"),
    "inference": _c("Type inference", "Deciding the type of an unannotated expression. The spec standardizes annotated behavior far more than inference, so many differences here are legitimate design choices, not bugs.", "https://microsoft.github.io/pyright/#/type-inference", "Pyright's description of its inference"),
    "partial-types": _c("Empty collections", "For x = [] the element type is unknown at that point. mypy waits for a later append and otherwise asks for an annotation; other checkers infer list[Unknown] or similar.", "https://mypy.readthedocs.io/en/stable/common_issues.html#types-of-empty-collections", "mypy documentation"),
    "untyped-defs": _c("Unannotated functions", "By default mypy (and Zuban) do not check the body of a function without annotations; pyright, pyrefly and ty do. mypy's check_untyped_defs turns it on.", "https://mypy.readthedocs.io/en/stable/config_file.html#confval-check_untyped_defs", "mypy documentation"),
    "final": _c("Final", "Final marks a name that must not be reassigned (or a class/method that must not be subclassed/overridden). Reassignment or override is an error.", f"{SPEC}/qualifiers.html#final"),
    "tuple": _c("Tuples", "tuple[int, str] has a fixed length and per-position types; tuple[int, ...] is homogeneous of any length.", f"{SPEC}/tuples.html"),
    "namedtuple": _c("Named tuples", "A tuple whose positions also have names (class P(NamedTuple): x: int). It is a tuple subtype: indexing, unpacking and attribute access should agree.", f"{SPEC}/namedtuples.html"),
    "never": _c("Never", "The type with no values: what a branch has when every possibility was already handled. Code there is unreachable, and assert_never(x) there checks exhaustiveness.", f"{SPEC}/special-types.html#never"),
    "type": _c("type[...]", "type[C] is the class C itself (or a subclass), not an instance. Calling it builds an instance, so type[int | str] is a value you can call to get an int or a str.", f"{SPEC}/special-types.html#type"),
    "promotion": _c("float and complex promotion", "An annotation float also accepts int, and complex accepts float and int, without being a subclass relation. What isinstance(x, int) leaves for a float parameter is a corner the checkers treat differently.", f"{SPEC}/special-types.html#special-cases-for-float-and-complex"),
    "exceptions": _c("Exception groups (except*)", "except* handles part of an ExceptionGroup and binds the matching sub-group, so the bound name is an ExceptionGroup of the listed types, not a single exception.", f"{SPEC}/exceptions.html"),
    "lambda": _c("Lambdas", "A lambda has no annotations: its parameter types come from the expected type where it is used (for example a Callable[[int], int] declaration), otherwise they are unknown.", f"{SPEC}/callables.html"),
    "async": _c("Coroutines and await", "Calling an async def gives a coroutine object (not its result); await produces the result. Which class a checker names for that object (Coroutine or CoroutineType) is an implementation detail.", "https://docs.python.org/3/library/asyncio-task.html#coroutines", "Python documentation"),
    "contextmanager": _c("Context managers", "The target of with ... as v is whatever the manager's __enter__ returns; for a @contextmanager generator it comes from its Iterator[...] annotation.", "https://docs.python.org/3/library/contextlib.html#contextlib.contextmanager", "Python documentation"),
    "stdlib": _c("Standard-library stubs", "Types of standard-library calls come from typeshed stubs bundled with each checker, so two checkers can differ because their stub versions differ, not their logic.", "https://github.com/python/typeshed", "typeshed"),
    # --- protocols / classes -------------------------------------------------------
    "protocol": _c("Protocols", "Structural subtyping: a class is compatible if it has the required members, without inheriting from the protocol.", f"{SPEC}/protocol.html"),
    "subtyping": _c("Subtyping and assignability", "The relation deciding whether a value of one type may be used where another is expected; for gradual types (Any) the spec calls it assignability.", f"{SPEC}/concepts.html#subtype-supertype-and-type-equivalence"),
    "property": _c("Properties vs attributes", "A protocol attribute x: int is mutable, so a read-only property does not satisfy it; a read-only protocol property is satisfied by either.", f"{SPEC}/protocol.html#protocol-members"),
    "callable": _c("Callables", "Callable[[int], int] and callback protocols describe functions by signature. Also: callable(x) is a runtime check that checkers may use for narrowing.", f"{SPEC}/callables.html"),
    "abc": _c("Abstract classes", "A class with unimplemented abstract methods cannot be instantiated; protocols can't be instantiated directly either. Reporting this is common but is not strictly specified.", "https://docs.python.org/3/library/abc.html", "Python documentation"),
    "override": _c("Method overrides", "A subclass method replaces the base's. It should accept at least what the base accepts and return no more than it returns, but how strictly this is enforced is checker policy.", f"{SPEC}/class-compat.html#override"),
    "lsp": _c("Liskov substitution", "A subclass instance must be usable wherever the base is expected, which constrains overriding method signatures.", "https://en.wikipedia.org/wiki/Liskov_substitution_principle", "Background", ),
    "dataclass": _c("Dataclasses", "@dataclass generates __init__ and more from annotated fields; non-default fields cannot follow default ones, and frozen instances are read-only.", f"{SPEC}/dataclasses.html"),
    "enum": _c("Enumerations", "Enum members are singletons, so a checker can narrow with is/== and verify exhaustiveness.", f"{SPEC}/enums.html"),
    # --- typed dicts / kwargs ------------------------------------------------------
    "typeddict": _c("TypedDict", "A dict with a fixed set of string keys and per-key value types. Keys can be required or NotRequired.", f"{SPEC}/typeddict.html"),
    "readonly": _c("ReadOnly items", "A TypedDict item marked ReadOnly cannot be assigned to.", f"{SPEC}/typeddict.html#readonly"),
    "kwargs": _c("Unpack for **kwargs", "**kwargs: Unpack[TD] types keyword arguments from a TypedDict. Since TypedDicts are not closed, whether unknown keywords are an error is optional in the conformance suite.", f"{SPEC}/callables.html#unpack-for-keyword-arguments"),
    # --- aliases / decorators ------------------------------------------------------
    "alias": _c("Type aliases", "A name for a type: implicit (X = int | str), explicit (X: TypeAlias = ...) or the type statement (type X = ...).", f"{SPEC}/aliases.html"),
    "recursive": _c("Recursive aliases", "An alias that refers to itself, e.g. a JSON type. Needs the type statement or a forward reference.", f"{SPEC}/aliases.html#type-statement"),
    "newtype": _c("NewType", "A distinct type derived from another at type-check time with no runtime cost: UserId = NewType('UserId', int).", f"{SPEC}/aliases.html#newtype"),
    "decorator": _c("Decorators", "There is no dedicated spec section: a decorator's effect on types follows from its own signature. Unannotated decorators are where checkers differ most (treat as Any, or keep the original function).", None),
    # --- dashboard concepts ---------------------------------------------------------
    "reveal_type": _c("reveal_type", "A debugging call every checker understands: it reports the type the checker inferred for an expression. It is how this dashboard observes inference. The text format differs per checker.", "https://docs.python.org/3/library/typing.html#typing.reveal_type", "Python documentation", "This dashboard"),
    "any-unknown": _c("Any versus Unknown", "Any is the explicit gradual type. Pyright, pyrefly and ty also print Unknown for an inferred-but-unknowable type; mypy prints Any. They are not merged by this dashboard.", f"{SPEC}/special-types.html#any", "Typing specification", "This dashboard"),
    "accepted-rejected": _c("Accepted / rejected", "Accepted: no error-severity diagnostic on the program. Rejected: at least one. Whether a rejection is correct is a separate question: a checker may soundly reject a program that runs fine.", None, group="This dashboard"),
    "divergence": _c("Divergence", "An observation where checkers differ: an error on a line that another checker accepts, or a different revealed type. It is not a verdict: the specification may leave the behavior open, and no checker (nor the majority) is treated as the reference.", None, group="This dashboard"),
    "expectation": _c("Expectation markers (# E)", "Official suite notation. # E: an error is required on this line; # E?: permitted; # E[tag]: lines sharing a tag form a group where exactly one (tag+: at least one) must have an error. Any other error is unexpected.", "https://github.com/python/typing/tree/main/conformance#readme", "Conformance suite README", "This dashboard"),
    "experimental": _c("Experimental case", "Cases written by this project are experimental until validated against the typing specification or accepted into python/typing. Their expectation markers are this project's reading of the spec, not normative. Only imported official tests are normative.", "https://github.com/python/typing/tree/main/conformance", "Official conformance suite", "This dashboard"),
    "profile": _c("Baseline and conformance profiles", "Baseline: each checker's default mode, explicit minimal config. Conformance: the options the official suite's runner uses, so imported tests keep their original meaning.", None, group="This dashboard"),
    "normalization": _c("Normalization", "Only cosmetic differences between revealed types are removed: module prefixes, quote style, order of union and Literal members. Anything else (Any vs Unknown, literal vs int, callable rendering) is shown as a difference.", None, group="This dashboard"),
}

_MYPY = "https://mypy.readthedocs.io/en/stable"

_EXTRAS: dict[str, dict[str, object]] = {
    "generics": {"example": "def first[T](items: list[T]) -> T:\n    return items[0]\n\nreveal_type(first([1, 2]))  # int", "guide": ("mypy: generics", f"{_MYPY}/generics.html")},
    "bound": {"example": "def biggest[T: int](a: T, b: T) -> T: ...\n\nbiggest(1, 2)      # OK\nbiggest('a', 'b')  # error: str is not an int"},
    "constraints": {"example": "def add[T: (int, str)](a: T, b: T) -> T: ...\n\nadd(1, 2)      # OK, T is int\nadd(1, 'a')    # error: mixes both"},
    "variance": {"example": "ints: list[int] = [1]\nnums: list[float] = ints  # error: list is invariant\n\nfrom collections.abc import Sequence\nok: Sequence[float] = ints  # OK: Sequence is read-only (covariant)"},
    "defaults": {"example": "class Pair[A, B = int]: ...\n\nx: Pair[str]  # same as Pair[str, int]"},
    "paramspec": {"example": "def logged[**P, R](f: Callable[P, R]) -> Callable[P, R]:\n    def inner(*a: P.args, **k: P.kwargs) -> R:\n        return f(*a, **k)\n    return inner"},
    "typevartuple": {"example": "def pack[*Ts](*args: *Ts) -> tuple[*Ts]:\n    return args\n\nreveal_type(pack(1, 'a'))  # tuple[int, str]"},
    "self": {"example": "class Base:\n    def clone(self) -> Self: ...\nclass Child(Base): ...\n\nreveal_type(Child().clone())  # Child, not Base"},
    "overload": {"example": "@overload\ndef parse(x: int) -> str: ...\n@overload\ndef parse(x: str) -> int: ...\ndef parse(x): ...  # the real implementation", "guide": ("mypy: function overloading", f"{_MYPY}/more_types.html#function-overloading")},
    "narrowing": {"example": "def f(x: int | None) -> int:\n    if x is None:\n        return 0\n    return x + 1  # x is int here", "guide": ("mypy: type narrowing", f"{_MYPY}/type_narrowing.html")},
    "typeguard": {"example": "def all_str(v: list[object]) -> TypeGuard[list[str]]: ...\n\nif all_str(items):\n    ...  # items is list[str] here"},
    "typeis": {"example": "def is_int(v: int | str) -> TypeIs[int]: ...\n\nif is_int(x): ...   # int\nelse: ...          # str (negative case narrows too)"},
    "assert_never": {"example": "def f(x: int | str) -> None:\n    if isinstance(x, int): ...\n    elif isinstance(x, str): ...\n    else:\n        assert_never(x)  # OK: nothing left"},
    "optional": {"example": "def f(s: str | None) -> int:\n    return s.count('a')  # error: s may be None", "guide": ("mypy: optional types", f"{_MYPY}/kinds_of_types.html#optional-types-and-the-none-type")},
    "union": {"example": "def f(x: int | str) -> None:\n    x.upper()  # error: int has no upper()"},
    "literal": {"example": "mode: Literal['r', 'w'] = 'r'\nmode = 'x'  # error", "guide": ("mypy: literal types", f"{_MYPY}/literal_types.html")},
    "final": {"example": "LIMIT: Final = 10\nLIMIT = 11  # error: cannot reassign"},
    "protocol": {"example": "class Closeable(Protocol):\n    def close(self) -> None: ...\n\nclass File:  # no inheritance needed\n    def close(self) -> None: ...\n\nc: Closeable = File()  # OK", "guide": ("mypy: protocols", f"{_MYPY}/protocols.html")},
    "typeddict": {"example": "class Movie(TypedDict):\n    name: str\n    year: NotRequired[int]\n\nm: Movie = {'name': 'Brazil'}  # OK", "guide": ("mypy: TypedDict", f"{_MYPY}/typed_dict.html")},
    "kwargs": {"example": "class Opts(TypedDict):\n    verbose: bool\n\ndef run(**kwargs: Unpack[Opts]) -> None: ...\n\nrun(verbose=True)"},
    "alias": {"example": "type Json = dict[str, Json] | list[Json] | str | int | None"},
    "newtype": {"example": "UserId = NewType('UserId', int)\n\nuid: UserId = UserId(1)\nuid2: UserId = 1  # error: a plain int is not a UserId"},
    "dataclass": {"example": "@dataclass\nclass A:\n    x: int = 0\n    y: str  # error: non-default after default"},
    "reveal_type": {"example": "x = [1, 2]\nreveal_type(x)  # mypy: list[int]\n                 # pyright: list[int]\n                 # (message wording differs per checker)"},
    "any-unknown": {"example": "x = []\nreveal_type(x)  # mypy: list[Any]\n                 # pyright/ty: list[Unknown]"},
}

GLOSSARY = {k: replace(v, **_EXTRAS[k]) if k in _EXTRAS else v for k, v in GLOSSARY.items()}  # type: ignore[arg-type]

#: Exploratory tags and area names -> glossary key (case-insensitive lookup on tags).
TAG_ALIASES = {"generic": "generics", "pep696": "defaults", "dataclass": "dataclass", "subtyping": "subtyping"}

AREA_TERMS = {
    "Generics": "generics",
    "Overloads": "overload",
    "Narrowing": "narrowing",
    "Protocols": "protocol",
    "TypedDict": "typeddict",
    "Decorators and ParamSpec": "paramspec",
    "Aliases and newer syntax": "alias",
    "Literals and unions": "literal",
    "Special forms": "typeguard",
    "Callables": "callable",
    "Dataclasses": "dataclass",
    "Enumerations": "enum",
    "Literals": "literal",
    "Named tuples": "tuple",
    "Tuples": "tuple",
    "Type aliases": "alias",
    "Type narrowing": "narrowing",
    "Type qualifiers": "final",
    "Typed dictionaries": "typeddict",
    "Class type compatibility": "override",
}


def key_for_tag(tag: str) -> str | None:
    key = TAG_ALIASES.get(tag, tag)
    return key if key in GLOSSARY else None
