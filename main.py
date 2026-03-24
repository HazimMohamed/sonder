"""
Sonder — AI adventure engine
Entry point: launches the Textual app with title screen → character creation → game.
"""
from __future__ import annotations

import sys
import os

# Put the project root on sys.path so engine, agents, providers, ui are importable
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ui.app import DungeonApp

if __name__ == "__main__":
    DungeonApp(save_path="dungeon_save.json").run()
