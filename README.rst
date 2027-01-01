Nexus Chat
==========

A universal AI chat client with custom API support, built with
`Briefcase`_ (part of `The BeeWare Project`_).

Features
--------

* Chat with any OpenAI-compatible ``/v1/chat/completions`` API.
* Multi-turn conversations: each session stores structured message history and
  sends it back to the model as context.
* Session management (create, switch, clear, delete) with local persistence.
* Settings (API key, base URL, model) are saved locally and reused on startup.
* Version history / update check backed by the ``NC-Updater`` GitHub Pages feed.
* Automated GitHub Actions builds for Windows, macOS and Android.

Status
------

This is an actively developed project; releases are pre-releases for now. See
``CHANGELOG`` for details.

Run locally
-----------

::

    python -m venv .venv
    # Windows: .venv\\Scripts\\activate
    # macOS/Linux: source .venv/bin/activate
    pip install briefcase
    briefcase dev

Run tests
---------

::

    pip install httpx pytest
    python -m pytest tests -q

Configuration files
-------------------

* ``~/.nexus_chat_config.json`` -- API key, base URL and model.
  The API key is stored in plain text; restrict access to this file
  (the app sets mode ``0600`` on POSIX systems).
* ``~/.nexus_chat_history.json`` -- chat sessions and messages.

Windows installer
-----------------

The Windows MSI is built as a per-machine installer, so installing or
uninstalling requires administrator privileges. This avoids Windows Installer
Error 1926 / Error 5, which can occur when a per-user MSI uninstalls from a
secondary NTFS drive (rollback files under ``<Drive>:\Config.Msi`` cannot have
their security set).

Releases
--------

Tagging ``v*.*.*`` (or manually running the ``Build, Test and Release
Nexus-Chat`` workflow with an existing tag) builds the three platform packages,
creates a GitHub Release, and updates the version files in the ``NC-Updater``
repository.

.. _`Briefcase`: https://briefcase.readthedocs.io/
.. _`The BeeWare Project`: https://beeware.org/
