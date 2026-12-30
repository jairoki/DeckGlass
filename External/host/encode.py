import gi,sys,select,signal
gi.require_version('Gst','1.0')
from gi.repository import Gst

def run(args):
    Gst.init(None)
    pipeline=Gst.parse_launch(' '.join(args).replace('jpegenc ','jpegenc name=encoder '))
    encoder=pipeline.get_by_name('encoder')
    bus=pipeline.get_bus()
    try:
        pipeline.set_state(Gst.State.PLAYING)
        while True:
            if select.select([sys.stdin],[],[],0.1)[0]:
                value=sys.stdin.readline().strip()
                if not value: break
                if value in ('65','87','92','94'):
                    encoder.set_property('quality',int(value))
                    print('JPEG quality',encoder.get_property('quality'),file=sys.stderr,flush=True)
            msg=bus.pop_filtered(Gst.MessageType.ERROR|Gst.MessageType.EOS)
            if msg:
                if msg.type==Gst.MessageType.ERROR:print(msg.parse_error(),file=sys.stderr)
                break
    except KeyboardInterrupt:pass
    finally:
        pipeline.set_state(Gst.State.PAUSED)
        pipeline.get_state(Gst.SECOND)
        pipeline.set_state(Gst.State.NULL)

if __name__=='__main__':run(sys.argv[1:])
