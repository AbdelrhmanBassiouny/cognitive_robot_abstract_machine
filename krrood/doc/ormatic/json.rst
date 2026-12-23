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

It needs pydantic 2.9 or newer, which ``pip install "krrood-serialization[validation]"``
installs. A plain ``krrood`` already brings some version of pydantic 2 through mlflow; a
plain ``krrood-serialization`` brings none.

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
named after. In JSON only the outermost object carries ``"__json_type__"``: a nested one
is written and read as the class its field is typed with.

A field may hold:

- a ``str``, ``int``, ``float`` or ``bool``, a ``date``, ``datetime``, ``time`` or
  ``timedelta``, an enum, or another ``ValidatedDataclass``,
- a ``list``, ``set``, ``frozenset``, ``tuple`` or ``dict`` of these, with its element
  types given,
- any of them or ``None``.

Every other type raises an ``UnsupportedFieldError`` that names the class and the field,
when the class is defined, or when it is first used if a type it names is defined later.
So do an ``InitVar`` and a field with ``compare=False``, or with ``init=False`` and no
default.
For fields holding classes with a ``to_json`` of their own, use an ordinary dataclass.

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

Assigning to a field of an existing instance is not checked at once. ``to_json`` reads
back what it is about to write, and raises an error if that fails or gives an instance
that is not equal, for example because a field holds an instance of a subclass.

What it does not do:

- Values that are easily converted are, as pydantic does: ``"1.5"`` is read into a
  ``float`` field as ``1.5``, and ``"yes"`` into a ``bool`` field as ``True``. A default
  value is not checked.
- A ``datetime`` keeps the offset of its time zone, not the name of the zone. A ``time``
  with a named zone loses it, and both lose ``fold``.
- Writing raises an error for a ``dict`` with tuples as keys, or with members of a plain
  ``Enum`` whose values are numbers, and for an enum whose values are tuples or dates. A
  ``set`` of validated dataclasses cannot be made.
- :meth:`~krrood.adapters.json_serializer.SubclassJSONSerializer.update_from_json_diff`
  does not convert or check what it puts into the fields.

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



