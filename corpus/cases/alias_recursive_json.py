type Json = dict[str, Json] | list[Json] | str | int | float | bool | None

ok: Json = {"a": [1, 2, {"b": None}]}
bad: Json = {"a": {1, 2}}  # E
