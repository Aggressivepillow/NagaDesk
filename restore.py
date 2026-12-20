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


class ButtonTwo:
    """Opt-in live correction for one paired receiver. Never touch onboard slots."""
    def __init__(self,folder):
        self.path=folder/"button-two.sha256"
        self.token=None
        self.paused=False
        try:
            data=self.path.read_bytes()
            if len(data)==32: self.token=data
        except OSError:
            pass

    @staticmethod
    def identify(d):
        from hashlib import sha256
        identity=serial(d)
        if not identity:
            raise p.ButtonTwoUnavailable("Device identity unavailable. No correction attempted.")
        return sha256(identity.encode("ascii")).digest()

    def enable(self,d):
        import profiles
        token=self.identify(d)
        result=p.set_button_two(d,"Top-row 2")
        profiles.atomic(self.path,token)
        self.token=token
        self.paused=False
        return result

    def disable(self):
        self.path.unlink(missing_ok=True)
        self.token=None
        self.paused=False

    def check(self):
        if not self.token or self.paused: return
        from contextlib import ExitStack
        with ExitStack() as stack:
            try:
                d=stack.enter_context(p.connect())
            except (OSError, RuntimeError) as error:
                raise p.ButtonTwoUnavailable(str(error)) from error
            if self.identify(d)!=self.token:
                raise IOError("Device identity changed. No correction attempted.")
            return p.set_button_two(d,"Top-row 2")
