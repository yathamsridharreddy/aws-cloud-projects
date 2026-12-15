"""Vercel serverless entry point: exposes the Flask API as `app`."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

from backend.app import create_app  # noqa: E402

app = create_app()
