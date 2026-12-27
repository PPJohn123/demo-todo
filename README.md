# To-do list

A simple to-do list written in Streamlit.

## View it in one click

[![Streamlit App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://todo.streamlit.app)

## Try it on your machine

1. Get the code:

   ```sh
   $ git clone https://github.com/streamlit/demo-todo.git
   ```

2. Start a virtual environment and get the dependencies (requires uv):

   ```sh
   $ uv venv

   $ .venv/bin/activate

   $ uv sync
   ```

3. Start the app:

    ```sh
    $ streamlit run
    ```

## Local storage

Run `uv run streamlit run streamlit_app.py` from the project directory.
The app saves each change to `todos.json` beside `streamlit_app.py`.
The first run creates three sample tasks. An empty saved list stays empty.

All sessions share this file. Use one editing session at a time because
concurrent edits can overwrite each other. The project directory must be
writable and kept across restarts.

## Run the persistence tests

From the project directory, run:

```sh
uv run --frozen python -m unittest -v test_persistence
```

Each test runs a copy of the app in a temporary directory and uses its own
data file. The permission test reports a skip if the current account can
still read a file after its read permissions are removed.
