"""Foreground API launcher. Importing this module never imports the application."""
import os
import re
import sys


def command(port=None):
    value = os.environ.get('PORT', '8000') if port is None else port
    if not re.fullmatch(r'[0-9]{1,5}', value) or not 1 <= int(value) <= 65535:
        raise ValueError('PORT must be an integer from 1 to 65535')
    return [sys.executable, '-m', 'uvicorn', 'app.main:app',
            '--host', '0.0.0.0', '--port', str(int(value))]


def main():
    try:
        args = command()
    except ValueError as error:
        raise SystemExit(str(error)) from None
    os.execv(sys.executable, args)


if __name__ == '__main__':
    main()
