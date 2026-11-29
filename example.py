"""In-memory start/stop latch using two inputs and one internal relay."""
from pyrung import Program, Or, out, rung
from pyrung.click import ClickBlocks

x, _, c, *_ = ClickBlocks()
start, stop, relay = x[1], x[2], c[1]

with Program() as logic:
    with rung(Or(start, relay), ~stop):
        out(relay)
