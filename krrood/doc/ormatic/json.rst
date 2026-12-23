.. _json_serialization:

Working with JSON: SubclassJSONSerializer
=========================================

`krrood` ships a way to serialize polymorphic JSON data.
It is centered around :class:`krrood.adapters.json_serializer.SubclassJSONSerializer`
and two convenience functions :func:`krrood.adapters.json_serializer.to_json`
and :func:`krrood.adapters.json_serializer.from_json`.

When to use it
--------------
Use ``SubclassJSONSerializer`` whenever you need to persist or exchange
polymorphic dataclass instances (for example a base ``Shape`` with concrete
``Circle`` and ``Rectangle`` subclasses) and you want round‑trip safety without
hand‑crafted ``if/else`` type switches.


.. warning::
    Be aware that due to the limitations of JSON this only works for ONE-TO-ONE/MANY relationships.

How it works (in short)
-----------------------
Each serialized object stores its fully qualified class name under the
``"__json_type__"`` key. During deserialization this type is imported and the
correct subclass is instantiated.

What you implement in your subclass
-----------------------------------
To participate in automatic (de)serialization:

1. Inherit from :class:`krrood.adapters.json_serializer.SubclassJSONSerializer`.
2. Implement ``to_json(self) -> dict`` and include your fields. Always call
   ``super().to_json()`` and merge the result so that ``"__json_type__"`` is
   present.
3. Implement ``@classmethod _from_json(cls, data: dict, **kwargs)`` and return
   an instance of ``cls`` using values from ``data``. This method is invoked by
   the framework after it has resolved the correct subclass.

Minimal example
---------------
.. code-block:: python

   from dataclasses import dataclass
   from krrood.adapters.json_serializer import (
       SubclassJSONSerializer, to_json, from_json
   )

   @dataclass
   class Circle(SubclassJSONSerializer):
       radius: float

       def to_json(self) -> dict:
           base = super().to_json()
           return {**base, "radius": self.radius}

       @classmethod
       def _from_json(cls, data: dict, **kwargs):
           return cls(radius=data["radius"])

   circle = Circle(radius=2.5)
   s = to_json(circle)              # JSON string
   same = from_json(s)              # -> Circle(radius=2.5)

Nested objects and containers
-----------------------------
``from_json`` and the decoder also handle lists and dictionaries recursively.
You can freely nest serializable objects inside containers:

.. code-block:: python

   payload = {
       "title": "shapes",
       "items": [Circle(1.0), Circle(2.0)],
   }

   s = to_json(payload)
   restored = from_json(s)
   # restored["items"] contains Circle instances

Working with dataclasses
------------------------
The library plays well with Python dataclasses. Keep your constructors simple
and let ``_from_json`` mirror your dataclass fields. Prefer short, descriptive
field names and avoid unnecessary nesting.

Reading JSON someone else defined
---------------------------------
For data whose shape you do not control, such as a dataset, inherit from
:class:`krrood.adapters.validated_dataclass.ValidatedDataclass` instead. The fields are
all you write: there is no decorator, no ``to_json`` and no ``_from_json``.

It needs pydantic 2.9 or newer, which the extra ``validation`` of ``krrood`` and of
``krrood-serialization`` installs. A plain ``krrood`` already brings some version of
pydantic 2 through mlflow; a plain ``krrood-serialization`` brings none.

.. code-block:: bash

   pip install "krrood-serialization[validation]"

.. code-block:: python

   from krrood.adapters.validated_dataclass import ValidatedDataclass

   class Position(ValidatedDataclass):
       x: float
       y: float

   class Door(ValidatedDataclass):
       position: Position
       opens_inward: bool = True

   Door._from_json(data={"position": {"x": 1, "y": 2.5}})
   # -> Door(position=Position(x=1.0, y=2.5), opens_inward=True)

   Door._from_json(data={"position": {"x": 1, "y": "left"}})
   # -> pydantic.ValidationError, which names position.y

``_from_json`` reads data without ``"__json_type__"``, and ignores keys no field is
named after. ``to_json`` and ``from_json`` convert these classes too, but only the
outermost object carries ``"__json_type__"``: a nested ``ValidatedDataclass`` is written
and read as the class its field is typed with. A nested object of any other
``SubclassJSONSerializer`` is written and read by its own ``to_json`` and ``_from_json``,
so its JSON needs ``"__json_type__"``.

Where the data is irregular, convert the value with pydantic's ``field_validator``
before it is checked. A field that is usually text but sometimes an object:

.. code-block:: python

   import json
   from pydantic import field_validator

   class Placement(ValidatedDataclass):
       guidance: str

       @field_validator("guidance", mode="before")
       @classmethod
       def read_guidance(cls, guidance):
           return guidance if isinstance(guidance, str) else json.dumps(guidance)

.. warning::
    - If a field holds a ``ValidatedDataclass`` that is an instance of a subclass its type
      does not name, ``to_json`` raises a ``pydantic_core.PydanticSerializationError``.
      Name the subclass in the type, as in ``Position | LabelledPosition``; the JSON is
      then read as the class whose fields it fits best.
    - An ordinary dataclass in a field is not guarded this way: the fields a subclass of
      it adds are left out of the JSON without an error. An object in a field typed
      ``Any`` comes back as plain JSON values.
    - Numpy types are not supported as field types.
    - NaN and infinity are written as ``null``, which a ``float`` field refuses to read.
    - A field declared with ``init=False`` is written but not read: it has its default
      again after a round trip.
    - Assigning to a field of an existing instance is not checked; a value of the wrong
      type is only refused by ``to_json``.

Type registry for third‑party types
-----------------------------------
If you need to embed types that you do not control, register dedicated
serializers with :class:`krrood.adapters.json_serializer.TypeRegistry`. UUIDs
are built in and already registered.

.. code-block:: python

   from dataclasses import dataclass
   from decimal import Decimal
   from krrood.utils import get_full_class_name
   from krrood.adapters.json_serializer import (
       JSON_TYPE_NAME, TypeRegistry, to_json, from_json
   )

   # 1) Provide pair of functions
   def serialize_decimal(obj: Decimal) -> dict:
       return {JSON_TYPE_NAME: get_full_class_name(type(obj)), "value": str(obj)}

   def deserialize_decimal(data: dict) -> Decimal:
       return Decimal(data["value"])

   # 2) Register once at startup
   TypeRegistry().register(Decimal, serialize_decimal, deserialize_decimal)

   # 3) Now Decimals inside payloads round‑trip automatically
   s = to_json({"price": Decimal("9.99")})
   restored = from_json(s)  # {"price": Decimal("9.99")}



