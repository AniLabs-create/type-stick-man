#!/usr/bin/env python3
"""
Type Stick Man Fight
---------------------
Entry point. Run with:

    python main.py

See README.md for controls, installation, and how the code is organised.
"""

from game.game import Game


def main():
    game = Game()
    game.run()


if __name__ == "__main__":
    main()
