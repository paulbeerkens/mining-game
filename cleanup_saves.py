"""Run on the board before uploading the larger version 5 game."""
import os
import sys


def remove_old_saves():
    for name in ('factory.save0', 'factory.save1', 'factory.save4-0', 'factory.save4-1'):
        try:
            os.remove('/' + name)
        except OSError as error:
            if error.args[0] != 2:  # ENOENT
                raise


if __name__ == '__main__' and sys.implementation.name == 'micropython':
    remove_old_saves()
