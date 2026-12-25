"""
Writes a Python goal in EQL and an EQL goal in Python, connective by connective, so that
the same goal can be asked about in both notations.
"""

from __future__ import annotations

import ast
import itertools
from dataclasses import dataclass, field
from enum import StrEnum

from krrood.exceptions import DataclassException
from written_goals import Language

# %% why a goal has no counterpart


@dataclass(kw_only=True)
class HasNoCounterpart(DataclassException):
    """
    A goal uses something that this translation does not know in the other notation.
    """

    part: str
    """
    What it uses.
    """

    def error_message(self) -> str:
        return f"This is not translated: {self.part}."

    def suggest_correction(self) -> str:
        return "Take a goal that only combines relations."


# %% the words of both notations


class EqlWord(StrEnum):
    """
    The functions EQL combines conditions with.
    """

    EVERY = "and_"
    SOME = "or_"
    OPPOSITE = "not_"
    IMPLIES = "implies"
    FOR_ALL = "for_all"
    EXISTS = "exists"
    VARIABLE = "variable"


class PythonWord(StrEnum):
    """
    The functions Python goes through several things with.
    """

    ALL = "all"
    ANY = "any"


def _call(*, function: str, arguments: list[ast.expr]) -> ast.Call:
    """
    :param function: The name of a function.
    :param arguments: What it is given, by position.
    :return: The call.
    """
    return ast.Call(
        func=ast.Name(id=function, ctx=ast.Load()), args=arguments, keywords=[]
    )


def _function_name(*, node: ast.AST) -> str:
    """
    :param node: A piece of code.
    :return: The name of the function it calls, empty if it is no plain call.
    """
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        return node.func.id
    return ""


# %% from EQL to Python


@dataclass(kw_only=True)
class ToPython(ast.NodeTransformer):
    """
    Writes one EQL function with Python's own words.
    """

    domains: dict[str, ast.expr] = field(default_factory=dict)
    """
    By variable, what it goes through.
    """

    def visit_Assign(self, node: ast.Assign) -> ast.stmt | None:
        if _function_name(node=node.value) != EqlWord.VARIABLE:
            self.generic_visit(node)
            return node
        self.domains[node.targets[0].id] = self.visit(node.value.args[1])
        return None

    def visit_Call(self, node: ast.Call) -> ast.expr:
        name = _function_name(node=node)
        if any(isinstance(argument, ast.Starred) for argument in node.args) and (
            name in (EqlWord.EVERY, EqlWord.SOME)
        ):
            return self._over_a_list_(node=node, name=name)
        if name in (EqlWord.FOR_ALL, EqlWord.EXISTS):
            return self._over_things_(node=node, name=name)
        self.generic_visit(node)
        match name:
            case EqlWord.EVERY | EqlWord.SOME:
                if len(node.args) == 1:
                    return node.args[0]
                kind = ast.And() if name == EqlWord.EVERY else ast.Or()
                return ast.BoolOp(op=kind, values=node.args)
            case EqlWord.OPPOSITE:
                return ast.UnaryOp(op=ast.Not(), operand=node.args[0])
            case EqlWord.IMPLIES:
                claim, needed = node.args
                return ast.BoolOp(
                    op=ast.Or(),
                    values=[ast.UnaryOp(op=ast.Not(), operand=claim), needed],
                )
        return node

    def _over_a_list_(self, *, node: ast.Call, name: str) -> ast.expr:
        """
        :param node: ``and_(*[...])`` or ``or_(*[...])``.
        :param name: Which of the two.
        :return: The same with ``all`` or ``any``.
        """
        self.generic_visit(node)
        if len(node.args) > 1:
            raise HasNoCounterpart(part="a list of conditions beside other conditions")
        word = PythonWord.ALL if name == EqlWord.EVERY else PythonWord.ANY
        return _call(function=word, arguments=[node.args[0].value])

    def _over_things_(self, *, node: ast.Call, name: str) -> ast.expr:
        """
        :param node: ``for_all(...)`` or ``exists(...)``.
        :param name: Which of the two.
        :return: The same with ``all`` or ``any``.
        """
        variable, condition = node.args
        if not isinstance(variable, ast.Name) or variable.id not in self.domains:
            raise HasNoCounterpart(part="a variable that is declared elsewhere")
        loop = ast.comprehension(
            target=ast.Name(id=variable.id, ctx=ast.Store()),
            iter=self.domains[variable.id],
            ifs=[],
            is_async=0,
        )
        word = PythonWord.ALL if name == EqlWord.FOR_ALL else PythonWord.ANY
        return _call(
            function=word,
            arguments=[ast.GeneratorExp(elt=self.visit(condition), generators=[loop])],
        )


