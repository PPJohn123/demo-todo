# -*- coding: utf-8 -*-
# Copyright 2024-2025 Streamlit Inc.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#    http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import streamlit as st
from dataclasses import asdict, dataclass, field, replace
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
import uuid

st.set_page_config(page_title="To-do list", page_icon=":memo:")

# Declare alias for st.session_state, just for convenience.
state = st.session_state


@dataclass
class Todo:
    text: str
    is_done: bool = False
    uid: str = field(default_factory=lambda: str(uuid.uuid4()))


DATA_FILE = Path(__file__).resolve().with_name("todos.json")


def save_todos(todos):
    payload = json.dumps([asdict(t) for t in todos], ensure_ascii=False, indent=2)
    temp = NamedTemporaryFile(mode="w", encoding="utf-8", dir=DATA_FILE.parent,
                              delete=False)
    path = Path(temp.name)
    try:
        with temp:
            temp.write(payload)
        path.replace(DATA_FILE)
    finally:
        path.unlink(missing_ok=True)


def load_todos():
    try:
        data = DATA_FILE.read_text(encoding="utf-8")
    except FileNotFoundError:
        todos = [Todo(text=t) for t in ("Buy milk", "Wash dishes", "Write a novel")]
        save_todos(todos)
        return todos
    rows = json.loads(data)
    if not isinstance(rows, list):
        raise ValueError("Expected a list of tasks")
    todos = []
    seen = set()
    for row in rows:
        if not (isinstance(row, dict) and isinstance(row.get("text"), str)
                and isinstance(row.get("is_done"), bool)
                and isinstance(row.get("uid"), str) and row["uid"] not in seen):
            raise ValueError("Invalid task record")
        todos.append(Todo(**row))
        seen.add(row["uid"])
    return todos


def commit(todos):
    try:
        save_todos(todos)
    except OSError as error:
        state.save_error = str(error)
        return False
    state.todos = todos
    return True


if "todos" not in state:
    try:
        state.todos = load_todos()
    except (ValueError, TypeError) as error:
        st.error(
            f"The saved list at `{DATA_FILE}` could not be read. "
            "Back up this file first. Repair it to recover your tasks, or move it "
            "aside to start a new list. Then reload the app."
        )
        st.caption(f"Details: {error}")
        st.stop()
    except OSError as error:
        st.error(f"Cannot access `{DATA_FILE}`. Check file and folder permissions. {error}")
        st.stop()

if "save_error" in state:
    st.error(f"Changes could not be saved: {state.pop('save_error')}")


def remove_todo(i):
    commit(state.todos[:i] + state.todos[i + 1:])


def add_todo():
    if commit([*state.todos, Todo(text=state.new_item_text)]):
        state.new_item_text = ""


def check_todo(i, new_value):
    todos = state.todos.copy()
    todos[i] = replace(todos[i], is_done=new_value)
    if not commit(todos):
        state[f"todo-chk-{todos[i].uid}"] = state.todos[i].is_done


def delete_all_checked():
    commit([t for t in state.todos if not t.is_done])


with st.container(horizontal_alignment="center"):
    st.title(
        ":orange[:material/checklist:] To-do list",
        width="content",
        anchor=False,
    )

with st.form(key="new_item_form", border=False):
    with st.container(
        horizontal=True,
        vertical_alignment="bottom",
    ):
        st.text_input(
            "New item",
            label_visibility="collapsed",
            placeholder="Add to-do item",
            key="new_item_text",
        )

        st.form_submit_button(
            "Add",
            icon=":material/add:",
            on_click=add_todo,
        )

total = len(state.todos)
completed = sum(todo.is_done for todo in state.todos)
total_column, completed_column, remaining_column = st.columns(3)
total_column.metric("Total", total)
completed_column.metric("Completed", completed)
remaining_column.metric("Remaining", total - completed)

if state.todos:
    with st.container(gap=None, border=True):
        for i, todo in enumerate(state.todos):
            with st.container(horizontal=True, vertical_alignment="center"):
                st.checkbox(
                    todo.text,
                    value=todo.is_done,
                    width="stretch",
                    on_change=check_todo,
                    args=[i, not todo.is_done],
                    key=f"todo-chk-{todo.uid}",
                )
                st.button(
                    ":material/delete:",
                    type="tertiary",
                    on_click=remove_todo,
                    args=[i],
                    key=f"delete_{i}",
                )

    with st.container(horizontal=True, horizontal_alignment="center"):
        st.button(
            ":small[Delete all checked]",
            icon=":material/delete_forever:",
            type="tertiary",
            on_click=delete_all_checked,
        )

else:
    st.info("No to-do items. Go fly a kite! :material/family_link:")
