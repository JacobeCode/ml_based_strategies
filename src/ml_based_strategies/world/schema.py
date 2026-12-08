"""
World schema (pydantic edge): the shape and cross-references of world data. No file I/O here.
"""

from typing import Annotated, Literal, Self

from pydantic import Field, StrictInt, model_validator

from ml_based_strategies.domain.spec_model import SpecModel


class Location(SpecModel):
    id: str
    name: str
    kind: str
    x: float
    y: float
    owner: str | None = None
    protected: bool = False


class Faction(SpecModel):
    id: str
    name: str
    color: str
    allowed_kinds: frozenset[str] = frozenset()  # location kinds this faction may enter
    allowed_ids: frozenset[str] = frozenset()  # single locations it may enter regardless of kind


class Edge(SpecModel):
    a: str
    b: str
    cost: Annotated[StrictInt, Field(gt=0)]  # travel cost in time points

    @model_validator(mode="after")
    def _no_self_loop(self) -> Self:
        if self.a == self.b:
            # !r - repr quoting
            raise ValueError(f"path {self.a!r}-{self.b!r} is a self-loop")
        return self


class Threat(SpecModel):
    """
    Something dangerous at a location, independent of who owns it. Kinds are fixed: sim logic branches on them.
    """

    id: str
    location: str
    kind: Literal["anomaly", "monsters", "trap"]
    level: Annotated[StrictInt, Field(ge=1, le=5)]


def build_adjacency(loc_ids_lst: list[str], paths_lst: list[Edge]) -> dict[str, dict[str, int]]:
    """
    Recreate adjacency from configured paths.
    """
    adjacency_dict: dict[str, dict[str, int]] = {loc_id: {} for loc_id in loc_ids_lst}
    for edge in paths_lst:
        # TODO: a duplicate pair (A-B twice, or A-B + B-A) silently keeps the last cost; reject it in a WorldSpec check.
        adjacency_dict[edge.a][edge.b] = adjacency_dict[edge.b][edge.a] = edge.cost
    return adjacency_dict


class WorldSpec(SpecModel):
    """
    Schema of a whole world (its files merged); cross-file references and connectivity are checked here.
    Each field is loaded from its own `<field>.toml`; a field with a default makes its file optional.
    """

    factions: list[Faction]
    locations: list[Location]
    paths: list[Edge]
    threats: list[Threat] = []  # initial contents; optional so plain maps still load

    # Derived lookups shared by the validators below (validators run in definition order; refs before connectivity).
    @property
    def loc_ids_lst(self) -> list[str]:
        return [loc.id for loc in self.locations]

    @property
    def loc_ids_set(self) -> set[str]:
        return set(self.loc_ids_lst)

    @property
    def faction_ids_set(self) -> set[str]:
        return {faction.id for faction in self.factions}

    @property
    def kinds_set(self) -> set[str]:
        return {loc.kind for loc in self.locations}

    @model_validator(mode="after")
    def _check_unique_ids(self) -> Self:
        for el_type, items_lst in (("faction", self.factions), ("location", self.locations), ("threat", self.threats)):
            seen_set: set[str] = set()
            for item in items_lst:
                if item.id in seen_set:
                    raise ValueError(f"duplicate {el_type} id: {item.id!r}")
                seen_set.add(item.id)
        return self

    @model_validator(mode="after")
    def _check_owners(self) -> Self:
        for loc in self.locations:
            if loc.owner is not None and loc.owner not in self.faction_ids_set:
                raise ValueError(f"location {loc.id!r} has unknown owner {loc.owner!r}")
        return self

    @model_validator(mode="after")
    def _check_location_refs(self) -> Self:
        for edge in self.paths:
            if edge.a not in self.loc_ids_set or edge.b not in self.loc_ids_set:
                raise ValueError(f"path {edge.a!r}-{edge.b!r} references an unknown location")
        for threat in self.threats:
            if threat.location not in self.loc_ids_set:
                raise ValueError(f"threat {threat.id!r} references unknown location {threat.location!r}")
        return self

    @model_validator(mode="after")
    def _check_faction_access(self) -> Self:
        # A typo in allowed_* would silently deny entry, so every entry must match something on the map.
        for faction in self.factions:
            if unknown_set := faction.allowed_kinds - self.kinds_set:
                raise ValueError(f"faction {faction.id!r} allows unknown location kinds {sorted(unknown_set)}")
            if unknown_set := faction.allowed_ids - self.loc_ids_set:
                raise ValueError(f"faction {faction.id!r} allows unknown location ids {sorted(unknown_set)}")
        return self

    @model_validator(mode="after")
    def _check_connected(self) -> Self:
        loc_ids_lst = self.loc_ids_lst
        if not loc_ids_lst:
            return self
        adjacency_dict = build_adjacency(loc_ids_lst, self.paths)
        reached_set, stack_lst = {loc_ids_lst[0]}, [loc_ids_lst[0]]
        while stack_lst:
            for neighbor_id in adjacency_dict[stack_lst.pop()]:
                if neighbor_id not in reached_set:
                    reached_set.add(neighbor_id)
                    stack_lst.append(neighbor_id)
        if missing_set := self.loc_ids_set - reached_set:
            raise ValueError(f"world graph is disconnected; unreachable: {sorted(missing_set)}")
        return self