# %% from Python to EQL


@dataclass(kw_only=True)
class ToEql(ast.NodeTransformer):
    """
    Writes one Python function with EQL's words.
    """

    names_left: itertools.count = field(default_factory=lambda: itertools.count(1))
    """
    Numbers for the variables that have to be declared.
    """

    declared: list[ast.stmt] = field(default_factory=list)
    """
    The declarations of variables, which go to the top of the function.
    """

    loops: int = 0
    """
    How many loops the code being translated stands in.
    """

    def visit_FunctionDef(self, node: ast.FunctionDef) -> ast.stmt:
        self.declared = []
        self.generic_visit(node)
        has_text = isinstance(node.body[0], ast.Expr)
        position = next(
            (
                index
                for index, statement in enumerate(node.body)
                if isinstance(statement, ast.Return)
            ),
            int(has_text),
        )
        node.body[position:position] = self.declared
        return node

    def visit_If(self, node: ast.If) -> ast.stmt:
        raise HasNoCounterpart(part="a branch in the code")

    def visit_For(self, node: ast.For) -> ast.stmt:
        raise HasNoCounterpart(part="a loop in the code")

    def visit_IfExp(self, node: ast.IfExp) -> ast.expr:
        raise HasNoCounterpart(part="a choice between two values")

    def visit_BoolOp(self, node: ast.BoolOp) -> ast.expr:
        self.generic_visit(node)
        word = EqlWord.EVERY if isinstance(node.op, ast.And) else EqlWord.SOME
        return _call(function=word, arguments=node.values)

    def visit_UnaryOp(self, node: ast.UnaryOp) -> ast.expr:
        self.generic_visit(node)
        if not isinstance(node.op, ast.Not):
            return node
        return _call(function=EqlWord.OPPOSITE, arguments=[node.operand])

    def visit_Compare(self, node: ast.Compare) -> ast.expr:
        self.generic_visit(node)
        if any(isinstance(how, ast.In | ast.NotIn | ast.Is) for how in node.ops):
            raise HasNoCounterpart(part="membership in a list")
        if len(node.ops) == 1:
            return node
        sides = [node.left, *node.comparators]
        return _call(
            function=EqlWord.EVERY,
            arguments=[
                ast.Compare(left=left, ops=[how], comparators=[right])
                for left, how, right in zip(sides, node.ops, sides[1:])
            ],
        )

    def visit_Call(self, node: ast.Call) -> ast.expr:
        name = _function_name(node=node)
        if name not in (PythonWord.ALL, PythonWord.ANY):
            self.generic_visit(node)
            return node
        loop = node.args[0]
        if not isinstance(loop, ast.GeneratorExp | ast.ListComp):
            raise HasNoCounterpart(part="a loop that is written elsewhere")
        if len(loop.generators) > 1 or self.loops:
            raise HasNoCounterpart(part="a loop in a loop")
        return self._over_things_(
            condition=loop.elt, loop=loop.generators[0], is_all=name == PythonWord.ALL
        )

    def _over_things_(
        self, *, condition: ast.expr, loop: ast.comprehension, is_all: bool
    ) -> ast.expr:
        """
        :param condition: What is asked of each thing.
        :param loop: Which things.
        :param is_all: Whether it is asked of all of them, not of any.
        :return: ``for_all`` or ``exists``, or a list where names are gone through.
        """
        self.loops += 1
        condition = self.visit(condition)
        filters = [self.visit(part) for part in loop.ifs]
        self.loops -= 1
        if not _goes_through_things(domain=loop.iter):
            if filters:
                raise HasNoCounterpart(part="a filter on a list of names")
            listed = ast.ListComp(elt=condition, generators=[loop])
            starred = ast.Starred(value=listed, ctx=ast.Load())
            word = EqlWord.EVERY if is_all else EqlWord.SOME
            return _call(function=word, arguments=[starred])
        if filters:
            chosen = (
                filters[0]
                if len(filters) == 1
                else _call(function=EqlWord.EVERY, arguments=filters)
            )
            word = EqlWord.IMPLIES if is_all else EqlWord.EVERY
            condition = _call(function=word, arguments=[chosen, condition])
        name = f"any_thing_{next(self.names_left)}"
        renaming = Renaming(old=loop.target.id, new=name)
        domain = _call(
            function=EqlWord.VARIABLE,
            arguments=[ast.Name(id="Thing", ctx=ast.Load()), loop.iter],
        )
        self.declared.append(
            ast.Assign(targets=[ast.Name(id=name, ctx=ast.Store())], value=domain)
        )
        word = EqlWord.FOR_ALL if is_all else EqlWord.EXISTS
        return _call(
            function=word,
            arguments=[ast.Name(id=name, ctx=ast.Load()), renaming.visit(condition)],
        )


