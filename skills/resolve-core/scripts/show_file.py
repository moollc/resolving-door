"""Open a finished file or folder in the program the system uses for it, on macOS, Windows and Linux. For other scripts to import.

usage: from show_file import show_file; show_file('/abs/file.mp4')"""
import os
import subprocess
import sys


def show_file(path, mac_app=None):
    """Hands the path over and returns at once. A computer without a desktop only gets a note, the finished work stays finished."""
    if sys.platform == 'win32':
        os.startfile(path)
        return
    cmd = ['open', *(['-a', mac_app] if mac_app else []), path] if sys.platform == 'darwin' else ['xdg-open', path]
    try:
        subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        print('Open this yourself: %s' % path)


if __name__ == '__main__':
    print(__doc__)
