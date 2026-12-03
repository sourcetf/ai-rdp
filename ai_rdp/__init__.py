"""ai-rdp: scriptable RDP client for AI agents."""

from .client import RDPAgent, RDPError
from .keys import SCANCODES, parse_combo, scancode

__all__ = ["RDPAgent", "RDPError", "SCANCODES", "parse_combo", "scancode"]
__version__ = "0.1.0"
