"""Dock-only 20 percent warning. Remember the last applied color, not editor drafts."""
import json
import profiles
import protocol as p


class Alert:
    def __init__(self,folder):
        self.path=folder/"dock-alert.json"
        self.color=None
        self.enabled=True
        self.active=False
        self.recheck=False
        try:
            data=json.loads(self.path.read_text(encoding="utf8"))
            color=data["color"]
            if color is not None: p.solid(color)
            if type(data["enabled"]) is not bool or type(data["active"]) is not bool: return
            self.color=color
            self.enabled=data["enabled"]
            self.active=self.recheck=bool(color and data["active"])
        except (OSError,ValueError,KeyError,TypeError):
            return

    def save(self):
        data=dict(enabled=self.enabled,color=self.color,active=self.active)
        profiles.atomic(self.path,json.dumps(data).encode())

    def applied(self,color):
        p.solid(color)
        self.color=color
        self.active=self.recheck=False

    def status(self):
        if not self.enabled: return "Off"
        if self.color is None: return "Apply dock lighting to enable"
        return "Pulsing" if self.active else "On"

    def target(self,reading):
        if self.color is None: return None
        if not self.enabled: return False if self.active else None
        if reading is None: return None
        pct,state=reading
        if state not in ("Charging","On battery"): return None
        low=state=="On battery" and pct<=20
        return low if self.recheck or self.active!=low else None

    def send(self,active):
        with p.connect(True) as d:
            if active: p.dock_pulse(d)
            else: p.lighting(d,True,*p.solid(self.color))