@dataclass(kw_only=True)
class Renaming(ast.NodeTransformer):
    """
    Gives a name in a piece of code another name.
    """

    old: str
    """
    The name it has.
    """

    new: str
    """
    The name it gets.
    """

    def visit_Name(self, node: ast.Name) -> ast.expr:
        if node.id == self.old:
            node.id = self.new
        return node


def _goes_through_things(*, domain: ast.expr) -> bool:
    """
    :param domain: What a loop goes through.
    :return: Whether that is the kitchen's list of things.
    """
    return isinstance(domain, ast.Attribute) and domain.attr == "things"


# %% whole goals


@dataclass(kw_only=True)
class GoalText:
    """
    The code of one goal, with the helpers it calls and nothing else.
    """

    language: Language
    """
    The notation it is written in.
    """

    code: str
    """
    The code, without the remarks of whoever wrote it.
    """

    @classmethod
    def cut_out(
        cls, *, language: Language, code: str, name: str, new_name: str
    ) -> GoalText:
        """
        :param language: The notation the code is written in.
        :param code: Code that may hold several goals and helpers.
        :param name: The goal to take.
        :param new_name: What it is to be called.
        :return: That goal and what it needs, each name marked with the new name, so that
            several goals can stand in one text.
        """
        module = ast.parse(code)
        defined = {_defined_name(statement): statement for statement in module.body}
        defined.pop("", None)
        needed, open_names = [], [name]
        while open_names:
            wanted = open_names.pop()
            if wanted in needed or wanted not in defined:
                continue
            needed.append(wanted)
            open_names += sorted(
                {
                    node.id
                    for node in ast.walk(defined[wanted])
                    if isinstance(node, ast.Name)
                }
            )
        kept = [defined[wanted] for wanted in defined if wanted in needed]
        text = ast.Module(body=kept, type_ignores=[])
        for wanted in needed:
            helper = wanted.strip("_").removeprefix(f"{name}_")
            new = new_name if wanted == name else f"{new_name}_{helper}"
            _rename_definition(tree=text, old=wanted, new=new)
        for node in ast.walk(text):
            if isinstance(node, ast.FunctionDef) and ast.get_docstring(node):
                node.body = node.body[1:]
        return cls(language=language, code=ast.unparse(text))

    def in_the_other_notation(self) -> GoalText:
        """
        :return: The same goal, written with the words of the other notation.
        """
        module = ast.parse(self.code)
        if self.language is Language.EQL:
            for statement in module.body:
                ToPython().visit(statement)
            other = Language.PYTHON
        else:
            for statement in module.body:
                ToEql().visit(statement)
            other = Language.EQL
        ast.fix_missing_locations(module)
        return GoalText(language=other, code=ast.unparse(module))


def _defined_name(statement: ast.stmt) -> str:
    """
    :param statement: A statement at the top level of some code.
    :return: The name it defines, empty if it defines none.
    """
    match statement:
        case ast.FunctionDef(name=name):
            return name
        case ast.Assign(targets=[ast.Name(id=name)]):
            return name
    return ""


def _rename_definition(*, tree: ast.Module, old: str, new: str) -> None:
    """
    :param tree: Code, which is changed.
    :param old: A name it defines.
    :param new: What that is to be called.
    """
    Renaming(old=old, new=new).visit(tree)
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == old:
            node.name = new
