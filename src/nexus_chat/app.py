import toga

from nexus_chat import __version__
from nexus_chat.ui import ChatInterface


def main():
    chat_interface = ChatInterface()

    return toga.App(
        formal_name="Nexus Chat",
        app_id="com.nexus.chat.app",
        version=__version__,
        startup=chat_interface.startup,
    )
