"""
The workshop kept in a database, with the tables ORMatic makes from the classes.
"""

from __future__ import annotations

import importlib.util
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool
from typing_extensions import Any

from krrood.class_diagrams.class_diagram import ClassDiagram
from krrood.ormatic.data_access_objects.helper import to_data_access_object
from krrood.ormatic.data_access_objects.to_dao import ToDataAccessObjectState
from krrood.ormatic.eql_interface import SQLAlchemyBackend, eql_to_sql
from krrood.ormatic.ormatic import ORMatic

from workshop import Alarm, Machine, Part


@dataclass(kw_only=True)
class StoredWorkshop:
    """
    A database in memory that holds the parts and their machines.
    """

    parts: list[Any]
    """
    The things to store, with everything they refer to.
    """

    classes: list[type] = field(default_factory=lambda: [Machine, Part, Alarm])
    """
    The classes that get a table.
    """

    engine: Engine = field(init=False)
    """
    The database.
    """

    def __post_init__(self):
        with tempfile.TemporaryDirectory() as folder:
            tables = self._write_tables(folder=Path(folder))
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        tables.Base.metadata.create_all(self.engine)
        state = ToDataAccessObjectState()
        with Session(self.engine) as session:
            session.add_all(
                to_data_access_object(source_object=part, state=state)
                for part in self.parts
            )
            session.commit()

    def _write_tables(self, *, folder: Path) -> Any:
        """
        :param folder: Where the generated file goes.
        :return: The generated module, imported.
        """
        maker = ORMatic(class_dependency_graph=ClassDiagram(classes=self.classes))
        maker.make_all_tables()
        path = folder / "workshop_tables.py"
        with path.open("w") as file:
            maker.to_sqlalchemy_file(file=file)
        specification = importlib.util.spec_from_file_location("workshop_tables", path)
        module = importlib.util.module_from_spec(specification)
        sys.modules["workshop_tables"] = module
        specification.loader.exec_module(module)
        return module

    def answer(self, *, query: Any) -> list[Any]:
        """
        :param query: A query.
        :return: What the database answers.
        """
        return list(eql_to_sql(query, Session(self.engine)).evaluate())

    def statement(self, *, query: Any) -> str:
        """
        :param query: A query.
        :return: The SQL it becomes.
        """
        return str(eql_to_sql(query, Session(self.engine)).sql_query)

    @property
    def backend(self) -> SQLAlchemyBackend:
        """
        :return: The backend that lets a query run here instead of in memory.
        """
        return SQLAlchemyBackend(session_maker=sessionmaker(self.engine))
