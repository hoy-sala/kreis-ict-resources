# Archived one-off script

## `add_notes_cards.py`

This was a one-off helper used to insert the three "Student Notes" download
cards into the root `index.html`. It is **non-idempotent**: running it again
would insert the same cards a second time and produce duplicates.

Its changes are already baked into `index.html`, so **do not re-run it**.
Keep it here for historical reference only.

The current, self-maintaining site tooling is `check_links.py` at the
repository root; additions to the download grid should be made directly in
`index.html` and verified with that script.
