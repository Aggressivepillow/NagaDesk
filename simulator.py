"""In-memory demo only. No HID dependency, disk access or hardware discovery."""
from functools import reduce
from operator import xor

class Demo:
    def __init__(self):
        self.level=72
        self.charging=False
        self.connected=True
        self.rate=2
        self.stage=2
        self.keys={}
        self.lights={}
        self.writes=0
        self.dpi=bytes.fromhex("010203010190019000000203200320000003064006400000").ljust(38,b"\0")

    def enumerate(self,vid,pid):
        return [{"path":b"demo"}] if self.connected and (vid,pid)==(0x1532,0xa4) else []

    def device(self): return Endpoint(self)

    def process(self,c,op,args,tx):
        answers={(0,129):bytes([1,0]),(0,130):b"DEMOMOUSE01".ljust(22,b"\0"),
                 (7,128):bytes([0,round(self.level*255/100)]),(7,132):bytes([0,self.charging]),
                 (4,134):self.dpi,(0,133):bytes([self.rate]),(21,128):bytes([0,self.stage]),
                 (21,129):bytes([0,6]),(21,135):bytes([0,self.stage,6,129,130,131,132,133,134]),
                 (5,138):bytes([5]),(5,128):bytes([2]),(5,129):bytes([5,1,2,0,0,0]),(5,132):bytes([1,0,0,0,0,0])}
        if (c,op) in answers: return answers[c,op]
        if (c,op)==(2,140):
            slot,button,layer=args[:3]
            index=button-(80 if button>=80 else 64)
            usage=(58 if slot==2 else 30)+index
            if slot!=2 and index>=10: usage=45+index-10
            return self.keys.get(args[:3],args[:3]+bytes([2,2,0,usage,0,0,0]))
        if (c,op)==(2,12) and args[0]==0: self.keys[args[:3]]=args
        elif (c,op)==(15,2): self.lights[tx,args[1]]=args
        elif (c,op)==(0,4) and tx==255: pass
        elif (c,op)==(4,6): self.dpi=args
        elif (c,op)==(0,5): self.rate=args[0]
        elif (c,op)==(21,0) and args[0]==0 and 1<=args[1]<=6: self.stage=args[1]
        else: raise IOError("Unsupported demo request")
        self.writes+=1
        return args

class Endpoint:
    def __init__(self,device):
        self.parent=device
    def open_path(self,path):
        if path!=b"demo": raise IOError("Unknown demo endpoint")
    def close(self): pass
    def send_feature_report(self,b):
        if (not self.parent.connected or len(b)!=91 or b[0]!=0 or b[6]>80 or
            b[89]!=reduce(xor,b[3:89])): raise IOError("Invalid demo request")
        data=self.parent.process(b[7],b[8],bytes(b[9:9+b[6]]),b[2])
        ans=bytearray(91)
        ans[1:3]=bytes([2,b[2]])
        ans[6:9]=bytes([len(data),b[7],b[8]])
        ans[9:9+len(data)]=data
        ans[89]=reduce(xor,ans[3:89])
        self.reply=bytes(ans)
        return len(b)
    def get_feature_report(self,idx,size):
        if (idx,size)!=(0,91): raise IOError("Unexpected feature request")
        return self.reply
