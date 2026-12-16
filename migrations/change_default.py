"""Apply the new default of a question, if the project still uses the old one.

Run it as a migration in the `before` stage, with Copier's Python interpreter:

    {{ _copier_python }} change_default.py DST_PATH ANSWERS_FILE QUESTION

Customized answers are left untouched, but these options can update them if they're
lists:

- `--add-new-items`: add the items that are only in the new default.
- `--remove-old-items`: remove the items that are only in the old default.
"""

import os
from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory

import yaml
from copier import run_copy


def get_default(answers, question, version):
    """Simulate a copy of that template version, to get the default it would use."""
    with TemporaryDirectory() as tmp:
        copy = run_copy(
            answers["_src_path"],
            tmp,
            data={k: v for k, v in answers.items() if not k.startswith("_")},
            vcs_ref=version,
            defaults=True,
            pretend=True,
            quiet=True,
            skip_tasks=True,
            unsafe=True,
        )
    return copy.answers.combined.get(question)


def change_default(
    dst_path,
    answers_rel_path,
    question,
    add_new_items=False,
    remove_old_items=False,
):
    answers_path = Path(dst_path, answers_rel_path)
    answers = yaml.safe_load(answers_path.read_text())
    if question not in answers:
        return
    answer = answers.pop(question)
    if (add_new_items or remove_old_items) and not isinstance(answer, list):
        raise TypeError(
            "--add-new-items and --remove-old-items only support lists, "
            f"but the answer to {question} is: {answer!r}"
        )
    old_default = get_default(answers, question, answers["_commit"])
    # If it's the old default, leave it out, so Copier will use the new one
    if answer != old_default:
        if not (add_new_items or remove_old_items):
            return
        # There's no old default if the question didn't exist back then
        old_default = old_default or []
        new_default = get_default(answers, question, os.environ["VERSION_TO"])
        if remove_old_items:
            removed = [item for item in old_default if item not in new_default]
            answer = [item for item in answer if item not in removed]
        if add_new_items:
            added = [item for item in new_default if item not in old_default]
            answer += [item for item in added if item not in answer]
        answers[question] = answer
    answers_path.write_text(yaml.safe_dump(answers))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("dst_path")
    parser.add_argument("answers_rel_path")
    parser.add_argument("question")
    parser.add_argument("--add-new-items", action="store_true")
    parser.add_argument("--remove-old-items", action="store_true")
    change_default(**vars(parser.parse_args()))
