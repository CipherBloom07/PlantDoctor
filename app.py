"""Hosted runtime entry point. No owner-mode fallback on hosted instances."""
import os
os.environ["MUNDAWISE_REQUIRE_RESTRICTED_DB"]="YES"
os.environ["MUNDAWISE_HOSTED"]="YES"
from backend.app import app
