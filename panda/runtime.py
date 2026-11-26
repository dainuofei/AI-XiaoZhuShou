"""Original stage assets and the timing primitives used by the opening."""

import json
import math
import random
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from importlib.resources import files

from .original import PROCEDURES, SCRIPTS


ASSETS = files("panda").joinpath("assets")


class Actor:
    def __init__(self, raw):
        self.name = raw["objName"]
        self.x = raw.get("scratchX", 0)
        self.y = raw.get("scratchY", 0)
        self.scale = raw.get("scale", 1)
        self.direction = raw.get("direction", 90)
        self.rotation = raw.get("rotationStyle", "normal")
        self.visible = raw.get("visible", True)
        self.costume = raw.get("currentCostumeIndex", 0)
        self.costumes = raw["costumes"]
        self.variables = {item["name"]: item["value"] for item in raw.get("variables", [])}
        self.lists = {item["listName"]: list(item["contents"]) for item in raw.get("lists", [])}
        self.sounds = {item["soundName"]: item["soundID"] for item in raw.get("sounds", [])}
        self.bubble = None


@dataclass(eq=False)
class Task:
    script: object
    actor: Actor
    work: object
    active: bool = True


class Runtime:
    def __init__(self, sound=None, clock=datetime.now, rng=None):
        manifest = json.loads(ASSETS.joinpath("stage.json").read_text(encoding="utf-8"))
        self.stage = Actor(manifest)
        self.sprites = [Actor(raw) for raw in manifest["children"] if "objName" in raw]
        self.actors = {actor.name: actor for actor in [self.stage, *self.sprites]}
        self.variable_monitors = {
            (raw["target"], raw["param"]): raw
            for raw in manifest["children"] if raw.get("cmd") == "getVar:"
        }
        self.list_monitors = {
            raw["listName"]: raw for raw in manifest["children"] if "listName" in raw
        }
        self.hats = defaultdict(list)
        for owner, event, argument, script in SCRIPTS:
            key = argument.upper() if isinstance(argument, str) else argument
            self.hats[owner, event, key].append(script)
        self.tasks = {}
        self.frame_queue = None
        self.time = 0.0
        self.sound = sound
        self.clock = clock
        self.rng = rng or random.Random()

    def stop(self):
        for task in list(self.tasks.values()):
            self.cancel(task)
        for actor in self.actors.values():
            actor.bubble = None
        self.stop_sounds()

    def start(self):
        self.stop()
        self.fire("flag")

    def cancel(self, task):
        task.active = False
        if self.tasks.get(task.script) is task:
            self.tasks.pop(task.script)

    def fire(self, event, argument=None, target=None):
        actors = [target] if target else [*reversed(self.sprites), self.stage]
        key = argument.upper() if isinstance(argument, str) else argument
        started = []
        for actor in actors:
            for script in self.hats.get((actor.name, event, key), ()):
                if script in self.tasks:
                    self.cancel(self.tasks[script])
                task = Task(script, actor, script(self, actor, {}))
                self.tasks[script] = task
                started.append(task)
                if self.frame_queue is not None:
                    self.frame_queue.append(task)
        return started

    def step(self, elapsed):
        self.time += elapsed
        self.frame_queue = list(self.tasks.values())
        try:
            for task in self.frame_queue:
                if not task.active:
                    continue
                try:
                    next(task.work)
                except StopIteration:
                    self.cancel(task)
        finally:
            self.frame_queue = None

    def broadcast(self, message):
        return self.fire("receive", self.text(message))

    def call(self, actor, signature, *values):
        names, defaults, procedure = PROCEDURES[actor.name, signature]
        arguments = {name: values[index] if index < len(values) else defaults[index]
                     for index, name in enumerate(names)}
        yield from procedure(self, actor, arguments)

    def wait(self, duration):
        end = self.time + max(0, self.num(duration))
        yield
        while self.time < end - 1e-8:
            yield

    def move(self, actor, x, y):
        actor.x, actor.y = self.num(x), self.num(y)

    def glide(self, actor, duration, x, y):
        start_x, start_y = actor.x, actor.y
        x, y = self.num(x), self.num(y)
        duration = self.num(duration)
        start = self.time
        if duration > 0:
            yield
            while self.time < start + duration - 1e-8:
                ratio = (self.time - start) / duration
                self.move(actor, start_x + (x - start_x) * ratio, start_y + (y - start_y) * ratio)
                yield
        self.move(actor, x, y)

    def costume(self, actor, name):
        for index, costume in enumerate(actor.costumes):
            if costume["costumeName"] == name:
                actor.costume = index
                return

    def backdrop(self, name):
        self.costume(self.stage, name)
        self.fire("backdrop", self.stage.costumes[self.stage.costume]["costumeName"])

    def to_front(self, actor):
        self.sprites.remove(actor)
        self.sprites.append(actor)

    def say(self, actor, value, thinking=False):
        bubble = self.text(value), thinking
        actor.bubble = bubble if bubble[0] else None
        return actor.bubble

    def say_for(self, actor, value, duration, thinking=False):
        bubble = self.say(actor, value, thinking)
        yield from self.wait(duration)
        if actor.bubble is bubble:
            actor.bubble = None

    def play(self, actor, sound):
        sound_id = actor.sounds.get(sound)
        if sound_id is not None and self.sound is not None:
            return self.sound.play(actor, sound_id)
        return None

    def stop_sounds(self):
        if self.sound is not None:
            self.sound.stop()

    def variable_owner(self, actor, name):
        return actor if name in actor.variables else self.stage

    def read(self, actor, name):
        return self.variable_owner(actor, name).variables.get(name, 0)

    def write(self, actor, name, value):
        self.variable_owner(actor, name).variables[name] = value

    def change(self, actor, name, delta):
        self.write(actor, name, self.num(self.read(actor, name)) + self.num(delta))

    def list_items(self, actor, name):
        return actor.lists[name] if name in actor.lists else self.stage.lists.setdefault(name, [])

    def monitor(self, actor, name, visible, is_list=False):
        if is_list:
            watcher = self.list_monitors.get(name)
        else:
            watcher = self.variable_monitors.get((self.variable_owner(actor, name).name, name))
        if watcher is not None:
            watcher["visible"] = visible

    def date_part(self, name):
        return getattr(self.clock(), {"date": "day"}.get(name, name))

    @staticmethod
    def num(value):
        try:
            number = float(value)
        except (ValueError, TypeError):
            return 0
        return number if math.isfinite(number) else 0

    @staticmethod
    def text(value):
        if isinstance(value, bool):
            return "true" if value else "false"
        if isinstance(value, float) and value.is_integer():
            return str(int(value))
        return str(value)

    def repeat_count(self, value):
        return max(0, math.floor(self.num(value) + 0.5))

    def letter(self, index, value):
        string = self.text(value)
        offset = int(self.num(index)) - 1
        return string[offset] if 0 <= offset < len(string) else ""
