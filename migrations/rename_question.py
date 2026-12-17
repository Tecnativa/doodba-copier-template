"""Rename a question, keeping the answer the project gave to it.

Run it as a migration in the `before` stage, with Copier's Python interpreter:

    {{ _copier_python }} rename_question.py DST_PATH ANSWERS_FILE OLD_NAME NEW_NAME

If the project already has an answer for the new name, it's kept and the old one is
just dropped.
"""

from argparse import ArgumentParser
from pathlib import Path

import yaml


def rename_question(dst_path, answers_rel_path, old_name, new_name):
    answers_path = Path(dst_path, answers_rel_path)
    answers = yaml.safe_load(answers_path.read_text())
    if old_name not in answers:
        return
    answer = answers.pop(old_name)
    answers.setdefault(new_name, answer)
    answers_path.write_text(yaml.safe_dump(answers))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("dst_path")
    parser.add_argument("answers_rel_path")
    parser.add_argument("old_name")
    parser.add_argument("new_name")
    rename_question(**vars(parser.parse_args()))
