import camera4
# Each test is one static camera. Match its frustum to the actual mesh extent.
tests=[
  (67,-7,0,1330),(57,-10,0,1300),
  (66,-18,12,1170),(58,-14,22,1350),
  (63,12,0,1520),(53,14,22,1500),
  (58,-20,34,1410),(64,-27,41,1150),
  (63,-24,-22,1370),(53,0,-28,1420),
  (68,-29,4,985),(59,-34,24,1080)]
chosen=0
def camera(i):
    import json
    from base import WORK
    data=json.loads((WORK/'lenses.json').read_text())
    camera4.CAMERAS['back']=data[chosen]
    return camera4.camera(200)
tests.extend([(65,6,6,1080),(61,5,12,980),(69,3,14,900),
              (67,14,17,1280),(65,19,22,1020),(71,24,21,1280),
              (69,-9,6,810),(62,-6,10,870),(71,-14,4,865),
              (67,8,-10,1240),(66,13,-17,970),(64,21,-26,980)])
tests.extend([(68,11,12,1050),(64,11,-4,1110),(61,12,5,1190)])
chosen=24
