# Web entry point for the ICT-Academie Arcade (built with pygbag).
#
# pygbag runs Python + pygame in the browser as WebAssembly. A browser page
# must hand control back to the browser every frame, so this file runs the
# arcade's own App loop (main/main.py, App.run) with an `await` in it.
# The arcade code itself is unchanged; only the web config differs
# (no fullscreen, no GPIO, no LAN score sharing).
import asyncio
import importlib.util
import os
import sys
import threading

import pygame

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "main"))

# Browsers can't start Python threads. The arcade only uses threads for LAN
# multiplayer and shared scores, so in the browser those simply find nobody.
threading.Thread.start = lambda self: None

spec = importlib.util.spec_from_file_location("arcade_app", os.path.join(ROOT, "main", "main.py"))
arcade = importlib.util.module_from_spec(spec)
sys.modules["arcade_app"] = arcade
spec.loader.exec_module(arcade)


# LAN multiplayer needs real network sockets, which a web page doesn't have.
def _no_lan(self):
    self.say("MULTIPLAYER: ONLY ON THE REAL ARCADE")

arcade.App.start_self_host = _no_lan
arcade.App.start_hosting = _no_lan
arcade.App.start_joining = _no_lan


async def main():
    app = arcade.App()
    clock = pygame.time.Clock()
    while app.running:
        dt = min(clock.tick(60), 100)
        try:
            presses = app.input.poll()
            app.state_age += dt
            app.handle(presses)
            app.update(dt)
            app.draw()
            app.present()
        except Exception:
            # Never freeze the page: log it and go back to the start screen.
            import traceback
            traceback.print_exc()
            try:
                app.set_state("games")
            except Exception:
                pass
        await asyncio.sleep(0)


asyncio.run(main())
