"""
Keeps the class diagram of the symbol graph from one krrood test to the next while no
test changed it.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field

from krrood.class_diagrams.class_diagram import ClassDiagram
from krrood.symbol_graph.symbol_graph import SymbolGraph

# %% what a diagram held when it was built


@dataclass(kw_only=True)
class BuiltClassDiagram:
    """
    A class diagram together with what it held right after it was built.
    """

    class_diagram: ClassDiagram
    """
    The diagram, which tests may have changed since.
    """

    contents_when_built: list[object] = field(init=False)
    """
    The wrapped classes and relations the diagram was built with.
    """

    def __post_init__(self):
        self.contents_when_built = self.current_contents()

    def current_contents(self) -> list[object]:
        """
        :return: The wrapped classes and relations the diagram holds now.
        """
        graph = self.class_diagram._dependency_graph
        return [*graph.nodes(), *graph.edges()]

    def is_unchanged(self) -> bool:
        """
        :return: Whether the diagram holds the same objects as when it was built.
        """
        return list(map(id, self.current_contents())) == list(
            map(id, self.contents_when_built)
        )


# %% symbol graphs of the tests


@dataclass(kw_only=True)
class SymbolGraphPerTest:
    """
    Gives every test an empty symbol graph over the classes that exist when it starts.
    """

    packages: list[str]
    """
    The packages whose classes the symbol graphs include.
    """

    kept: BuiltClassDiagram | None = field(default=None, init=False)
    """
    The diagram the next test can start with, or None if it needs one of its own.
    """

    def start(self) -> SymbolGraph:
        """
        Replace the current symbol graph by an empty one.

        :return: The new symbol graph, whose class diagram equals a freshly built one.
        """
        SymbolGraph.clear_instance()
        classes = SymbolGraph(
            packages=self.packages, _class_diagram=ClassDiagram(classes=[])
        )._collect_classes()
        SymbolGraph.clear_instance()
        if self.kept and self.kept.is_unchanged():
            if self.kept.class_diagram.classes == classes:
                return SymbolGraph(
                    packages=self.packages, _class_diagram=self.kept.class_diagram
                )
        self.kept = None
        symbol_graph = SymbolGraph(packages=self.packages)
        if not self.has_class_local_to_a_function(classes=classes):
            self.kept = BuiltClassDiagram(class_diagram=symbol_graph.class_diagram)
        return symbol_graph

    @staticmethod
    def has_class_local_to_a_function(*, classes: Iterable[type]) -> bool:
        """
        :param classes: The classes of a diagram.
        :return: Whether a test body defines one of them, so that keeping the diagram
            would keep the class alive after its test.
        """
        return any("<locals>" in class_.__qualname__ for class_ in classes)
