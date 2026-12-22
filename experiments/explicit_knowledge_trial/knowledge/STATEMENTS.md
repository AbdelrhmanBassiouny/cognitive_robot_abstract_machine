# Statements about how the pieces fit together

`statements.jsonl` holds one JSON object per line. Each states one contract: what a part needs, can do, measures or
changes, and why. A statement does not repeat the current value of a tunable constant; numbers appear only where they
describe a physical robot or follow from geometry.

## Fields

| Field | Content |
|---|---|
| `id` | Area prefix and number: `NAV`, `GRA`, `CON`, `LOC`, `FRA`, `ROB`, `EXE` |
| `area` | `navigation`, `grasping`, `containers`, `locations`, `frames`, `robots`, `execution` |
| `kind` | `need`, `capability`, `unit`, `frame`, `range`, `default`, `effect` |
| `subject` | Dotted name of the class or function, with the field or method where one is meant; `a_T_b` and `a_P_point` are the notation for transformations and points |
| `relation` | One of the relations below |
| `object` | What the subject is related to, as a short phrase or a dotted name |
| `statement` | The contract and its reason |
| `file` | Where the subject lives, relative to this directory |
| `source` | `code`, `documentation` or `general knowledge` |
| `note` | Optional: where code and documentation disagree, or a variant that differs |

## Relations

| Relation | Read as |
|---|---|
| `requires` | The subject only works if the object holds beforehand |
| `can` | The subject is able to do the object |
| `cannot` | The subject is unable to do or guarantee the object |
| `has_drive` | The robot moves its base with this kind of drive |
| `has_part` | The robot or part has this component |
| `lacks` | The subject does not have the object, although one might expect it |
| `in_unit` | The value is given in this unit |
| `in_frame` | The value is expressed in, or is the pose of, this frame |
| `points_along` | The direction or axis coincides with the object |
| `means` | How the value, index, axis or name has to be interpreted |
| `measures` | The quantity the value stands for |
| `allowed_range` | The sensible or accepted range |
| `is_default` | What applies when nothing is given |
| `depends_on` | The subject changes with, or is limited by, the object |
| `judged_by` | The criterion that decides whether the subject succeeded or holds |
| `results_in` | What is true after, or because of, the subject |
| `leaves_unchanged` | What the subject deliberately does not alter |
| `ignores` | An input the subject accepts, or could be expected to use, but that has no influence |
| `allows_contact` | The contacts the subject exempts from collision avoidance |
| `takes_priority` | The subject wins over the object when both cannot be met |
