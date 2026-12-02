"""Run the Streamlit CLI with a Windows-compatible event loop."""

import asyncio
import sys

from streamlit.web.cli import main


if __name__ == '__main__':
    if sys.platform == 'win32':
        # Python 3.13's Proactor transport can fail during shutdown of a reset socket.
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    main(prog_name='streamlit')
