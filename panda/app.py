"""Open the original stage in a resizable Windows desktop window."""

import ctypes
import sqlite3

import pygame as pg

from . import TITLE
from .display import Display, Sounds
from .features import Store
from .runtime import ASSETS
from .scenes import Scenes


WINDOW_SIZE = (864, 648)
STEP = 1 / 30


def event_loop(window, scenes, display):
    frame_clock = pg.time.Clock()
    window_size = window.get_size()
    fullscreen = False
    carry = 0
    while True:
        carry += min(frame_clock.tick(60) / 1000, 0.15)
        for event in pg.event.get():
            toggle_fullscreen = False
            if event.type == pg.QUIT:
                return
            if event.type == pg.MOUSEBUTTONUP and event.button == 1:
                display.click(event.pos)
            elif event.type == pg.MOUSEWHEEL:
                display.scroll(pg.mouse.get_pos(), event.y)
            elif event.type == pg.KEYDOWN:
                if event.key == pg.K_F11:
                    toggle_fullscreen = True
                elif event.key == pg.K_ESCAPE and not display.composition:
                    if scenes.scene != "home" or display.question:
                        display.focus_key = None
                        scenes.back(display.input_text if display.question else None)
                        display.sync_input()
                    else:
                        toggle_fullscreen = fullscreen
                elif event.key == pg.K_TAB and not display.question:
                    display.tab(bool(event.mod & pg.KMOD_SHIFT))
                elif (event.key in (pg.K_RETURN, pg.K_KP_ENTER)
                      and not display.question and display.activate_focus()):
                    pass
                elif display.question:
                    display.edit(event.key, event.mod)
                elif event.key in (pg.K_RETURN, pg.K_KP_ENTER):
                    if scenes.scene == "math" and scenes.math_answered:
                        scenes.next_problem()
                        display.sync_input()
            elif event.type == pg.TEXTINPUT and display.question:
                display.insert(event.text)
            elif event.type == pg.TEXTEDITING and display.question:
                display.composition = event.text
            if toggle_fullscreen:
                if fullscreen:
                    window = pg.display.set_mode(window_size, pg.RESIZABLE)
                else:
                    window_size = window.get_size()
                    window = pg.display.set_mode((0, 0), pg.FULLSCREEN)
                fullscreen = not fullscreen
        while carry >= STEP:
            scenes.step(STEP)
            carry -= STEP
        display.sync_input()
        display.draw(window)
        pg.display.flip()


def main():
    pg.mixer.pre_init(44100, -16, 2, 1024)
    pg.init()
    scenes = None
    store = None
    try:
        pg.display.set_caption(TITLE)
        pg.display.set_icon(pg.image.load(str(ASSETS.joinpath("app.png"))))
        window = pg.display.set_mode(WINDOW_SIZE, pg.RESIZABLE)
        pg.key.stop_text_input()
        store = Store()
        scenes = Scenes(store, Sounds())
        display = Display(scenes)
        scenes.step(STEP)
        display.draw(window)
        event_loop(window, scenes, display)
    except (OSError, sqlite3.Error) as exc:
        if not hasattr(ctypes, "windll"):
            raise
        ctypes.windll.user32.MessageBoxW(None, f"读取或保存文件时出了问题。\n\n{exc}", TITLE, 0x10)
    finally:
        if scenes:
            scenes.close()
        elif store:
            store.close()
        pg.quit()
