"""Session-scoped recovery. Only restore previously applied keyboard slots."""
import protocol as p

def serial(d):
    try:
        value=p.command(d,0,130,bytes(22)).split(bytes(1))[0].decode("ascii").strip()
        return value if len(value)>=6 and value.isalnum() and len(set(value))>1 else None
    except Exception:
        return None

class Restore:
    def __init__(self):
        self.disarm()
    def disarm(self):
        self.target=None
        self.gap=False
    def arm(self,identity,keys):
        self.disarm()
        if identity and any(k!="Keep" for _,k in keys):
            self.target=(identity,tuple(keys))
    def reconnect(self):
        if self.target and self.gap:
            self.gap=False
            return self.target
    @staticmethod
    def apply(target):
        identity,keys=target
        with p.connect() as d:
            if not identity or serial(d)!=identity:
                raise IOError("Dock identity changed or unavailable. Restore skipped.")
            return p.apply_keys(d,keys)
