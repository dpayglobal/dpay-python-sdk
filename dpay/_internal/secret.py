from __future__ import annotations

from typing import Any, NoReturn


class SecretStr(str):
    """A string that shows itself only when it is used as a string (concatenated, encoded, sent).

    ``repr()`` - also of a dict, a dataclass or a frame that holds it, which is what error trackers record -
    gives a mask, and it cannot be pickled. Slices and concatenations are plain strings.
    """

    __slots__ = ()

    def __repr__(self) -> str:
        return "'***'"

    def __copy__(self) -> SecretStr:
        return self

    def __deepcopy__(self, memo: dict[int, Any]) -> SecretStr:
        return self

    def __reduce_ex__(self, protocol: Any) -> NoReturn:
        raise TypeError("A dpay API key cannot be pickled")
