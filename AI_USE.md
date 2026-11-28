# Use of AI in this project

- Claude (Anthropic) was used for planning and research: shaping the requirements, the design and the rules for
  data, calculations and stock selection, and checking library documentation.
- Claude Code was used for implementation: writing the code, the tests and the documentation in this repository.

No AI runs inside the app. The app makes no AI or language-model calls, and no network calls at runtime: it reads a
local snapshot, and `.streamlit/config.toml` binds the server to localhost and disables Streamlit's usage
statistics. The only network use in the project is the one-time fetch script `scripts/fetch_snapshot.py`, which
downloads the snapshot from Yahoo Finance. Stock selection, allocation and every piece of explanation text come from
deterministic rules and fixed text templates in the code, so the same snapshot and inputs always give the same
output.
