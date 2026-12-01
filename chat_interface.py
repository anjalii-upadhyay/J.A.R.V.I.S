"""Launch the local Jarvis web assistant (the console you open in a browser or on your phone).

Run with: .venv\\Scripts\\python.exe chat_interface.py
The interface binds to 127.0.0.1 and opens in the default browser.
"""

from jarvis.web.server import main


if __name__ == "__main__":
    main()
