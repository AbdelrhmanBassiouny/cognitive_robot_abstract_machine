"""
Asks a language model to write the published checks from memory, given only the class
names.

python memory_check.py <folder of states> <folder of answers> <client> <model>
"""

from __future__ import annotations

import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from language_model import Answer, LanguageModel
from situation import TaskStates


def ask_from_memory(*, model: LanguageModel, task: TaskStates) -> Answer:
    """
    :param model: The language model.
    :param task: The task.
    :return: What the model remembers of its check.
    """
    instructions = (Path(__file__).with_name("prompts") / "from_memory.md").read_text()
    return model.ask(
        label=f"{task.task} from memory",
        instructions=instructions,
        question=f"class {task.task}(Kitchen)",
    )


if __name__ == "__main__":
    model = LanguageModel(
        client=sys.argv[3], name=sys.argv[4], folder=Path(sys.argv[2])
    )
    tasks = [TaskStates.load(path) for path in sorted(Path(sys.argv[1]).glob("*.json"))]
    with ThreadPoolExecutor(max_workers=4) as pool:
        answers = pool.map(lambda task: ask_from_memory(model=model, task=task), tasks)
    for answer in answers:
        print(f"\n## {answer.label}\n\n{answer.text}")
